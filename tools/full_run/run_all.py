#!/usr/bin/env python3
"""LUNA full run: one command that runs everything that is connected, and reports every gate.

Paper only. No keys, no orders, no withdrawals. No network calls are made by this script.
It does not switch on any gate that needs owner approval. It reports them as OFF with the reason.

Run from the repository root:

    python3 tools/full_run/run_all.py                              # tests, compile, gates, rules check
    python3 tools/full_run/run_all.py --rules PATH                 # also check a rules file (read only)
    python3 tools/full_run/run_all.py --recordings DIR             # also manifest + journal on REST recordings

Output: full_run_out/<UTC timestamp>/report.json, summary.md, and a .zip next to them.
Requires Python 3.12 or newer. Uses the standard library and the repository's own test runner (pytest).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

# Gate status as recorded in docs/nexus/OPEN_ITEMS_2026-11-28.md. Each one needs owner approval to change.
GATES = [
    {"gate": "DECISION-8 value-based minimum", "state": "CODE_GATE_CLOSED",
     "why": "needs owner_activation block in the rules file, added by the owner"},
    {"gate": "DECISION-5 derived minimum", "state": "OFF", "why": "disabled by design"},
    {"gate": "Freshness 5 s (DECISION-7)", "state": "WIRED",
     "why": "owner approved 2026-11-29: hunt max_book_age_ms=5000 and decision-time check"},
    {"gate": "Slippage gate", "state": "NOT_WIRED", "why": "value not given by owner"},
    {"gate": "Recurrence gate", "state": "NOT_WIRED", "why": "value not given by owner"},
    {"gate": "Order placement guard", "state": "NOT_WIRED", "why": "orders disabled by policy"},
    {"gate": "Live exchange verification", "state": "NOT_RUN",
     "why": "sandbox cannot reach apiv2.nobitex.ir; run tools/laptop_probe on the operator machine"},
]


def run_stage(name: str, args: list[str], timeout_s: int) -> dict:
    env = {"PYTHONPATH": f"{ROOT / 'src'}:{ROOT}"}  # minimal environment, no inherited secrets
    t0 = datetime.now(timezone.utc)
    try:
        proc = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout_s)
        result = {"stage": name, "exit_code": proc.returncode, "passed": proc.returncode == 0,
                  "tail": (proc.stdout + proc.stderr)[-1500:]}
    except subprocess.TimeoutExpired:
        result = {"stage": name, "exit_code": None, "passed": False, "tail": f"timeout after {timeout_s}s"}
    result["started_utc"] = t0.isoformat(timespec="seconds")
    return result


def stage_preflight() -> dict:
    ok = sys.version_info >= (3, 12) and (ROOT / "src" / "luna").is_dir()
    return {"stage": "preflight", "passed": ok, "python": sys.version.split()[0], "repo_root": str(ROOT)}


def stage_rules(rules_path: Path | None) -> dict:
    from luna.mvp.rules import load_verified_rules, owner_activation_present
    if rules_path is None:
        return {"stage": "rules", "passed": True, "executable_markets": 0,
                "note": "no rules file given; nothing is executable (fail closed)"}
    doc = json.loads(rules_path.read_text(encoding="utf-8"))
    loaded = load_verified_rules(rules_path)
    return {"stage": "rules", "passed": True, "file": str(rules_path),
            "owner_activation_present": owner_activation_present(doc),
            "markets_in_file": len(doc.get("markets", [])),
            "executable_markets": len(loaded), "executable_symbols": sorted(loaded)}


def stage_recordings(directory: Path, out: Path) -> dict:
    files = sorted(directory.rglob("*.jsonl"))
    if not files:
        return {"stage": "recordings", "passed": False, "note": f"no .jsonl files under {directory}"}
    from luna.data_log import write_manifest
    from luna.journal import run_journal
    write_manifest(directory, out / "manifest.json")
    res = {"stage": "recordings", "passed": True, "files": len(files), "manifest": "manifest.json"}
    try:
        run = run_journal(files[0], out / "journal", stride=15)
        res["journal_run_id"] = run["run"]["run_id"]
    except Exception as exc:  # recorded, not hidden
        res["passed"] = False
        res["journal_error"] = f"{type(exc).__name__}: {exc}"
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", type=Path, default=None)
    ap.add_argument("--recordings", type=Path, default=None)
    ap.add_argument("--skip-tests", action="store_true")
    args = ap.parse_args(argv)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "full_run_out" / stamp
    out.mkdir(parents=True, exist_ok=True)
    stages = [stage_preflight()]
    if stages[0]["passed"]:
        if not args.skip_tests:
            stages.append(run_stage("tests", [sys.executable, "-m", "pytest", "-q"], 900))
        stages.append(run_stage("compile", [sys.executable, "-m", "compileall", "-q", "src", "tests", "tools"], 300))
        stages.append(stage_rules(args.rules))
        if args.recordings:
            stages.append(stage_recordings(args.recordings, out))

    report = {"schema": "luna.full_run.v1", "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "paper_only": True, "network_calls": False, "stages": stages, "gates": GATES,
              "tests_skipped": args.skip_tests,
              "all_stages_passed": all(s.get("passed") for s in stages)}
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [f"# LUNA full run {stamp}", "", f"All executed stages passed: {report['all_stages_passed']}", "", "## Stages"]
    if args.skip_tests:
        lines.append("- tests: SKIPPED (--skip-tests)")
    for s in stages:
        lines.append(f"- {s['stage']}: {'PASS' if s.get('passed') else 'FAIL'}")
    lines += ["", "## Gates (OFF or NOT_WIRED unless the owner approves)"]
    lines += [f"- {g['gate']}: {g['state']} — {g['why']}" for g in GATES]
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    zip_path = out.with_suffix(".zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in out.rglob("*"):
            if f.is_file():
                zf.write(f, f.relative_to(out.parent))
    print("\n".join(lines))
    print(f"\nReport: {zip_path}")
    return 0 if report["all_stages_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
