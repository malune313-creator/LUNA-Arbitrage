import json
from decimal import Decimal as D

from luna.journal import SCHEMA, run_journal
from tests.test_replay import _write


def test_journal_writes_four_files_with_limitations_and_hash(tmp_path):
    rec = tmp_path / "rec.jsonl"
    _write(rec, n=4)
    out = tmp_path / "run1"
    res = run_journal(rec, out, stride=2)
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert run["schema"] == SCHEMA and run["snapshots"] == 4
    assert len(run["recording_sha256"]) == 64
    assert "PLACEHOLDER" in run["limitations"]["constraints"]
    assert "UNVERIFIED" in run["limitations"]["fee"]
    assert run["parameters"]["stride"] == 2
    lines = (out / "journal.jsonl").read_text(encoding="utf-8").splitlines()
    assert lines, "journal must have at least one record"
    first = json.loads(lines[0])
    assert first["schema"] == SCHEMA and first["received_utc"].endswith("+00:00")
    assert first["kind"] in {"ROUTE", "GATE_NOTE"}
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["records"] == len(lines)
    assert (out / "README.md").read_text(encoding="utf-8").startswith("# Journal files")
    assert res["summary"]["run_id"] == run["run_id"]


def test_same_recording_gives_same_run_id(tmp_path):
    rec = tmp_path / "rec.jsonl"
    _write(rec, n=3)
    a = run_journal(rec, tmp_path / "a", stride=1)["run"]["run_id"]
    b = run_journal(rec, tmp_path / "b", stride=1)["run"]["run_id"]
    assert a == b


def test_stride_and_empty_inputs_fail_closed(tmp_path):
    import pytest
    rec = tmp_path / "rec.jsonl"
    _write(rec, n=2)
    with pytest.raises(ValueError):
        run_journal(rec, tmp_path / "x", stride=0)
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(ValueError):
        run_journal(empty, tmp_path / "y")
