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
| Input and market coverage | Actual UTC span, valid windows over planned windows per symbol, reconnects and gaps | |
| Market eligibility | Dated evidence for tick, quantity step, supported minimums, fee and deduction asset for every leg | |
| Readiness and live feed progress | Readiness status and advancing timestamps during the isolated session | |
| Decisions and replay | Match route IDs, amounts, balances and reason codes for identical inputs and clocks. Report candidate, acceptance and rejection counts, including zero eligible opportunities if observed | |
| Decision-time freshness | Confirm the configured boundary for route books and the cross-rate reference | |
| Traceability | Reconstruct one decision from its run ID, raw input, rules version and decision time | |
| Interrupted save and retry | Failure before commit leaves no duplicate marker. Restart and replay records one trade for the synthetic fault case | |
| Restart and restore | A committed trade survives restart and backup restore. Unchanged input does not add a trade | |
| CI | Link the full test and compile results for the candidate commit | |

## Outcome

- **Session verdict** (Passed, Failed, or Pending)
- **Open work and owner**
- **Evidence archive and reviewer**

The final Stage 6 verdict remains **Pending** while required market, recovery or CI evidence is missing. [Stage 6 architecture and build order](../v2/ARCHITECTURE.md#13-nexus-design-and-migration-on-the-current-luna-pipeline)
