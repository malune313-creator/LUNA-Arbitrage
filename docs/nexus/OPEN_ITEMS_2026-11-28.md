# Open items and their owners, 2026-11-28 (NEXUS G2)

Paper only. No keys, no orders, no withdrawals. Every number below must carry its source and date.

| # | Item | Status | What is built | Who completes it | How it is answered later |
|---|---|---|---|---|---|
| 1 | `min_quantity` rule | DONE in code (DECISION-8: value-based minimum, 0 base minimum). Rules file NOT deployed. | `VALUE_BASED_MINIMUM` in `rules.py`, 6 tests | Owner approves activation: adds `owner_activation` block (approved_by, approved_on) to the rules file by hand; gate is off until then | `run.json` labels the rule status |
| 2 | `max_reference_age_ms` | DONE: 5000 ms (DECISION-7) | constant, recorded | — | — |
| 3 | Per-decision freshness | BUILT, NOT WIRED | `decision_freshness` with reason codes | Owner approves wiring | `reason` field in journal |
| 4 | Live depth for one week | OPEN | `data_log` manifest and 7-day prune | Operator runs the recorder (runbook below) | `manifest.json` with SHA-256 |
| 5 | Latency | OPEN | benchmark tool exists | Operator runs `tools/nobitex_latency_benchmark` read-only | Operator result file, dated |
| 6 | Slippage and recurrence gates | NOT WIRED | modules exist, values synthetic | Owner sets values; then wiring with fail-closed defaults | `reasons` in summary |
| 7 | Fee tiers (VIP) | OPEN | base tier only, documented | Operator checks account tier | `limitations.fee` in run.json |
| 8 | Persistent storage | OPEN | none | Owner decides (cost, location) | — |
| 9 | Dashboard counters | OPEN | luna-sim dashboard | Owner reads the numbers and sends them | — |
| 10 | Written acknowledgement of DECISION-3 and DECISION-5 | OPEN | recorded in STATUS | Owner | — |
| 11 | Render workspace | OPEN | — | Owner selects; read-only queries after | — |
| 12 | `origin` repository location | OPEN | push goes to current origin | Owner confirms | — |

## Operator runbook: one week of public data (items 4, 5)

1. Choose the channels to record, for example `public:orderbook-BTCIRT public:trades-BTCIRT`. Public channels only.
2. Run the recorder for seven days, writing to a single directory (run from the repo root; `PYTHONPATH=src` is required):
   `PYTHONPATH=src python tools/nobitex_ws_recorder/recorder.py --channels <list> --hours 168 --out-dir recordings/nobitex/websocket`
3. Once a day, build the manifest:
   `PYTHONPATH=src python -c "from pathlib import Path; from luna.data_log import write_manifest; write_manifest(Path('recordings/nobitex/websocket'), Path('recordings/manifest.json'))"`
4. After seven days, run the journal on each recording file:
   `PYTHONPATH=src python -c "from pathlib import Path; from luna.journal import run_journal; run_journal(Path('<file>.jsonl'), Path('journal/<name>'))"`
5. Run the latency benchmark separately, read-only, on the host that will run LUNA: `python tools/nobitex_latency_benchmark/bench.py --symbol BTCIRT --count 300 --delay 1.0 --out-dir ./bench_out`. Keep its output with its date.
6. Send the directory with `manifest.json`, `journal/*/run.json` and `summary.json`. Do not send any key.

Retention: `prune_older_than` is a dry run by default. Delete only after reviewing its output.

## Answering questions after the week

- "Which route, when, at what size?" → `journal.jsonl`: `received_utc`, `route_id`, `amount`.
- "Why was it refused?" → `reason` in the same line.
- "Which data was it?" → `run.json`: `recording_sha256`, `recording_file`, time range.
- "What was not verified?" → `run.json`: `limitations`.
- "How much profit?" → `summary.json`: `best_screen_net_profit`. It is a screen figure, not a profit claim.
