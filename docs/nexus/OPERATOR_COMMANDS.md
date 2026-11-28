# Operator commands (run from your own machine or VPS)

These steps need a network path or a machine the sandbox cannot reach. Nothing here sends orders or uses keys.
Requires Python 3.12 or newer. Run from the repository root.

## 0. Setup
```
git checkout mvp/paper-pipeline
git pull
python -m pip install -e .
python -m pytest -q          # expect: all tests pass (491 at commit a9fdf51)
```
Windows PowerShell: same commands; use `py -3.12` if `python` points to another version.

## 1. Public options snapshot (for tick and step research)
Linux:
```
curl -s https://apiv2.nobitex.ir/v2/options -o nobitex_options.json
```
PowerShell:
```
Invoke-WebRequest -Uri https://apiv2.nobitex.ir/v2/options -OutFile nobitex_options.json
```
Send back `nobitex_options.json`. It is public data and contains no credentials.

## 2. Market rules file
```
python tools/nobitex_market_rules/extract.py nobitex_options.json --out config/exchanges/market_rules.json
```
This writes `tick_size`, `step_size` and `min_quantity` as null. They stay null until someone verifies them.
To make a market executable, set its `tick_size`, `step_size` and `min_quantity` to positive values, and set the matching
`verification` entries to `OPERATOR_CONFIRMED` only when you have read them from the official order form.
`min_notional` may stay `OFFICIAL_DOCUMENTED`. Do not copy a precision value into `tick_size`.
Commit the file (Render has no persistent disk) and set on Render:
`LUNA_MARKET_RULES_PATH=config/exchanges/market_rules.json`

## 3. Latency benchmark (run on the machine that will host LUNA)
```
python tools/nobitex_latency_benchmark/bench.py --symbol BTCIRT --count 300 --delay 1.0 --out-dir bench_out
```
Send back `bench_out/latency_summary.json` and `bench_out/latency_samples.csv`.

## 4. REST snapshots for the journal (run from the repository root, 1 hour first)
The journal reads REST snapshots of `/v3/orderbook/all` (format `received_ms` + `payload`). It does not read WebSocket recordings.
```
PYTHONPATH=src python3 src/luna/recorder.py --out-dir recordings/nobitex/rest --interval 5 --max-polls 720
```
`--max-polls 720` is one hour at one poll per 5 s (12 per minute, under the 60/min ceiling). For a week, remove `--max-polls`.
Send back the `.jsonl` files and the printed count.

Optional, connection quality only (not journal input):
```
PYTHONPATH=src python3 tools/nobitex_ws_recorder/recorder.py --channels public:orderbook-BTCIRT public:trades-BTCIRT --hours 1 --out-dir recordings/nobitex/websocket
```

## 5. Render health (read-only)
- Dashboard: https://dashboard.render.com/web/srv-dc122ghksfps73fj5o10
- Health: https://luna-arbitrage-mvp.onrender.com/healthz
- Expected in logs: `poll ok source=ws books=...`. If you see `poll failed`, copy the line.

## What to send back
1. `nobitex_options.json`
2. Screenshot of the order form minimums and step for BTCIRT and BTCUSDT, if the file cannot be made from step 1
3. `bench_out/latency_summary.json`
4. One REST recording (`.jsonl`) from section 4
5. Confirmation that the Render dashboard is running, or the last log line you see
