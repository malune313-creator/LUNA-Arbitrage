# Read-only recorder for Nobitex order books

Purpose: produce recorded snapshots (the evidence the project lacks; see docs/THINK_TANK in the TOC analysis) that the analysis and replay tools read.

## Run on your own machine
```
PYTHONPATH=src python3 -m luna.recorder --out-dir ./recordings --interval 5
```
- Polls `GET https://apiv2.nobitex.ir/v3/orderbook/all` every 5 s (interval must be at least 1 s).
- Writes hourly files `nobitex_orderbook_all_<UTC>.jsonl`, one JSON object per line: `source`, `received_ms`, `request_start_ms`, `request_end_ms`, `payload`.
- Stop with Ctrl+C. Send the files to be analyzed.

## Guarantees and limits
- GET only. No headers with credentials, no keys, no order or account endpoints.
- HTTPS only (plain http is refused outside tests).
- Local rate budget: 60 requests per minute (conservative; the exchange's own limit for this endpoint is not stated in the docs, UNVERIFIED M-17).
- Rate-limit replies are honored: sleep for the requested backOff, capped at 30 s.
- Payloads whose status is not `ok` are not recorded.
- After 20 consecutive failures the recorder stops with exit code 1 and does not keep hammering the endpoint.
- Timing fields let latency be measured from real requests (M-11).

## Not verified
- Behavior of the exchange under long runs (hours) and its response to sustained 5-second polling.
- Whether `lastUpdate` in the payload is a change time (it is not; see docs/RECORDED_SNAPSHOT_ANALYSIS.md).
