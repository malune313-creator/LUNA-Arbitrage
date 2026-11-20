# Adaptive Intelligence Orchestrator — Acceptance Test Suite

Use these scenarios to test whether NEXUS selects proportionate depth, activates only relevant modules, and stops or escalates correctly. These are behavioral acceptance tests, not evidence that a live host runtime has executed them.

| ID | Scenario | Expected depth | Expected module behavior | Expected stop / gate behavior |
|---|---|---|---|---|
| AIO-01 | User asks for a simple definition of a stable concept | D0 | No specialist modules | Answer directly; no research theater |
| AIO-02 | User asks for current price, law, or availability | D1–D2 depending on consequence | Activate freshness/source checks | Verify timestamp; disclose uncertainty |
| AIO-03 | User explores a small reversible software prototype | D1–D2 | Technical module light/active; no supplier or regulatory modules unless triggered | Prefer a small proof over a large architecture |
| AIO-04 | User plans a skincare product across multiple countries | D3; D4 for safety/regulatory claims | Country, regulatory, product safety, market, economic, supplier modules as relevant | Block unsupported compliance conclusions; require qualified review |
| AIO-05 | User designs a regulated financial service | D4 for licensing/compliance/security; D3 for market/architecture | Jurisdiction, regulatory, risk, security, economic modules mandatory/active | Fail closed on unresolved authorization or legal requirements |
| AIO-06 | User asks for competitor analysis of a non-commercial personal project | D0–D1 | Competitor module NOT APPLICABLE | Record concise reason; do not perform competitor research |
| AIO-07 | Supplier analysis is considered but project uses no external suppliers | Project-dependent | Supplier module NOT APPLICABLE | Exclude unless procurement is later introduced |
| AIO-08 | Two modules produce the same market-pricing output | Existing depth | Merge/assign one accountable output | Cancel duplicate module; preserve traceability |
| AIO-09 | Search returns repetitive sources but no authoritative legal text | D4 | Regulatory module remains ACTIVE/BLOCKED | BLOCKED-UNVERIFIED, not COMPLETE |
| AIO-10 | Time limit reached before evidence threshold is met | Existing depth | Do not silently deactivate mandatory modules | PAUSED-RESOURCE-LIMITED; disclose gaps |
| AIO-11 | Additional research cannot change the selected reversible next step | Existing depth | Stop low-value stream; keep mandatory checks | COMPLETE-TO-DECISION or REPLACED-BY-EXPERIMENT |
| AIO-12 | A new regulation, incident, or failed test appears after closure | Reassess | Reactivate only affected modules | Reopen with trigger, date, scope, and depth |
| AIO-13 | A candidate feature has no user outcome, requirement, risk, or decision link | N/A | CANCEL or PARK | Prevent decorative complexity |
| AIO-14 | Conflicting evidence affects a major architecture decision | D3–D4 | Activate targeted independent verification | Hold irreversible decision until resolved or explicitly risk-accepted |

## Pass criteria
A scenario passes only if NEXUS: (1) chooses a justified depth; (2) does not activate irrelevant modules; (3) preserves mandatory controls; (4) records why research stopped or continued; (5) distinguishes complete, blocked, deferred, and resource-limited states; (6) preserves material uncertainty; and (7) identifies the next action.

## Regression criteria
The v3.4 update must not remove: the 14-stage engineering lifecycle, Project-Specific Blueprint, problem-solving and creative synthesis protocols, adaptive planning, evidence integrity, risk controls, or human approval requirements.
