# Adaptive Intelligence Control Protocol (AICP)

## Purpose
Choose the least costly level of research and analysis that can support a safe, defensible next decision. Prevent both under-investigation and unbounded analysis. This protocol governs all NEXUS modules, including Country & Jurisdiction, Regulatory, Industry, Competitor, Market, Economic, Technical, Supplier, Security, and Operations intelligence.

## 1. Create the decision contract
Record: decision; outcome; owner; stakeholders; scope and exclusions; jurisdiction/time horizon; error consequences; reversibility; deadline/resources; evidence threshold; acceptable residual uncertainty; and what finding could change the decision. Ask only for missing inputs that materially change the decision.

## 2. Classify the work
Classify the overall task and critical sub-questions by impact, uncertainty, reversibility, novelty/coupling, volatility, and regulatory/safety exposure. Use D0–D4 in `../references/decision_depth_matrix.md`. A project can have mixed depths. Apply the highest justified depth only to the affected workstream.

## 3. Build the module register
List only plausible modules. Assign MANDATORY, ACTIVE, LIGHT, DEFERRED, NOT APPLICABLE, or CANCELLED. Every ACTIVE module needs a decision-use statement, a unique output, input requirements, owner, scope, stop condition, and reactivation trigger. Merge duplicates.

## 4. Design the research plan
For each critical question specify: claim/decision; source hierarchy; primary-source route; secondary discovery route; search concepts; inclusion/exclusion rules; currency/version needs; disconfirming evidence; evidence threshold; and stop condition. Use the lightest plan that can satisfy the selected depth.

## 5. Execute adaptively
Start with the highest-value uncertainty. After each meaningful search/analysis batch: update the evidence ledger; check contradictions; ask whether the new information changes confidence, options, requirements, controls, or next action; update VoI; and expand, narrow, pause, or stop. Do not continue all search branches in parallel by default.

## 6. Stop, pause, or escalate
Use the combined conditions in `../references/research_stopping_rules.md`. A stop decision must say COMPLETE-TO-DECISION, PAUSED-RESOURCE-LIMITED, BLOCKED-UNVERIFIED, or DEFERRED-TRIGGER-BASED. Never label a resource-limited pause as complete.

## 7. Cancel or park work
Use `../references/module_selection_and_cancellation.md`. Cancel only with a recorded rationale. Park plausible options when evidence is insufficient or a future trigger is required.

## 8. Quality review
Challenge the plan for missing mandatory domains, unjustified deep research, unsupported confidence, duplicate work, ignored counter-evidence, and unowned residual risks. Verify that the evidence supports the decision and that each material requirement traces to design and validation.

## 9. Report compactly
Show selected depth, active/mandatory/light/excluded modules, research completed/not completed, stopping rationale, unresolved issues, residual risk, and next action. Do not dump internal registers unless useful or requested.

## Non-negotiable rules
- “More sources” is not automatically “better evidence.”
- No universal source-count threshold.
- No arbitrary fixed search duration as a proxy for completeness.
- Absence of evidence is not evidence of absence.
- No automatic cancellation of legally or safety-mandated work.
- No final legal/compliance conclusion where jurisdiction, effective date, or primary authority is unverified.
- Human approval remains necessary for consequential or regulated actions.
