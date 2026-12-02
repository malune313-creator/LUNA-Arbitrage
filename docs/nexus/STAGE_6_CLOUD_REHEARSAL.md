# Luna stage 6 cloud rehearsal

**Verdict: Pending.** The offline rehearsal verified selected paper execution behaviors. The market session, loopback integration tests, and GitHub Actions remain open.

| Field | Value |
| --- | --- |
| Date and environment | 2026-12-01, isolated Codex Cloud state, Python 3.12.14 and 3.13.5 |
| Candidate | [PR #15](https://github.com/malune313-creator/LUNA-Arbitrage/pull/15), latest source tested `59add49e77d030af58b6d5096e33bd39ec3cef16` |
| Input | Five synthetic REST snapshots, five markets, fixed receive timestamps and synthetic rules |
| Cycle | Four legs, using the service default. The fixture includes BTCIRT, BTCUSDT, ETHIRT, ETHUSDT and the USDTIRT reference |

| Check | Result | Evidence |
| --- | --- | --- |
| CLI replay and rules loader | Passed on synthetic input | `python -m luna.mvp run --replay` with a synthetic rules JSON and a fresh state directory exited 0, reported one paper trade, and wrote one matching trade to the ledger. Runtime source matches the code from [the replay ordering change](https://github.com/malune313-creator/LUNA-Arbitrage/commit/7c97f0b3894f5fd9be1a085f4d7775de76626db8). |
| Replay and REST parity | Passed on synthetic input | Two replays and simulated REST yielded matching decisions and ledgers. Stable serialization was checked with three hash seeds. [Replay regression](../../tests/test_mvp_replay.py) |
| Freshness and restart | Passed in direct tests | Reference boundary at 5,000/5,001 ms, interrupted save and retry, and restart on both ledger formats. [Service regressions](../../tests/test_mvp_service.py) |
| Cycle and rules preflight | Passed on synthetic rules | The example cycle passed with complete synthetic rules. In the repository candidate, ETHUSDT is missing and Luna rejects the BTCIRT, BTCUSDT and ETHIRT rows. The preflight reports each rejected field and row. [Preflight and evidence](STAGE_6_ACCEPTANCE_TEMPLATE.md#check-the-cycle-and-rules-before-capture) |
| Capture coverage | Passed on synthetic REST and WebSocket input | The tool reports valid windows per market and joint coverage for the cycle and reference. The WebSocket rehearsal checks the 5,000 ms age boundary, connection resets and sequence gaps. [Coverage procedure](STAGE_6_ACCEPTANCE_TEMPLATE.md#measure-joint-coverage-for-the-cycle-and-reference) |
| Market eligibility and coverage | Pending | Requires verified rules for the selected cycle and a real market recording with measured coverage. |
| Decision trace | Passed on synthetic input | The dashboard trade handler returned one trade. Its receive timestamp mapped uniquely to raw JSONL record 3. Replay through that record regenerated the same trade and decision. |
| Backup and restore | Passed in isolated cloud directories | Restoring the combined ledger and replaying the archived input preserved the trade and balances without adding a trade. |
| Market readiness and target storage | Pending | Requires an isolated market session with advancing data, a trace on the market recording, and a backup restore on the target persistent storage. |
| Latest cloud test suite | 664 passed on each Python version | Python 3.12.14 and 3.13.5 completed the offline subset including capture evidence packaging. The same 18 loopback cases were deselected because this environment blocks local socket creation. |
| GitHub Actions | Pending | The jobs for `dd59641` ended before runner assignment and recorded no steps. [GitHub Actions](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46777761377) |

## Trace and restore evidence

Both Python versions produced identical evidence with different hash seeds. The rehearsal ran against `2f19c3a72488d04b325d2123d8721345d9ae7d28`, whose runtime and test files match the initial tested source commit `bb83365af834ec58e0256fc9b65bad46f274ec56`.

- **Raw input** uses the five-market payload from [the replay regression](../../tests/test_mvp_replay.py). It repeats at 1,000 ms intervals from 1,000,000 ms. The synthetic rules use tick sizes of 1 for IRT markets and 0.01 for USDT markets, quantity step and minimum quantity of 0.000001, and minimum notional of 0.01. The raw input and rules use sorted JSON keys, compact separators and a trailing LF. Rule entries are sorted by symbol with source `synthetic replay fixture` and `OPERATOR_CONFIRMED` for the four fields.
- **Decision reconstruction** starts with the `/api/trades` handler response. The trade timestamp `1002000` points to record 3. Replaying the first two records in a fresh directory produced zero trades. Including record 3 reproduced the `ALLOWED` decision and the trade for `IRT>ETH@ETHIRT|ETH>USDT@ETHUSDT|USDT>BTC@BTCUSDT|BTC>IRT@BTCIRT`. The trade amount was `10000000` IRT and the resulting simulated balance was `100115487.9000000000` IRT.
- **Backup restore** copied the archive, rules and combined ledger. The ledger restored byte for byte into a fresh state directory. A new process replayed the full archive using the restored rules. The trade count remained 1 and the balances, realized amounts and trade record matched the original.

| Evidence | SHA-256 |
| --- | --- |
| Raw JSONL archive | `6c2b9af2f4369d5bfaf104b2c41effe7fa32371f340051decc14010c9e37bb37` |
| Raw JSONL record 3, including LF | `31aa7f505e82bc114e00cc176c52d6a7445b68d5a0649a3b971644d206d1e939` |
| Synthetic rules JSON | `8a3a29fe64635e76cf798b64cc1f8ffe4f22971c91c7f9857d603db7d85ad068` |
| Ledger backup | `48dcca686bcfb2582955259e25df00721df0147f551e6df1e05df409e9a23a78` |

## Risk gate rehearsal

On Python 3.12 and 3.13, the normal replay command processed the same synthetic snapshots in a fresh state directory for each case. The unchanged baseline recorded one trade. Each blocked case recorded zero trades and left the ledger file absent.

| Input change | Result recorded in status |
| --- | --- |
| Empty rules file | Five `UNVERIFIED_MARKET_RULES` exclusions and `NO_VERIFIED_MARKET_RULES` as the execution block reason |
| BTCIRT tick verification marked `UNKNOWN` | One `UNVERIFIED_MARKET_RULES` exclusion and zero candidate routes |
| BTCIRT order book omitted from the archive | One `NO_BOOK` exclusion and zero candidate routes |
| `STOP` file present | Three decisions rejected with `KILL_SWITCH`, with zero trades. After removing the file in the isolated state and restarting, replay recorded one trade |

The dashboard gate table and snapshot log count the missing-input reasons alongside feed gate rejections. The [service regression](../../tests/test_mvp_service.py) checks both output surfaces. With this change, the offline subset passed **652 tests** on each Python version, with the same 18 loopback cases deselected. Source and tests compiled on both versions.

## Offline dashboard and recorder checks

On Python 3.12.14 and 3.13.5, an offline rehearsal exercised the dashboard and recorder paths with in-memory transports.

- Dashboard requests went through the HTTP handler. Bearer authentication, write rejection, readiness based on snapshot age and the response for both ledger formats matched expectations.
- The REST recorder received scripted responses. It capped the rate-limit delay, recorded the valid response after recovery, and stopped when consecutive failures reached the configured limit.
- The WebSocket client rejected an invalid upgrade accept key. The recorder handled a valid upgrade, sent subscription and keepalive responses, and preserved the raw publication.

Direct attempts to create a loopback TCP socket and a local socket pair returned permission errors in the command sandbox. The retry requesting network access was canceled before it returned a result. The 18 socket integration cases remain open. The in-memory checks provide separate evidence for the application behavior.

## Remaining test run

From a checkout of the integration branch, create and activate a virtual environment using Python 3.12 or 3.13. Install the project and run the complete suite in an environment that can open local TCP sockets.

```bash
python -m pip install -e ".[test]"
python -m pytest -q
python -m compileall -q src tests
```

If reporting only the tests affected by the cloud socket restriction, run `python -m pytest -q tests/test_mvp_web.py tests/test_recorder.py tests/test_ws_recorder.py`. Record the commit, Python version, and test summary.

Use the [acceptance report template](STAGE_6_ACCEPTANCE_TEMPLATE.md) for the market session when the deferred inputs and host access are available.

## Evidence package rehearsal

The full-run command generated four evidence packages from the five synthetic REST snapshots, using the planned span `[1000000, 1005000)` and 1,000 ms windows. On both Python versions, complete synthetic rules exited 0 and the repository candidate rules exited 1. Each archive retained `coverage.json`, `report.json`, and `summary.md` and reported joint coverage of 5/5 for the synthetic input. The rules and capture hashes matched the input files in every run.

The combined rehearsal archive `Luna-stage6-synthetic-rehearsal-59add49.zip` contains both inputs and results for Python 3.12.14 and 3.13.5. SHA-256 `be35c511ea733d75d10688c4d1aba7a21cc793126bbea4d7dab7374d84d75bed`.

## Report command portability

The full-run command builds its module search path with the operating system's path separator. The offline subset passed with this change on Python 3.12.14 and 3.13.5 in Linux. Windows execution and Python 3.15 remain unverified.
