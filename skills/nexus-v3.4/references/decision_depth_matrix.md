# Decision Depth Matrix (D0–D4)

| Level | Use when | Minimum working method | Typical outputs | Exit condition |
|---|---|---|---|---|
| D0 Direct | Stable, familiar, low-impact, no freshness dependency | Answer from established knowledge; no unnecessary search | Direct answer | User need met; uncertainty immaterial |
| D1 Quick Scan | Narrow, reversible, low-impact; limited uncertainty | Focused check of directly relevant/authoritative evidence if needed | Short answer, caveat, next step | No material unknown likely to change action |
| D2 Structured | Moderate impact, several dependencies, project/business decision | Research questions, source plan, comparison, evidence ledger, risk review | Brief/decision record | Decision criteria and material claims adequately supported |
| D3 Deep | High impact, novel/coupled, significant cost, strategic or jurisdictional complexity | Multi-route research, primary sources, counter-evidence, modeling/trade-offs, validation plan | Deep research report, model, options analysis | Decision-sufficient coverage; key uncertainties resolved or test-gated |
| D4 Assurance | Safety/legal/medical/security/regulated/major financial/irreversible/formally audited | Authoritative sources, traceability, independent challenge, qualified review, formal validation | Assurance case, compliance matrix, risk file, approval record | All mandatory gates passed or decision explicitly blocked/qualified |

## Assessment dimensions
Assess each as LOW / MEDIUM / HIGH with a short rationale:
1. consequence of error;
2. irreversibility / switching cost;
3. uncertainty and evidence weakness;
4. novelty and system coupling;
5. volatility / freshness sensitivity;
6. legal, safety, privacy, security, or regulatory exposure;
7. scale of affected people, capital, or operations.

Do not sum these into a universal numeric score. Use hard gates for mandatory obligations. A single high-severity dimension can justify escalation. For mixed projects, set separate depth per workstream.

## Escalation examples
- A small personal note: D0.
- Choosing a common software library for a reversible prototype: D1–D2.
- Selecting architecture for a production data platform: D2–D3.
- Launching a regulated financial product across countries: D4 for legal/compliance and risk; D3 for market and architecture.
- A skincare product: D4 for safety/regulatory claims and product testing; D2–D3 for brand/market strategy depending on scale.

## Important interpretation
Depth is not the same as report length or number of citations. A concise answer can be D4 if the decision is carefully gated; a long report can still be weak if its evidence is poor.
