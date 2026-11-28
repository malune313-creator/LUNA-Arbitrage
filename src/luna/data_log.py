"""Retention and manifest for public JSONL recordings. Local files only; no network, no credentials.

* `build_manifest` lists every *.jsonl file in a directory with its line count, size, SHA-256 and the
  first and last `recv_ms` seen (when present). It reads files; it changes nothing.
* `prune_older_than` deletes *.jsonl files whose modification time is older than the retention window.
  It is a dry run unless `dry_run=False` is passed explicitly. It only touches files directly inside the
  given directory and only files with the .jsonl suffix.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

RETENTION_DAYS_DEFAULT = 7
MS_PER_DAY = 86_400_000


def _file_stats(path: Path) -> dict:
    digest = hashlib.sha256()
    lines = 0
    first_ms = None
    last_ms = None
    with path.open("rb") as fh:
        for raw in fh:
            digest.update(raw)
            lines += 1
            try:
                recv = json.loads(raw).get("recv_ms")
            except (ValueError, AttributeError):
                recv = None
            if isinstance(recv, int):
                first_ms = recv if first_ms is None else min(first_ms, recv)
                last_ms = recv if last_ms is None else max(last_ms, recv)
    return {
        "file": path.name,
        "bytes": path.stat().st_size,
        "lines": lines,
        "sha256": digest.hexdigest(),
        "first_recv_ms": first_ms,
        "last_recv_ms": last_ms,
    }


def build_manifest(directory: Path) -> dict:
    directory = Path(directory)
    files = sorted(p for p in directory.glob("*.jsonl") if p.is_file())
    entries = [_file_stats(p) for p in files]
    return {
        "directory": str(directory),
        "files": entries,
        "total_bytes": sum(e["bytes"] for e in entries),
        "total_lines": sum(e["lines"] for e in entries),
    }


def write_manifest(directory: Path, out_path: Path) -> dict:
    manifest = build_manifest(directory)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(out_path.suffix + ".tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(out_path)
    return manifest


def prune_older_than(directory: Path, *, now_ms: int, days: int = RETENTION_DAYS_DEFAULT,
                     dry_run: bool = True) -> list[str]:
    """Return the names of files that are (or, with dry_run=False, were) removed."""
    if days <= 0:
        raise ValueError("retention must be positive")
    directory = Path(directory)
    cutoff_ms = now_ms - days * MS_PER_DAY
    selected: list[str] = []
    for path in sorted(directory.glob("*.jsonl")):
        if not path.is_file():
            continue
        if int(path.stat().st_mtime * 1000) < cutoff_ms:
            selected.append(path.name)
            if not dry_run:
                path.unlink()
    return selected
