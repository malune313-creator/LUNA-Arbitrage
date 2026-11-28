import json
import os
from pathlib import Path

import pytest

from luna.data_log import build_manifest, prune_older_than, write_manifest

NOW_MS = 1_795_000_000_000
DAY = 86_400_000


def _rec(path: Path, recv_ms: int, n: int = 2) -> None:
    lines = [json.dumps({"recv_ms": recv_ms + i, "event": "frame", "i": i}) for i in range(n)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _age(path: Path, age_ms: int) -> None:
    t = (NOW_MS - age_ms) / 1000
    os.utime(path, (t, t))


def test_manifest_counts_lines_hashes_and_time_range(tmp_path):
    f = tmp_path / "a.jsonl"
    _rec(f, 1000, n=3)
    m = build_manifest(tmp_path)
    assert m["total_lines"] == 3
    e = m["files"][0]
    assert e["file"] == "a.jsonl" and e["lines"] == 3
    assert e["first_recv_ms"] == 1000 and e["last_recv_ms"] == 1002
    assert len(e["sha256"]) == 64


def test_manifest_ignores_non_jsonl_and_tolerates_bad_lines(tmp_path):
    (tmp_path / "notes.txt").write_text("x", encoding="utf-8")
    (tmp_path / "b.jsonl").write_text('{"recv_ms": 5}\nnot json\n', encoding="utf-8")
    m = build_manifest(tmp_path)
    assert [e["file"] for e in m["files"]] == ["b.jsonl"]
    assert m["files"][0]["lines"] == 2 and m["files"][0]["last_recv_ms"] == 5


def test_write_manifest_is_atomic_and_readable(tmp_path):
    _rec(tmp_path / "c.jsonl", 10)
    out = tmp_path / "manifest" / "m.json"
    write_manifest(tmp_path, out)
    assert json.loads(out.read_text(encoding="utf-8"))["total_lines"] == 2
    assert not (tmp_path / "manifest" / "m.json.tmp").exists()


def test_prune_is_dry_run_by_default(tmp_path):
    old = tmp_path / "old.jsonl"
    _rec(old, 1)
    _age(old, 8 * DAY)
    assert prune_older_than(tmp_path, now_ms=NOW_MS) == ["old.jsonl"]
    assert old.exists()


def test_prune_removes_only_expired_jsonl_when_asked(tmp_path):
    old = tmp_path / "old.jsonl"
    new = tmp_path / "new.jsonl"
    other = tmp_path / "keep.txt"
    _rec(old, 1)
    _rec(new, 1)
    other.write_text("x", encoding="utf-8")
    _age(old, 8 * DAY)
    _age(new, 2 * DAY)
    _age(other, 30 * DAY)
    removed = prune_older_than(tmp_path, now_ms=NOW_MS, dry_run=False)
    assert removed == ["old.jsonl"]
    assert not old.exists() and new.exists() and other.exists()


def test_prune_rejects_non_positive_retention(tmp_path):
    with pytest.raises(ValueError):
        prune_older_than(tmp_path, now_ms=NOW_MS, days=0)
