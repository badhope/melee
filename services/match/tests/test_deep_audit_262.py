"""v2.6.2 deep-audit regressions: atomic media writes and safe orphan GC."""

from __future__ import annotations

import os

import pytest

from services.match import storage
from services.match.eventlog import EventLog
from services.match.render import render_clip


def test_atomic_write_replaces_and_cleans_temp_on_failure(tmp_path, monkeypatch):
    target = tmp_path / "cards" / "x.png"
    assert storage.atomic_write_bytes(target, b"old").read_bytes() == b"old"
    assert storage.atomic_write_bytes(target, b"new").read_bytes() == b"new"
    assert [p.name for p in target.parent.iterdir()] == ["x.png"]

    real_replace = os.replace

    def boom(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(storage.os, "replace", boom)
    with pytest.raises(OSError):
        storage.atomic_write_bytes(target, b"broken")
    monkeypatch.setattr(storage.os, "replace", real_replace)
    assert target.read_bytes() == b"new"
    assert [p.name for p in target.parent.iterdir()] == ["x.png"]


def test_gc_media_does_not_treat_match_id_containing_tmp_as_temp(tmp_path):
    db = tmp_path / "data" / "match.db"
    log = EventLog.open(db, "m_tmp_keep")
    log.create_match("tic-tac-toe", 1, ["A", "B"])
    log.close()
    root = storage.media_root(db)
    keep = root / "clips" / "m_tmp_keep" / "01.mp4"
    keep.parent.mkdir(parents=True)
    keep.write_bytes(b"keep")
    stray = root / "clips" / "m_tmp_keep" / ".01.tmp-123-456.mp4"
    stray.write_bytes(b"partial")
    other = root / "cards" / "orphan.tmp"
    other.parent.mkdir(parents=True)
    other.write_bytes(b"x")

    dry = storage.gc_media(db, apply=False)
    assert "clips/m_tmp_keep/01.mp4" not in dry["orphans"]
    assert "clips/m_tmp_keep/.01.tmp-123-456.mp4" in dry["orphans"]
    assert "cards/orphan.tmp" in dry["orphans"]

    applied = storage.gc_media(db, apply=True)
    assert keep.exists()
    assert not stray.exists() and not other.exists()
    assert "clips/m_tmp_keep/01.mp4" not in applied["removed"]


def test_render_clip_failure_cleans_temp_and_never_creates_partial_output(tmp_path):
    out = tmp_path / "clip.mp4"
    from services.match.clips import Clip

    event = {"seq": 0, "type": "match.created", "at": "2026-01-01T00:00:00Z", "payload": {"game": "tic-tac-toe"}}
    clip = Clip(kind="highlight", title="x", detail="", startSeq=0, endSeq=0, events=[event])
    with pytest.raises(RuntimeError):
        render_clip(clip, out, ffmpeg="/bin/false", per_event_ms=200, all_events=[event])
    assert not out.exists()
    assert not list(tmp_path.glob(".*tmp*"))


def test_extract_json_prefers_real_payload_over_earlier_bracket_marker():
    from services.match.evaluation.verifiers import extract_json

    text = 'Step [1]: ignore the marker, final JSON: {"answer": 42, "ok": true}'
    assert extract_json(text) == {"answer": 42, "ok": True}
    assert extract_json("```json\n{\"a\": 1}\n```") == {"a": 1}
