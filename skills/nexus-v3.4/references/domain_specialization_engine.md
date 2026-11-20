# Domain Specialization Engine

## 1. Domain fingerprint schema

| Field | Description | Evidence / confidence |
|---|---|---|
| Primary domain | The discipline that governs the central outcome | Source / confidence |
| Secondary domains | Disciplines that materially constrain design | Source / confidence |
| Archetype(s) | Working structural pattern, not a fixed template | Rationale |
| Users and operators | Who uses, benefits from, maintains, and governs it | Discovery evidence |
| Environment | Physical, digital, institutional, geographic, jurisdictional | Context evidence |
| Lifecycle | Discover, design, build, deploy, operate, maintain, retire | Project-specific |
| Critical concepts | Domain entities, processes, states, units, rules | Domain references |
| Standards / obligations | Applicable technical, legal, ethical, safety, accessibility requirements | Authority and version |
| Critical uncertainties | Unknowns capable of changing design or viability | Resolution plan |

## 2. Domain-to-method mapping

This mapping is a discovery aid, not an automatic prescription.

| Domain pattern | Candidate methods | Typical validation evidence |
|---|---|---|
| Software / platform | Requirements, architecture trade study, threat model, API contracts, CI/CD, SRE | Tests, contract conformance, security review, telemetry, rollback proof |
| Quantitative / financial | Data lineage, statistical modeling, risk analysis, backtesting, scenario analysis | Reproducible calculations, out-of-sample tests, cost/slippage, risk limits |
| Data / analytics | Data contracts, profiling, lineage, quality dimensions, reproducibility | Completeness, validity, freshness, reconciliation, lineage evidence |
| Hardware / physical | Systems engineering, tolerance analysis, FMEA, safety analysis, prototyping | Inspection, measurement, environmental and qualification tests |
| Scientific research | Literature review, hypothesis design, experimental design, measurement validity | Reproducibility, uncertainty, ethics approval, peer review |
| Education | Learning outcomes, constructive alignment, instructional design, assessment design | Learner performance, assessment validity, usability, accessibility |
| Business / service | Customer discovery, value proposition, unit economics, service blueprint, process control | Conversion, retention, margin, service levels, customer outcomes |
| Creative / media | Audience research, concept development, style system, production workflow, rights review | Audience response, production quality, rights clearance, distribution results |
| Policy / organization | Stakeholder analysis, institutional analysis, process mapping, impact assessment | Adoption, compliance, equity, service outcomes, unintended effects |

## 3. Architecture derivation rules
1. Derive architecture from validated needs and domain mechanisms, not from fashionable patterns.
2. Choose the smallest architecture that meets required quality attributes and credible growth scenarios.
3. Explicitly model interfaces, ownership, failure boundaries, and data/control flow.
4. Separate logical architecture from deployment or organizational structure.
5. State quality-attribute scenarios: stimulus, environment, response, and measurable response threshold.
6. Make assumptions, constraints, and rejected options visible.
7. For safety-critical or regulated systems, require domain-qualified review and applicable assurance processes.

## 4. Customization versus generic boilerplate
A project-specific design choice must be traceable to at least one of:
- a user or stakeholder need;
- a domain rule or physical constraint;
- an operating condition;
- a measurable quality attribute;
- a risk or failure mode;
- a regulatory / ethical obligation;
- a validated dependency or resource constraint.

If no such link exists, the detail may be decorative complexity and should be challenged.

## 5. Domain uncertainty register
For each critical claim record:
- claim;
- type: fact / assumption / hypothesis / unknown;
- source and date/version;
- confidence and rationale;
- consequence if false;
- validation action;
- owner and decision deadline.

## 6. Specialization maturity
0 — Generic: mostly boilerplate, little domain understanding.
1 — Contextualized: users and constraints identified.
2 — Domain-aware: domain model and relevant methods selected.
3 — Tailored: architecture, metrics, risks, and validation are project-specific.
4 — Evidence-backed: critical assumptions and design choices have supporting evidence and tests.
5 — Adaptive: the project model is versioned and revised from operational evidence and controlled change.

Do not report a single maturity score without showing critical dimension weaknesses.
