#!/usr/bin/env python3
"""LUNA full run: one command that runs everything that is connected, and reports every gate.

Paper only. No keys, no orders, no withdrawals. No network calls are made by this script.
It does not switch on any gate that needs owner approval. It reports them as OFF with the reason.

Run from the repository root:

    python3 tools/full_run/run_all.py                              # tests, compile, gates, rules check
    python3 tools/full_run/run_all.py --rules PATH                 # also check a rules file (read only)
    python3 tools/full_run/run_all.py --recordings DIR             # also manifest + journal on REST recordings

Output: report.json, summary.md, and an archive under full_run_out/ with a unique run name.
Requires Python 3.12 or newer. Uses the standard library and the repository's own test runner (pytest).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from tempfile import mkdtemp
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from luna.cycles import ArbitrageCycle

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


def _paper_cycle(route_id: str) -> ArbitrageCycle:
    from luna.cycles import ArbitrageCycle, ConversionEdge
    from luna.discovery import DiscoveryConfig
    from luna.hunter import PAPER_MIN_LEGS
    from luna.market_policy import DEFAULT_HUBS, is_multiplier_denominated
    from luna.replay import _split

    edges = []
    for leg in route_id.split("|"):
        try:
            direction, market = leg.split("@")
            source, target = direction.split(">")
        except ValueError:
            raise ValueError(f"expected SOURCE>TARGET@MARKET, got {leg!r}") from None
        base, quote = _split(market)
        if {base, quote} != {source, target} or is_multiplier_denominated(market):
            raise ValueError(f"market {market} does not support the paper leg {source}>{target}")
        edges.append(ConversionEdge(source, target, market))

    cycle = ArbitrageCycle(tuple(edges))
    max_legs = DiscoveryConfig().max_legs
    if not PAPER_MIN_LEGS <= len(cycle.edges) <= max_legs:
        raise ValueError(f"paper service requires {PAPER_MIN_LEGS} to {max_legs} cycle legs")
    if cycle.origin not in DEFAULT_HUBS:
        raise ValueError("paper cycle must start and close in IRT or USDT")
    return cycle


def stage_rules(rules_path: Path | None, route_id: str | None = None) -> dict:
    from luna.data_quality import REF_HUB
    from luna.mvp.rules import owner_activation_present, parse_verified_rules

    if rules_path is None:
        return {"stage": "rules", "passed": True, "executable_markets": 0,
                "note": "no rules file given; nothing is executable (fail closed)"}
    result = {"stage": "rules", "file": str(rules_path)}
    try:
        raw = rules_path.read_bytes()
        doc = json.loads(raw.decode("utf-8"))
        if not isinstance(doc, dict) or not isinstance(doc.get("markets"), list):
            raise ValueError("expected an object with a markets array")
    except (OSError, ValueError) as exc:
        return {**result, "passed": False, "error": str(exc)}
    rule_issues: dict[str, list[dict]] = {}
    loaded = parse_verified_rules(doc, rejected_rows=rule_issues if route_id is not None else None)
    result.update(
        passed=True, rules_sha256=hashlib.sha256(raw).hexdigest(),
        owner_activation_present=owner_activation_present(doc), markets_in_file=len(doc["markets"]),
        executable_markets=len(loaded), executable_symbols=sorted(loaded),
    )
    if route_id is None:
        return result
    try:
        cycle = _paper_cycle(route_id)
    except ValueError as exc:
        return {**result, "passed": False, "cycle_id": route_id, "cycle_error": str(exc)}
    required = {edge.market for edge in cycle.edges}
    present = {row["symbol"] for row in doc["markets"]
               if isinstance(row, dict) and isinstance(row.get("symbol"), str)}
    missing = required - present
    rejected = (required & present) - loaded.keys()
    return {
        **result,
        "passed": not missing and not rejected,
        "cycle_id": cycle.route_id,
        "markets_in_leg_order": [edge.market for edge in cycle.edges],
        "missing_rule_symbols": sorted(missing),
        "rejected_rule_symbols": sorted(rejected),
        "rejected_rule_details": {symbol: rule_issues[symbol] for symbol in sorted(rejected)},
        "reference_book": REF_HUB,
    }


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


def stage_coverage(directory: Path, out: Path, rules: dict, span: list[int], recording_format: str) -> dict:
    from luna.capture_coverage import report_coverage
    from luna.mvp.derived_min_quantity import OWNER_MAX_REFERENCE_AGE_MS

    result = {"stage": "coverage", "format": recording_format}
    markets = rules.get("markets_in_leg_order")
    if markets is None:
        return {**result, "passed": False, "error": "coverage needs a structurally valid paper cycle"}
    files = sorted(path for path in directory.rglob("*.jsonl") if path.is_file())
    if not files:
        return {**result, "passed": False, "error": f"no .jsonl files under {directory}"}
    start_ms, end_ms, window_ms = span
    try:
        coverage = report_coverage(
            files, symbols=[*markets, rules["reference_book"]], start_ms=start_ms, end_ms=end_ms,
            window_ms=window_ms, recording_format=recording_format,
            joint_max_age_ms=OWNER_MAX_REFERENCE_AGE_MS,
        )
    except (OSError, ValueError) as exc:
        return {**result, "passed": False, "error": str(exc)}
    (out / "coverage.json").write_text(
        json.dumps({"recording_format": recording_format, **coverage}, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        **result, "passed": True, "file": "coverage.json",
        "planned_windows": coverage["planned_windows"],
        "joint_valid_windows": coverage["joint_coverage"]["valid_windows"],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", type=Path, default=None)
    ap.add_argument("--cycle", help="paper route ID to validate against --rules")
    ap.add_argument("--recordings", type=Path, default=None)
    ap.add_argument("--coverage-span-ms", nargs=3, type=int, metavar=("START", "END", "WINDOW"),
                    help="package capture coverage for the paper cycle using Unix milliseconds")
    ap.add_argument("--coverage-format", choices=("rest", "websocket"), help="capture format (default: rest)")
    ap.add_argument("--skip-tests", action="store_true")
    args = ap.parse_args(argv)
    if args.cycle is not None and args.rules is None:
        ap.error("--cycle requires --rules")
    if args.coverage_span_ms is not None and (args.recordings is None or args.cycle is None):
        ap.error("--coverage-span-ms requires --recordings and --cycle")
    if args.coverage_format is not None and args.coverage_span_ms is None:
        ap.error("--coverage-format requires --coverage-span-ms")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_root = ROOT / "full_run_out"
    output_root.mkdir(parents=True, exist_ok=True)
    out = Path(mkdtemp(prefix=f"{stamp}-", dir=output_root))
    stages = [stage_preflight()]
    if stages[0]["passed"]:
        if not args.skip_tests:
            stages.append(run_stage("tests", [sys.executable, "-m", "pytest", "-q"], 900))
        stages.append(run_stage("compile", [sys.executable, "-m", "compileall", "-q", "src", "tests", "tools"], 300))
        rules = stage_rules(args.rules, args.cycle)
        stages.append(rules)
        if args.coverage_span_ms is not None:
            stages.append(stage_coverage(args.recordings, out, rules, args.coverage_span_ms,
                                         args.coverage_format or "rest"))
        elif args.recordings:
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
        if s.get("missing_rule_symbols"):
            lines.append(f"  - Missing rules: {', '.join(s['missing_rule_symbols'])}")
        if s.get("rejected_rule_symbols"):
            lines.append(f"  - Rejected rules: {', '.join(s['rejected_rule_symbols'])}")
            for symbol, rows in s["rejected_rule_details"].items():
                for row in rows:
                    summary = " / ".join(
                        f"{reason} ({', '.join(fields)})" for reason, fields in row["issues"].items()
                    )
                    lines.append(f"    - {symbol}, row {row['row']}: {summary}")
        if s.get("cycle_error"):
            lines.append(f"  - Invalid cycle: {s['cycle_error']}")
        if s.get("error"):
            lines.append(f"  - {s['error']}")
        if "joint_valid_windows" in s:
            lines.append(f"  - Joint coverage: {s['joint_valid_windows']}/{s['planned_windows']} planned windows")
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
