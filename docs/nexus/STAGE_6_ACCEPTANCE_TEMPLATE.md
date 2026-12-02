# Luna migration acceptance report template

Use one copy per paper acceptance session. Record each result as **Passed**, **Failed**, or **Pending** and link the evidence. A synthetic rehearsal can verify software behavior. Market acceptance requires recorded public market data, verified rules, and recovery on the target storage.

## Session and inputs

| Field | Value |
| --- | --- |
| Session ID, operator and UTC window | |
| Candidate commit, Python version and CI run | |
| Host, feed source and isolated state directory | |
| Input type (synthetic or recorded), archive location and SHA-256 | |
| Rules version, SHA-256 and dated evidence | |
| Ordered cycle, leg count, origin asset and starting capital | |
| Fee tier, book age limit and configuration revision | |

Service builds that retain the four-leg default require a four-leg candidate. Record an explicit policy decision and the tested configuration before using a three-leg candidate.

## Coverage and behavior

| Check | Expected evidence | Result and link |
| --- | --- | --- |
| Input and market coverage | Actual UTC span, valid windows over planned windows per symbol and for the complete route and reference, reconnects and gaps | |
| Market eligibility | Dated evidence for tick, quantity step, supported minimums, fee and deduction asset for every leg | |
| Readiness and live feed progress | Readiness status and advancing timestamps during the isolated session | |
| Decisions and replay | Match route IDs, amounts, balances and reason codes for identical inputs and clocks. Report candidate, acceptance and rejection counts, including zero eligible opportunities if observed | |
| Decision-time freshness | Confirm the configured boundary for route books and the cross-rate reference | |
| Traceability | Reconstruct one decision from its run ID, raw input, rules version and decision time | |
| Interrupted save and retry | Failure before commit leaves no duplicate marker. Restart and replay records one trade for the synthetic fault case | |
| Restart and restore | A committed trade survives restart and backup restore. Unchanged input does not add a trade | |
| CI | Link the full test and compile results for the candidate commit | |

## Check the cycle and rules before capture

Use the proposed route ID and the exact rules file planned for the paper session. The command checks the route structure and uses the same rule validation as the service.

```bash
python tools/full_run/run_all.py --skip-tests --rules "$LUNA_MARKET_RULES_PATH" \
  --cycle 'IRT>ETH@ETHIRT|ETH>USDT@ETHUSDT|USDT>BTC@BTCUSDT|BTC>IRT@BTCIRT'
```

The example is the four-leg synthetic rehearsal route. Substitute the route selected for the session. In the generated `report.json`, retain the rules SHA-256, ordered leg markets, reference book and any `missing_rule_symbols` or `rejected_rule_symbols`. Each rejected symbol has row numbers and field-level issues under `rejected_rule_details`. A blocked cycle returns exit code 1. Include the reference book in coverage even when it is outside the route. Record dated rule and fee evidence and measure market coverage during the acceptance session.

Running the example against the repository's [candidate rules file](../../artifacts/nobitex/market_rules_candidate_2026-11-24.json) returned these blockers.

| Markets | Evidence still needed |
| --- | --- |
| ETHUSDT | A rules row with verified values and a dated source |
| BTCIRT, BTCUSDT, ETHIRT | Written source, verified tick size, quantity step and supported minimum quantity. The numeric values for those three fields are empty in the candidate rows. |
| ETHIRT | Verification for minimum order value |

The same runtime checks also explain when a value-based minimum needs owner activation or a derived minimum is disabled. The preflight report records the gate state.

## Measure REST recording coverage

After capture, run the coverage report against the REST JSONL file or all rotated files for the session. Set the bounds from the planned capture schedule in Unix milliseconds. Use a window length that matches the planned sampling cadence. Include every market in the chosen cycle and the reference it depends on.

```bash
python -m luna.capture_coverage recordings/rest/*.jsonl \
  --symbols BTCIRT BTCUSDT ETHIRT ETHUSDT USDTIRT \
  --start-ms "$LUNA_CAPTURE_START_MS" --end-ms "$LUNA_CAPTURE_END_MS" \
  --window-ms 5000 --joint-max-age-ms 5000 > coverage.json
```

Record `valid_windows / planned_windows` per symbol and attach `coverage.json`. A window counts once per market if it contains a valid book for that market. Empty windows at the start and end of the planned span count toward the denominator. The report includes the first and last received times, intervals with no snapshots, and SHA-256 for each input file.

## Measure raw WebSocket recording coverage

Pass all rotated JSONL files from the WebSocket recorder, including files that begin before the planned coverage span.

```bash
python -m luna.capture_coverage recordings/nobitex/websocket/*.jsonl \
  --format websocket --symbols BTCIRT BTCUSDT ETHIRT ETHUSDT USDTIRT \
  --start-ms "$LUNA_CAPTURE_START_MS" --end-ms "$LUNA_CAPTURE_END_MS" \
  --window-ms 5000 --joint-max-age-ms 5000 > ws-coverage.json
```

Per-market coverage counts windows with at least one valid full order book on that market's public channel. A book received in an earlier window contributes to that earlier window. Snapshot gaps identify windows with no order-book publication for any requested market. A window with only invalid publications can still count as observed while contributing zero valid books. The first and last received times cover all recorder rows in the span, including control messages.

Use `connection_events` to identify disconnects, failed connection attempts and successful reconnects. A successful connection in the planned span counts as a reconnect when the supplied files contain an earlier successful connection in the same recorder session. Keep the event times and snapshot gaps with the acceptance evidence.

## Measure joint coverage for the cycle and reference

Pass only the selected cycle's markets and required reference to `--symbols`. Record `joint_coverage.valid_windows / planned_windows` alongside the individual-market ratios.

- For REST, a joint window contains at least one successful response with a valid order book for every requested symbol in that response.
- For WebSocket, a joint window contains at least one requested order-book frame after which all requested books are valid and within the age limit. Use full books received inside the planned span. A book expires when its age exceeds the limit, and an invalid update retires the corresponding book. Connection boundaries, sequence gaps and a regressing receive clock reset the accumulated books. Evaluate each recorder session independently.

The acceptance freshness limit is 5,000 ms. For an offline comparison, rerun the WebSocket report with different `--joint-max-age-ms` values on the same files, symbols and window boundaries. Joint coverage measures input availability. Record rule eligibility and paper decisions in their own rows above.

## Package the capture evidence

Use one directory containing the raw JSONL parts from the same capture. Supply the selected route ID, the rules file and the planned capture bounds.

```bash
python tools/full_run/run_all.py --skip-tests \
  --rules "$LUNA_MARKET_RULES_PATH" --cycle "$LUNA_PAPER_ROUTE_ID" \
  --recordings recordings/rest --coverage-format rest \
  --coverage-span-ms "$LUNA_CAPTURE_START_MS" "$LUNA_CAPTURE_END_MS" 5000
```

For raw WebSocket recordings, use their directory and `--coverage-format websocket`. The archive contains `report.json` with the rule verdict and file hash, `summary.md` with joint coverage, and `coverage.json` with the source file hashes and measurement. The raw recordings stay in their capture directory. Store the archive with them.

A structurally valid but blocked cycle still produces coverage and the command exits 1. Review the measured ratios and capture gaps before completing the coverage row. The acceptance session also requires its full test and recovery evidence.

### Run the package command in Windows CMD

Open the extracted repository folder that contains `pyproject.toml`, `src`, and `tools`. Type `cmd` in the File Explorer address bar and press Enter to open CMD in that folder. Confirm the script and the available Python versions.

```cmd
dir tools\full_run\run_all.py
py --list
py -3.12 tools\full_run\run_all.py --help
```

Choose the installed Python version. The cloud rehearsal covers 3.12 and 3.13. From CMD, use double quotes around the route ID and paths, and use a caret at the end of each continued line.

```cmd
py -3.12 tools\full_run\run_all.py --skip-tests ^
  --rules "%LUNA_MARKET_RULES_PATH%" --cycle "%LUNA_PAPER_ROUTE_ID%" ^
  --recordings "recordings\rest" --coverage-format rest ^
  --coverage-span-ms %LUNA_CAPTURE_START_MS% %LUNA_CAPTURE_END_MS% 5000
```

Set the variables to the selected rules file, route, and numeric Unix millisecond bounds. The `Report:` line gives the ZIP path inside `full_run_out`.

## Outcome

- **Session verdict** (Passed, Failed, or Pending)
- **Open work and owner**
- **Evidence archive and reviewer**

The final Stage 6 verdict remains **Pending** while required market, recovery or CI evidence is missing. [Stage 6 architecture and build order](../v2/ARCHITECTURE.md#13-nexus-design-and-migration-on-the-current-luna-pipeline)
