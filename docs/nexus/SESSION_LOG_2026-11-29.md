# Session log, 2026-11-29 (UTC unless marked)

Paper only. No keys, no orders, no withdrawals. No secret is recorded here. Each line carries one tag:

- OBSERVED: seen in a Render log, deploy event, or repository command output.
- CHANGED: a change made in this repository, with its commit.
- OWNER: a statement or decision by the owner, in the owner's words where possible.
- HYPOTHESIS: a possible cause that has not been confirmed.
- OPEN: needs an owner decision or an operator action.

## Code and commits (branch `mvp/paper-pipeline`)

- CHANGED `4025755`: minimum-edge gate (`LUNA_MIN_EDGE_RATIO`, default 0), assessment of the 0.3 % proposal. 631 tests passed.
- CHANGED `f391dbd`, `5568e60`: NEXUS documents (live-readiness model, futures scope-change intake). Documentation only.
- CHANGED `f4ddfa9`: `tools/paper_simulation/render_sim.py` gained a `PollTracker`, a `watchdog_loop` (heartbeat every minute; when a poll or the gap between polls exceeds 60 s, the thread stacks are printed once per stall), and `tests/test_render_sim_watchdog.py` (7 tests). No trading path changed.
- CHANGED `ea32f77`: `tests/test_gates_random_sweep.py`. Seeded random sweep (seed 20261129) of the slippage and recurrence gate invariants. The random limits are TEST VALUES ONLY. They are not owner-approved and no live or simulation path uses them.
- CHANGED `3fafba9`: luna-sim no longer sends `execution_blocked_reason` as a constant. The badge was showing BLOCKED on a paper run because of that constant. The simulation disclaimer moved to `execution_note` and stays in `labels`. Gates, rules, and values did not change. Tests: 642 passed.
- OBSERVED: `tools/full_run/run_all.py` passed on `4025755` (tests, compile, rules). Report: `full_run_out/20261129T154123Z.zip`.

## Render deploys and incidents

- OBSERVED: luna-arbitrage-mvp deployed `4025755` at 14:04:43 and it went `live`.
- OBSERVED: luna-sim deploy `dep-dc631metlv9c739u71sg` of `4025755` ended `update_failed` at 14:22:27 with "Timed Out". The new instance `zggb5` logged its startup and the dashboard on `0.0.0.0:10000`, then logged its last poll at 14:04:49. No further line from it, no `poller stopped`, and no crash line appeared. A new instance `4drr4` started at 14:22:37 and logged normally.
- OBSERVED: after the failed deploy the service kept serving through `4drr4` until the next deploy.
- HYPOTHESIS: the poller stopped producing output after one poll. Cause not determined. Candidates: a stall inside the first poll after the WebSocket started, or Render not marking the instance ready. The watchdog was added in `f4ddfa9` to answer this. No watchdog line has appeared since.
- OBSERVED: silent window on both services. luna-arbitrage-mvp: last log 16:05:25 UTC. luna-sim: last log 16:08:57 UTC. No `WATCHDOG` line and no event in the window.
- HYPOTHESIS: Render free instances stop after a period with no inbound HTTP request. This fits the window and is not confirmed in Render.
- OBSERVED: luna-sim service changed to plan `1c-2g` (updatedAt 16:58:31 UTC). The owner made this change. luna-sim then logged again from 16:58 onwards.
- OBSERVED: luna-arbitrage-mvp still on plan `free` and still silent at 17:37. Its status is open.
- OBSERVED: the workspace billing page showed plan Pro and the card ending 3822. This was seen in a screenshot. The workspace plan was not verified through the API.
- OBSERVED: at 17:34 and 17:41, pushes of test-only commits triggered luna-sim deploys. Each overlap produced two instances for a few minutes. The older one stopped on its own.
- OBSERVED: `/tmp/luna-sim` is the simulation's state directory. A deploy empties it, so the virtual ledger does not survive a deploy.

## Live data path (OBSERVED from logs)

- Feed: WebSocket, `source=ws`, about 150 to 170 fresh books per poll. USDTIRT reference is `VALID` and fresh (ages from 0 to about 8 s).
- Routes: `routes_found = 0` in every snapshot reviewed. Rejections seen: `STALE_ORDERBOOK`, `NEGATIVE_NET_PROFIT`, and `CROSS_RATE_UNCONFIRMED` on the simulation.
- Paper trades: zero. `applied: false` in every snapshot reviewed.
- Rules: `rules: {}` on luna-arbitrage-mvp, so no market is executable (fail closed, as designed). luna-sim uses labelled synthetic rules.
- Recorded data on disk: `analysis/hunt_record_2026-11-21*.jsonl`, 60 rows each, 123 routes. Those routes come from a pipeline run before the freshness gate and the verified-rules gate. They are not evidence. The `net_profit` values are not profit claims.

## Owner statements and decisions

- OWNER (earlier): freshness 5 s approved and wired (2026-11-29).
- OWNER: cooldown 300 s rejected; default 0 (DECISION-9).
- OWNER: minimum-edge gate default 0. The 0.3 % proposal is not adopted. Its assessment is in `MIN_EDGE_GATE_2026-11-29.md`.
- OWNER: no API key. Live order placement stays out of scope.
- OWNER: "I am the owner, apply it" (2026-11-29, evening). The slippage and recurrence values were not given. No values were invented and no gate was wired from that statement alone.
- OWNER: asked for a random test set for the gate logic. Delivered as test values only (`ea32f77`).
- OWNER: asked that the simulation show it can trade on real data with virtual capital. The simulation already did this in design. The badge was showing BLOCKED, which was corrected in `3fafba9`. No trade has occurred, because no route passed the gates.
- OWNER: wrote that they would create the Render Background Worker and disk themselves. Not seen in Render at the time of writing.

## Security

- OPEN: the dashboard token `LUNA_SIM_TOKEN` was pasted into the conversation twice on 2026-11-29. Treat it as exposed. Rotate it in Render's Environment for `luna-sim` (owner action, not done). The value is not recorded here.

## Open decisions (owner)

1. Slippage and recurrence values. Required before the gates can be wired in the `mvp` path.
2. Owner activation block for `VALUE_BASED_MINIMUM` markets, and the evidence for `min_quantity`.
3. Rotate the simulation dashboard token.
4. Whether luna-arbitrage-mvp keeps its free plan, moves to a paid plan, or is retired.
5. `healthCheckPath` for luna-sim. The code already serves `/healthz`. Render still has an empty value.
6. Persistent storage for the simulation's virtual ledger and recordings.
7. The one-week recording: who runs it, on what machine, with what retention.
8. Whether the laptop probe runs on the owner's network (needed for live Nobitex verification).

## Notes on certainty

- The Pro plan is seen only in a screenshot. The API still shows `free` for luna-arbitrage-mvp.
- The free-plan sleep explanation for the silent windows is a HYPOTHESIS, not confirmed in Render.
- The zero-route result on the simulation has two causes in the logs: `NEGATIVE_NET_PROFIT` and `STALE_ORDERBOOK`. Synthetic rules do not explain it.
