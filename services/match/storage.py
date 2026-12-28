"""Shared local media storage adapter + orphan garbage collection.

Media (clips/cards/exports) lives under the database directory by default.
`MELEE_SHARED_MEDIA_DIR` points every API/worker process at one shared
directory (Docker volume/NFS) so multiple API replicas serve the same files;
writes are atomic (tmp file + replace). Remote object storage is not wired to
the request path in this version, so no half-implemented S3 backend is kept.
"""

from __future__ import annotations

import os
import tempfile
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
        return atomic_write_bytes(self.path_for(relative), data)

    def list_files(self) -> list[Path]:
        if not self.root.exists():
            return []
        return sorted(p for p in self.root.rglob("*") if p.is_file())


def atomic_write_bytes(path: str | Path, data: bytes) -> Path:
    """Write bytes via a unique sibling temp file and atomic replace.

    A fixed `name.tmp-<pid>` temp file collides when two threads in the same
    process write the same target and leaves readers able to see a half file;
    mkstemp gives every write a unique file in the target directory (same
    filesystem, so os.replace is atomic).
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.tmp-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass
        raise
    return target


def _is_temp_file(path: Path) -> bool:
    name = path.name
    return ".tmp-" in name or name.endswith(".tmp")


def media_root(db_path: str | Path) -> Path:
    shared = os.environ.get("MELEE_SHARED_MEDIA_DIR", "").strip()
    if shared:
        return Path(shared)
    return Path(db_path).parent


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
            # Only our atomic-write temp convention counts as stray: a match id
            # such as "m_tmp_keep" must never make its clips look orphaned.
            orphan = _is_temp_file(path) or not match_id or not has_match(db_path, match_id)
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

