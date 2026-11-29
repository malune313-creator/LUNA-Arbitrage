# Open items and their owners, 2026-11-28 (NEXUS G2)

Paper only. No keys, no orders, no withdrawals. Every number below must carry its source and date.

| # | Item | Status | What is built | Who completes it | How it is answered later |
|---|---|---|---|---|---|
| 1 | `min_quantity` rule | DONE in code (DECISION-8: value-based minimum, 0 base minimum). Rules file NOT deployed. | `VALUE_BASED_MINIMUM` in `rules.py`, 6 tests | Owner approves activation: adds `owner_activation` block (approved_by, approved_on) to the rules file by hand; gate is off until then | `run.json` labels the rule status |
| 2 | `max_reference_age_ms` | DONE: 5000 ms (DECISION-7) | constant, recorded | — | — |
| 3 | Per-decision freshness (5 s) | WIRED 2026-11-29 (owner approved) | hunt `max_book_age_ms=5000`; `decision_freshness` at decision time | — | `STALE_AT_DECISION` in decisions |
| 4 | Live depth for one week | OPEN | `data_log` manifest and 7-day prune | Operator runs the recorder (runbook below) | `manifest.json` with SHA-256 |
| 5 | Latency | OPEN | benchmark tool exists | Operator runs `tools/nobitex_latency_benchmark` read-only | Operator result file, dated |
| 6 | Slippage and recurrence gates | NOT WIRED | modules exist, values synthetic | Owner sets values; then wiring with fail-closed defaults | `reasons` in summary |
| 7 | Fee tiers (VIP) | OPEN | base tier only, documented | Operator checks account tier | `limitations.fee` in run.json |
| 8 | Persistent storage | OPEN | none | Owner decides (cost, location) | — |
| 9 | Dashboard counters | OPEN | luna-sim dashboard | Owner reads the numbers and sends them | — |
| 10 | Written acknowledgement of DECISION-3 and DECISION-5 | OPEN | recorded in STATUS | Owner | — |
| 11 | Render workspace | OPEN | — | Owner selects; read-only queries after | — |
| 12 | `origin` repository location | OPEN | push goes to current origin | Owner confirms | — |
| 13 | Simulation dashboard token exposed in chat (2026-11-29) | OPEN, urgent | — | Owner rotates `LUNA_SIM_TOKEN` in Render, then opens the dashboard with the new value | — |
| 14 | luna-sim deploy `update_failed` 2026-11-29 14:22 | Watchdog added (`f4ddfa9`); cause not determined | heartbeat and stall dump in `render_sim.py` | Operator reads logs for `WATCHDOG` after the next deploy | `docs/nexus/SESSION_LOG_2026-11-29.md` |
| 15 | `healthCheckPath` for luna-sim | OPEN | `/healthz` is served by `web.py` | Owner approves setting `/healthz` in Render | — |
| 16 | luna-arbitrage-mvp plan and availability | OPEN | service on `free`, silent since 16:05 UTC 2026-11-29 | Owner chooses plan or retirement | — |
| 17 | luna-sim badge BLOCKED on a paper run | DONE `3fafba9` | `execution_blocked_reason` is null; disclaimer in `execution_note` and `labels` | — | — |
| 18 | Random gate test values (`ea32f77`) | DONE as tests only | `tests/test_gates_random_sweep.py`; not owner values | Owner sets real values (item 6) | — |
| 19 | Simulation virtual ledger lost on each deploy | OPEN | state under `/tmp/luna-sim` | Owner decides persistent storage (item 8) | — |

## Operator runbook: one week of public data (items 4, 5)

Format note (fixed 2026-11-28): the journal reads REST snapshots written by `src/luna/recorder.py`
(`received_ms` + `payload`). It does NOT read WebSocket recordings from `tools/nobitex_ws_recorder`;
those hold raw frames and are kept for connection-quality checks only.

Run from the repository root. Public data only, no keys.

1. Record REST snapshots of `/v3/orderbook/all` for seven days, one poll every 5 s (12 per minute, under the 60/min ceiling):
   `PYTHONPATH=src python3 src/luna/recorder.py --out-dir recordings/nobitex/rest --interval 5`
   Stop with Ctrl+C only when the week is complete; the recorder runs until then.
2. Once a day, build the manifest:
   `PYTHONPATH=src python3 -c "from pathlib import Path; from luna.data_log import write_manifest; write_manifest(Path('recordings/nobitex/rest'), Path('recordings/manifest.json'))"`
3. After seven days, run the journal on each recording file:
   `PYTHONPATH=src python3 -c "from pathlib import Path; from luna.journal import run_journal; run_journal(Path('<file>.jsonl'), Path('journal/<name>'))"`
4. Latency, read-only, on the host that will run LUNA:
   `python3 tools/nobitex_latency_benchmark/bench.py --symbol BTCIRT --count 300 --delay 1.0 --out-dir ./bench_out`. Keep its output with its date.
5. Optional connection-quality check: `PYTHONPATH=src python3 tools/nobitex_ws_recorder/recorder.py --channels public:orderbook-BTCIRT public:trades-BTCIRT --hours 24 --out-dir recordings/nobitex/websocket`.
6. Send the directory with `manifest.json`, `journal/*/run.json` and `summary.json`. Do not send any key.

A one-command check of steps 1 to 4 on the laptop: `python3 tools/laptop_probe/probe.py` (about 16 minutes; sends one zip).

Retention: `prune_older_than` is a dry run by default. Delete only after reviewing its output.

## Answering questions after the week

- "Which route, when, at what size?" → `journal.jsonl`: `received_utc`, `route_id`, `amount`.
- "Why was it refused?" → `reason` in the same line.
- "Which data was it?" → `run.json`: `recording_sha256`, `recording_file`, time range.
- "What was not verified?" → `run.json`: `limitations`.
- "How much profit?" → `summary.json`: `best_screen_net_profit`. It is a screen figure, not a profit claim.
