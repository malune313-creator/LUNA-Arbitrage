import hashlib
import json
import zipfile

import pytest

from tools.full_run import run_all
from tools.full_run.run_all import stage_rules


PAPER_ROUTE = "IRT>ETH@ETHIRT|ETH>USDT@ETHUSDT|USDT>BTC@BTCUSDT|BTC>IRT@BTCIRT"
PAPER_MARKETS = ["ETHIRT", "ETHUSDT", "BTCUSDT", "BTCIRT"]


def test_paper_cycle_reports_missing_and_rejected_rules(tmp_path):
    rules = tmp_path / "rules.json"
    values = {"tick_size": "1", "step_size": "0.001", "min_quantity": "0.001", "min_notional": "1"}
    rows = [
        {**values, "symbol": symbol, "verification": dict.fromkeys(values, "OPERATOR_CONFIRMED"),
         "source": "synthetic fixture"}
        for symbol in PAPER_MARKETS
    ]
    rules.write_text(json.dumps({"markets": rows}), encoding="utf-8")
    accepted = stage_rules(rules, PAPER_ROUTE)
    assert accepted["passed"] is True
    assert accepted["markets_in_leg_order"] == PAPER_MARKETS
    assert accepted["reference_book"] == "USDTIRT"
    assert accepted["rules_sha256"] == hashlib.sha256(rules.read_bytes()).hexdigest()

    rows[0]["verification"]["tick_size"] = "UNKNOWN"
    rows[0]["tick_size"] = None
    rows[0]["source"] = ""
    rules.write_text(json.dumps({"markets": rows[:-1]}), encoding="utf-8")
    blocked = stage_rules(rules, PAPER_ROUTE)
    assert blocked["passed"] is False
    assert blocked["missing_rule_symbols"] == ["BTCIRT"]
    assert blocked["rejected_rule_symbols"] == ["ETHIRT"]
    assert blocked["rejected_rule_details"] == {"ETHIRT": [{"row": 1, "issues": {
        "UNVERIFIED_FIELDS": ["tick_size"],
        "MISSING_SOURCE": ["source"],
        "INVALID_VALUES": ["tick_size"],
    }}]}
    assert stage_rules(rules)["passed"] is True


@pytest.mark.parametrize(("route", "message"), [
    ("IRT>BTC@BTCIRT|BTC>USDT@BTCUSDT|USDT>IRT@USDTIRT", "requires 4 to 4 cycle legs"),
    (PAPER_ROUTE.replace("ETHIRT", "BTCIRT", 1), "does not support the paper leg"),
])
def test_paper_cycle_rejects_routes_outside_runtime_policy(tmp_path, route, message):
    rules = tmp_path / "rules.json"
    rules.write_text('{"markets":[]}', encoding="utf-8")
    result = stage_rules(rules, route)
    assert result["passed"] is False
    assert message in result["cycle_error"]


def test_paper_cycle_reports_minimum_gates_without_changing_activation(tmp_path):
    rules = tmp_path / "rules.json"
    values = {"tick_size": "1", "step_size": "0.001", "min_notional": "1"}
    rows = [
        {**values, "symbol": symbol, "verification": {
            **dict.fromkeys(values, "OPERATOR_CONFIRMED"), "min_quantity": status,
        }, "source": "synthetic fixture"}
        for symbol, status in (
            ("ETHIRT", "VALUE_BASED_MINIMUM"), ("ETHUSDT", "DERIVED_FROM_MIN_NOTIONAL"),
        )
    ]
    rules.write_text(json.dumps({"markets": rows}), encoding="utf-8")
    result = stage_rules(rules, PAPER_ROUTE)
    assert result["passed"] is False
    assert result["owner_activation_present"] is False
    assert result["rejected_rule_details"] == {
        "ETHIRT": [{"row": 1, "issues": {"OWNER_ACTIVATION_REQUIRED": ["owner_activation"]}}],
        "ETHUSDT": [{"row": 2, "issues": {"DERIVED_MINIMUM_DISABLED": ["min_quantity"]}}],
    }


@pytest.mark.parametrize(("recording_format", "rules_complete"), [("rest", True), ("websocket", False)])
def test_full_run_archives_coverage_with_rule_results(tmp_path, monkeypatch, recording_format, rules_complete):
    monkeypatch.setattr(run_all, "ROOT", tmp_path)
    (tmp_path / "src" / "luna").mkdir(parents=True)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tools").mkdir()
    rules = tmp_path / "rules.json"
    values = {"tick_size": "1", "step_size": "0.001", "min_quantity": "0.001", "min_notional": "1"}
    rule_symbols = PAPER_MARKETS if rules_complete else PAPER_MARKETS[:-1]
    rules.write_text(json.dumps({"markets": [
        {**values, "symbol": symbol, "verification": dict.fromkeys(values, "OPERATOR_CONFIRMED"),
         "source": "synthetic fixture"}
        for symbol in rule_symbols
    ]}), encoding="utf-8")
    recordings = tmp_path / "recordings"
    recordings.mkdir()
    books = dict.fromkeys([*PAPER_MARKETS, "USDTIRT"], {"bids": [["10", "1"]], "asks": [["11", "1"]]})
    if recording_format == "rest":
        rows = [{"received_ms": 1000, "payload": {"status": "ok", **books}}]
    else:
        rows = [
            {"received_ms": 1000, "session_id": "fixture", "seq": index, "event": "publication",
             "raw": json.dumps({"push": {"channel": f"public:orderbook-{symbol}", "pub": {"data": book}}})}
            for index, (symbol, book) in enumerate(books.items(), start=1)
        ]
    capture = recordings / "capture.jsonl"
    capture.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    exit_code = run_all.main([
        "--skip-tests", "--rules", str(rules), "--cycle", PAPER_ROUTE, "--recordings", str(recordings),
        "--coverage-format", recording_format, "--coverage-span-ms", "1000", "3000", "1000",
    ])
    assert exit_code == (0 if rules_complete else 1)
    archive_path, = (tmp_path / "full_run_out").glob("*.zip")
    with zipfile.ZipFile(archive_path) as archive:
        assert {name.rsplit("/", 1)[-1] for name in archive.namelist()} == {
            "report.json", "summary.md", "coverage.json",
        }
        report = json.loads(archive.read(f"{archive_path.stem}/report.json"))
        coverage = json.loads(archive.read(f"{archive_path.stem}/coverage.json"))
        summary = archive.read(f"{archive_path.stem}/summary.md").decode("utf-8")
    assert report["all_stages_passed"] is rules_complete
    stages = {row["stage"]: row for row in report["stages"]}
    assert stages["rules"]["passed"] is rules_complete
    assert stages["rules"]["rules_sha256"] == hashlib.sha256(rules.read_bytes()).hexdigest()
    assert stages["coverage"]["joint_valid_windows"] == 1
    assert coverage["recording_format"] == recording_format
    assert set(coverage["markets"]) == set(books)
    assert coverage["files"][0]["sha256"] == hashlib.sha256(capture.read_bytes()).hexdigest()
    assert "Joint coverage: 1/2 planned windows" in summary
