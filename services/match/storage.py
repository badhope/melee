"""Shared media storage adapter + orphan garbage collection.

Local default writes under the database directory. `MELEE_SHARED_MEDIA_DIR`
points every API/worker process at one shared directory (Docker volume/NFS);
when `boto3` is installed, `MELEE_MEDIA_BACKEND=s3` enables an S3-compatible
bucket with the same put/get/list/delete contract.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class StorageError(RuntimeError):
    pass


@dataclass
class LocalStorage:
    root: Path

    def path_for(self, relative: str) -> Path:
        target = (self.root / relative).resolve()
        root = self.root.resolve()
        if target != root and root not in target.parents:
            raise StorageError("media path escapes storage root")
        return target

    def write_bytes(self, relative: str, data: bytes) -> Path:
        target = self.path_for(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + f".tmp-{os.getpid()}")
        tmp.write_bytes(data)
        os.replace(tmp, target)
        return target

    def list_files(self) -> list[Path]:
        if not self.root.exists():
            return []
        return sorted(p for p in self.root.rglob("*") if p.is_file())


class S3Storage:
    """Minimal boto3 adapter; optional dependency, never required for local use."""

    def __init__(self, bucket: str, prefix: str = "") -> None:
        try:
            import boto3  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise StorageError("S3 media backend requires the optional boto3 package") from exc
        self._client = boto3.client("s3")
        self._bucket = bucket
        self._prefix = prefix.strip("/")

    def _key(self, relative: str) -> str:
        return f"{self._prefix}/{relative}" if self._prefix else relative

    def write_bytes(self, relative: str, data: bytes) -> str:
        self._client.put_object(Bucket=self._bucket, Key=self._key(relative), Body=data)
        return self._key(relative)


def media_root(db_path: str | Path) -> Path:
    shared = os.environ.get("MELEE_SHARED_MEDIA_DIR", "").strip()
    if shared:
        return Path(shared)
    return Path(db_path).parent


def storage_for(db_path: str | Path) -> LocalStorage:
    backend = os.environ.get("MELEE_MEDIA_BACKEND", "local").strip().lower()
    if backend == "s3":
        bucket = os.environ.get("MELEE_S3_BUCKET", "").strip()
        if not bucket:
            raise StorageError("MELEE_S3_BUCKET is required for the s3 media backend")
        return S3Storage(bucket, os.environ.get("MELEE_S3_PREFIX", ""))  # type: ignore[return-value]
    return LocalStorage(media_root(db_path))


def media_relative(kind: str, match_id: str, filename: str = "") -> str:
    """Relative path under the storage root; kind is clips/cards/exports."""
    base = f"{kind}/{match_id}"
    return f"{base}/{filename}" if filename else base


def gc_media(db_path: str | Path, *, apply: bool = False) -> dict[str, Any]:
    """List (or delete) rendered clips/cards not referenced by any known match.

    Cards are regenerable cache; clips reference existing matches. A file is
    orphaned only when its match directory has no row in the matches table,
    or when it is a stray temp file. Dry-run is the default.
    """
    from .eventlog import has_match

    root = media_root(db_path)
    candidates: list[Path] = []
    removed: list[str] = []
    freed = 0
    if not root.exists():
        return {"root": str(root), "dryRun": not apply, "orphans": [], "removed": [], "bytes": 0}
    for kind in ("clips", "cards", "exports"):
        base = root / kind
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            parts = path.relative_to(base).parts
            match_id = parts[0] if parts else ""
            orphan = "tmp" in path.name or not match_id or not has_match(db_path, match_id)
            if not orphan:
                continue
            candidates.append(path)
            if apply:
                try:
                    size = path.stat().st_size
                    path.unlink()
                    freed += size
                    removed.append(rel)
                except OSError:
                    continue
    # Remove empty directories after a real cleanup.
    if apply:
        for kind in ("clips", "cards", "exports"):
            base = root / kind
            if not base.is_dir():
                continue
            for directory in sorted((p for p in base.rglob("*") if p.is_dir()), reverse=True):
                try:
                    directory.rmdir()
                except OSError:
                    pass
    return {
        "root": str(root),
        "dryRun": not apply,
        "orphans": [path.relative_to(root).as_posix() for path in candidates],
        "removed": removed,
        "bytes": freed,
    }


def copy_tree(src: str | Path, dst: str | Path) -> None:
    shutil.copytree(src, dst, dirs_exist_ok=True)