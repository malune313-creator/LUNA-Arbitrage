# Luna stage 6 cloud rehearsal

**Verdict: Pending.** The offline rehearsal verified selected paper execution behaviors. The market session, loopback integration tests, and GitHub Actions remain open.

| Field | Value |
| --- | --- |
| Date and environment | 2026-12-01, isolated Codex Cloud state, Python 3.12.14 and 3.13.5 |
| Candidate | [PR #15](https://github.com/malune313-creator/LUNA-Arbitrage/pull/15), tested source commit `bb83365af834ec58e0256fc9b65bad46f274ec56` |
| Input | Five synthetic REST snapshots, five markets, fixed receive timestamps and synthetic rules |
| Cycle | Four legs, using the service default. The fixture includes BTCIRT, BTCUSDT, ETHIRT, ETHUSDT and the USDTIRT reference |

| Check | Result | Evidence |
| --- | --- | --- |
| CLI replay and rules loader | Passed on synthetic input | `python -m luna.mvp run --replay` with a synthetic rules JSON and a fresh state directory exited 0, reported one paper trade, and wrote one matching trade to the ledger. Runtime source matches the code from [the replay ordering change](https://github.com/malune313-creator/LUNA-Arbitrage/commit/7c97f0b3894f5fd9be1a085f4d7775de76626db8). |
| Replay and REST parity | Passed on synthetic input | Two replays and simulated REST yielded matching decisions and ledgers. Stable serialization was checked with three hash seeds. [Replay regression](../../tests/test_mvp_replay.py) |
| Freshness and restart | Passed in direct tests | Reference boundary at 5,000/5,001 ms, interrupted save and retry, and restart on both ledger formats. [Service regressions](../../tests/test_mvp_service.py) |
| Market eligibility and coverage | Pending | Requires recorded public data and dated rules for the selected cycle. |
| Readiness, traceability and target storage | Pending | Requires an isolated market session with advancing data, a decision traced to its raw input, and a backup restore on persistent storage. |
| Cloud test suite | 651 passed on each Python version | The full run collected 669 cases on each version. The other 18 hit `PermissionError` on local socket creation in the dashboard and recorder tests. A second run deselecting those exact cases passed on both versions. Source and tests compiled on both versions. |
| GitHub Actions | Pending | The jobs for the tested commit ended before runner assignment and recorded no steps. [GitHub Actions](https://github.com/malune313-creator/LUNA-Arbitrage/actions/runs/46717852547) |

## Remaining test run

From a checkout of the integration branch, create and activate a virtual environment using Python 3.12 or 3.13. Install the project and run the complete suite in an environment that can open local TCP sockets.

```bash
python -m pip install -e ".[test]"
python -m pytest -q
python -m compileall -q src tests
```

If reporting only the tests affected by the cloud socket restriction, run `python -m pytest -q tests/test_mvp_web.py tests/test_recorder.py tests/test_ws_recorder.py`. Record the commit, Python version, and test summary.

Use the [acceptance report template](STAGE_6_ACCEPTANCE_TEMPLATE.md) for the market session when the deferred inputs and host access are available.
