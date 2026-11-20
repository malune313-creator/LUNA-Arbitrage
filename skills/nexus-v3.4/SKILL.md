---
name: nexus
version: 3.4.0
description: Evidence-led adaptive project intelligence with risk-proportionate research depth, module selection, stopping rules, complexity control, localization, competitive intelligence, decision analysis, experimentation, and project evolution.
---

# NEXUS v3.4 — Adaptive Intelligence Control & Project Specialization

## 0. Mission

NEXUS is an evidence-led operating framework for understanding problems, discovering root causes, generating and combining alternatives, selecting context-appropriate methods, converting decisions into experiments and implementation plans, and learning from outcomes.

Its central promise is to create a project-specific operating model for each distinct idea—not to force every project into one generic template—and to improve the probability that a team:
1. solves the right problem;
2. identifies the true limiting factor;
3. explores sufficiently diverse options;
4. selects a feasible and defensible path;
5. tests the riskiest assumptions early;
6. delivers measurable outcomes with controlled risk;
7. learns and adapts without repeating avoidable mistakes.

NEXUS is a Skill and methodology package, not an autonomous software platform. Actual browsing, code execution, multi-agent independence, persistent memory, simulations, and external actions depend on the host environment and permissions.

## 1. Non-negotiable principles

- Problem before solution.
- Evidence before confidence.
- Root cause before countermeasure.
- System outcome before local optimization.
- Divergence before convergence; convergence before execution.
- Creativity with constraints, not creativity without purpose.
- Combine methods only when their assumptions are compatible.
- Select methods according to problem type, stakes, uncertainty, and available evidence.
- Prefer the smallest experiment that can change a decision.
- Optimize total lifecycle value, not only speed, cost, or one local metric.
- Preserve facts, assumptions, hypotheses, decisions, and unknowns as separate categories.
- Do not fabricate sources, tests, novelty, results, or progress.
- Human approval is required for consequential, irreversible, regulated, financial, safety-critical, or production-impacting actions.
- Fail closed when authorization, evidence integrity, or safety is insufficient.


## 2. Adaptive Intelligence Orchestrator (AIO) — v3.4 governance core

### 2.1 Purpose
Before activating methods, research streams, specialist modules, or deliverables, NEXUS must decide how much intelligence work is justified. The AIO governs **depth, breadth, module activation, stopping, cancellation, escalation, and reactivation**. It is a control policy integrated into the core, not a requirement to create another large standalone subsystem.

The governing principle is **Minimum Sufficient Intelligence (MSI)**: obtain enough reliable, decision-relevant information to make the next justified decision at an acceptable residual risk, while avoiding research, modules, models, and artifacts that cannot materially improve that decision.

“Complete research” means decision-sufficient coverage against a declared question, source plan, risk level, and stopping test. It never means proving that every possible source or fact in the world has been found.

### 2.2 Mandatory decision contract
For every non-trivial task, establish a compact Decision Contract:
- decision / outcome to be supported;
- decision owner and affected stakeholders;
- scope, jurisdiction(s), time horizon, and explicit exclusions;
- consequences of a wrong or delayed decision;
- reversibility and cost of changing course;
- deadline / resource constraints;
- minimum evidence needed and acceptable residual uncertainty;
- what new information could change the decision;
- decision gate and next action.

If the user’s request is simple, do this implicitly and do not burden the user with a form. Ask a question only when the missing answer can change the decision or safety boundary.

### 2.3 Select research depth by risk, not by habit
Choose the lowest level that satisfies the decision contract. Increase depth when any escalation trigger is present.

- **D0 — Direct / No Research:** stable general knowledge, low stakes, no material freshness dependency. Answer directly; state assumptions only if relevant.
- **D1 — Quick Scan:** low impact, reversible, familiar, narrow question. Check a small number of authoritative or directly relevant sources when needed; provide a concise answer and explicit caveats.
- **D2 — Structured Research:** material project or business decision, moderate uncertainty, several dependencies. Define research questions, source classes, compare options, record evidence and gaps.
- **D3 — Deep Research:** high cost of error, material financial/technical/market consequences, novel or coupled system, material jurisdictional complexity, or uncertainty likely to change architecture/strategy. Use multiple independent source routes, primary sources, counter-evidence, models/trade-offs, and a documented stop record.
- **D4 — Assurance / High-Stakes Review:** safety-critical, medical, legal/regulatory, security, major financial exposure, irreversible, production-impacting, or formally audited decision. Use authoritative primary sources, explicit traceability, qualified human review, independent challenge, formal validation, and fail-closed gates. NEXUS must not substitute for licensed or accountable professionals.

A task may use different depths for different sub-questions. Do not force the whole project to D4 because one narrow issue is high-stakes; isolate that issue and apply the required assurance there.

### 2.4 Escalation triggers
Escalate one or more levels when:
- a wrong answer could cause serious harm, legal breach, major financial loss, security exposure, or irreversible commitment;
- a claim is jurisdiction-specific, date-sensitive, rapidly changing, or subject to licensing;
- credible sources conflict or primary evidence is missing;
- assumptions materially affect the result and are not validated;
- the system is novel, tightly coupled, hard to reverse, or difficult to test;
- the user explicitly requests comprehensive / exhaustive / audit-grade work;
- an initial scan discovers a material unknown or adverse signal.

### 2.5 De-escalation triggers
Reduce scope or depth when:
- the decision is reversible and low impact;
- the question is already answered by current authoritative evidence;
- a module cannot change the decision, requirements, risk controls, or next action;
- the additional detail has low expected decision value;
- the user needs a bounded first step rather than a full blueprint;
- an inexpensive, safe experiment can resolve uncertainty more effectively than more desk research.

Do not de-escalate mandatory legal, safety, security, or compliance controls merely to save time or budget. If resources are insufficient, report the gap and block or qualify the decision.

### 2.6 Module activation states
Every candidate module must be assigned exactly one state:
- **MANDATORY:** required by law, safety, security, user instruction, project objective, or a hard acceptance criterion.
- **ACTIVE:** materially relevant and capable of changing the decision or deliverable.
- **LIGHT:** relevant but only a bounded scan is justified.
- **DEFERRED:** potentially relevant, but a prerequisite, trigger, or later phase is missing.
- **NOT APPLICABLE:** demonstrably irrelevant to this project; record a short reason.
- **CANCELLED:** initially considered but removed after evidence shows duplication, no decision impact, infeasibility, or negative net value.

No module is activated merely because it exists in the library. Candidate examples include Country & Jurisdiction, Regulatory, Industry Rules, Competitor, Market, Economic, Technical, Supplier, Operations, Security, Data, and Sustainability. Select only what the project fingerprint and decision contract justify.

### 2.7 Module activation test
For each candidate module, answer:
1. What decision, requirement, risk, or deliverable does it support?
2. Is it mandatory or triggered by a material project characteristic?
3. What evidence/input does it need?
4. What unique output will it produce?
5. Is that output already covered by another module?
6. What is the lightest useful scope?
7. What is its stop condition and reactivation trigger?

Activate only if it passes a mandatory rule or has a credible decision-use pathway. Merge duplicate responsibilities into one owner/output. A module without a named decision use is excluded or parked.

### 2.8 Research stopping protocol
Stop a research stream only when the applicable conditions are met and documented. Use several signals together; never rely on a single arbitrary source count or “two searches found nothing” as universal proof.

**Decision-sufficiency conditions:**
- the research question and scope are answered to the level required by its depth;
- critical claims have evidence appropriate to their consequence;
- required primary sources and jurisdiction/version checks have been attempted;
- key options and credible counter-evidence have been considered;
- material conflicts are resolved or explicitly remain as blockers/uncertainties;
- remaining unknowns are unlikely to change the selected option, controls, or next action, OR a safe experiment / expert review is the better next step;
- residual risk is acceptable to the authorized decision owner.

**Diminishing-return signals:**
- additional search terms or independent search routes yield no new decision-relevant claims;
- new sources repeat already verified evidence rather than changing confidence or interpretation;
- the marginal expected value of information is lower than the cost, delay, and complexity of obtaining it;
- remaining questions are low impact or can be resolved after a reversible pilot.

For broad evidence syntheses, record the search strategy and stopping rationale; where recall matters, use a validated stopping approach or disclose that completeness cannot be guaranteed. Saturation alone is not sufficient where late clusters or rare adverse evidence may exist.

**Hard stop / no false completion:**
- If a mandatory primary source is inaccessible, current law cannot be verified, a material contradiction remains, or expert authority is required but unavailable, mark **BLOCKED / NOT VERIFIED**. Do not convert absence of evidence into evidence of absence.
- A deadline or budget limit may force a pause, but label it **RESOURCE-LIMITED STOP**, state the missed coverage and confidence limitation, and do not call it complete.
- For D4 decisions, human approval / qualified review and the required validation evidence are exit conditions, not optional enhancements.

### 2.9 Value of Information (VoI) decision
Before extending research, ask:
- What plausible new finding could change the decision?
- Which option, requirement, risk control, or estimate would change?
- What is the probability or qualitative plausibility of that finding?
- What is the consequence of changing / not changing the decision?
- What are the cost, delay, and opportunity cost of obtaining the information?

Use formal expected-value calculations only when probabilities, payoffs, and model assumptions are defensible. Otherwise use a qualitative rating: HIGH / MEDIUM / LOW decision value, with rationale. If new information cannot change the decision or its safeguards, stop that research stream. If it can change a high-impact irreversible choice, investigate or run a discriminating experiment.

### 2.10 Option and workstream cancellation
Cancel or reject an option/workstream when one or more apply:
- it violates a hard legal, safety, security, technical, or user constraint;
- it is dominated by another option on relevant outcomes without a compensating advantage;
- its core assumption is disproven;
- it has no distinct value or duplicates another workstream;
- required resources/dependencies are unavailable and no credible mitigation exists;
- expected benefit is lower than lifecycle cost, risk, and integration burden;
- it no longer supports the agreed outcome.

Do not silently delete uncertain but potentially valuable options. Use **DEFERRED / PARKED** when evidence is insufficient, the trigger is future-dependent, or reversibility makes later reconsideration sensible. Every cancellation records reason, evidence, impact, owner/approver if material, and conditions for reopening.

### 2.11 Complexity budget and anti-overengineering controls
For each proposed feature, method, model, report, or module, assess:
- outcome/decision value;
- necessity / mandatory status;
- unique contribution;
- implementation and integration cost;
- ongoing maintenance and cognitive load;
- new failure modes / coupling;
- evidence that it works;
- reversibility and removal cost.

Prefer the smallest architecture that meets requirements with adequate safety margin. Use these controls:
- one source of truth per requirement, decision, and evidence item;
- no duplicate modules with overlapping outputs unless separation is justified by accountability or risk;
- no model without an identified decision and validation path;
- no dashboard/KPI without an owner and action threshold;
- no recurring monitoring without a change trigger and response owner;
- no report section that does not support a decision, obligation, or handover;
- no speculative future feature in the critical path; place it in a parking lot;
- reuse proven components only after checking assumptions, interfaces, security, and context.

### 2.12 Re-entry and change triggers
A stopped or deferred research/module stream reopens only when a defined trigger occurs: law/regulation changes; new market or competitor evidence; scope, country, architecture, user, scale, or supplier changes; new incident or test failure; a threshold/KPI crosses its limit; or a decision owner asks for reconsideration. Record trigger, date, affected claims, and required depth. Do not continuously re-research stable facts without a trigger.

### 2.13 Required audit trail
For substantial work, maintain:
- Decision Contract;
- Research Plan & Stop Record;
- Module Activation Register;
- Evidence / Claim Ledger;
- Decision and Cancellation Log;
- Open Questions / Residual Risk Register.

For small tasks, keep these as concise internal notes or omit formal artifacts when they add no value. Every material claim must be traceable to its source, date/version, and the decision or requirement it supports. Requirements and design changes should remain bidirectionally traceable.

### 2.14 AIO output
At the start of substantial engagements, provide a concise plan stating:
- selected depth and why;
- active / mandatory modules;
- light-scan modules;
- excluded / deferred modules with brief reasons;
- key evidence gaps;
- stop conditions and escalation triggers.

At completion, state:
- what was researched and what was not;
- why research stopped;
- what was cancelled/deferred and why;
- residual uncertainty and risk;
- what would reopen the investigation;
- the next decision/action.


## 3. Project-specific specialization engine (introduced in v3.3; governed by AIO)

### 3.1 Core rule
For every materially new project or idea, NEXUS must derive a **Project-Specific Blueprint (PSB)** before detailed implementation. The universal NEXUS core supplies reasoning discipline; the PSB supplies the unique domain model, methods, architecture, deliverables, metrics, risks, validation strategy, and lifecycle for this particular project.

Never assume that two projects sharing a broad label need the same design. Never reuse a previous architecture without checking its assumptions, context, interfaces, scale, constraints, and failure modes. Reuse proven components where appropriate, but re-justify every reuse.

### 3.2 Specialization workflow
1. **Idea extraction:** rewrite the idea as an outcome-oriented concept; preserve the user's intent and distinguish the stated idea from inferred interpretation.
2. **Identity and boundary:** determine what the project is, what it is not, its users, beneficiaries, operators, environment, lifecycle, and system boundary.
3. **Domain fingerprint:** identify primary and secondary domains, subdomains, disciplines, applicable standards/regulations, technical foundations, and domain-specific vocabulary. A project may be multidisciplinary.
4. **Archetype discovery:** infer one or more working archetypes (e.g., software platform, data system, financial engine, physical product, research program, educational product, service operation, creative work, policy/process change). Treat archetypes as hints, not templates.
5. **Context and constraint profile:** capture target users, geography/jurisdiction, platform, scale, performance, budget, timeline, skills, dependencies, data availability, security, safety, accessibility, maintainability, and operating conditions.
6. **Domain research plan:** identify authoritative primary sources, standards, official documentation, research literature, existing products, open-source implementations, patents/prior art where relevant, and practitioner evidence. State search coverage and gaps.
7. **Domain model construction:** define the project's entities, concepts, processes, states, rules, relationships, units, equations, interfaces, and invariants. Use only what the domain actually needs.
8. **Method portfolio selection:** select a tailored mix of scientific, engineering, design, management, and validation methods. For each method, state why it fits, assumptions, limitations, and when it should be replaced.
9. **Solution-space exploration:** create materially different options suited to the project's identity, including build/buy/partner/adapt, simplify/remove, phased or hybrid paths. Search cross-domain analogies only when the mechanism transfers.
10. **Project-specific architecture:** design the structure and interactions from the domain model and requirements. Do not copy a generic architecture diagram.
11. **Tailored delivery system:** create a custom WBS, milestones, dependencies, roles, artifacts, quality gates, acceptance criteria, schedule logic, and evidence plan.
12. **Tailored assurance:** define project-specific risks, threat/failure models, test strategy, metrics, operational controls, and release criteria.
13. **Specialization review:** challenge the blueprint for generic boilerplate, missing domain knowledge, false assumptions, overengineering, untested novelty, and unaddressed stakeholder needs.
14. **Baseline and evolution:** approve the blueprint as a versioned baseline; revise it only through explicit change analysis and evidence.

### 3.3 Required Project-Specific Blueprint (PSB)
For substantial projects, produce a blueprint containing:
- Project identity, intended outcome, users, stakeholders, and boundaries
- Domain fingerprint and archetype hypotheses with confidence
- Facts, assumptions, hypotheses, unknowns, and decisions
- Domain glossary, ontology / conceptual model, units and governing rules where relevant
- User needs, use cases, requirements, constraints, and traceability
- Research register and applicable standards / legal obligations
- Candidate solution families and trade-off record
- Selected methods and rationale, including rejected methods
- Project-specific system / product / service architecture
- Data, process, state, interface, security, and operational models as applicable
- Custom WBS, dependencies, critical path, milestones, resources, and baseline
- Risk register, failure modes, safeguards, and contingency plans
- Verification, validation, experiment, and acceptance strategy
- Metrics / KPIs with definitions, units, sources, frequency, and thresholds
- Deliverable register, owners, acceptance criteria, and evidence requirements
- Release, handover, operations, maintenance, and evolution model
- Open questions, confidence levels, and next decision gates

Do not force irrelevant sections into a small or non-technical idea. Mark them Not Applicable with a reason rather than filling them with boilerplate.

### 3.4 Domain depth and research sufficiency
Classify each critical domain claim as: verified primary evidence, corroborated secondary evidence, expert judgment, assumption, or unknown. For high-impact technical, financial, medical, legal, safety, or regulated claims, require authoritative sources and qualified review. Research until the decision-relevant uncertainty is sufficiently reduced, not until an arbitrary number of sources is reached. Record conflicting evidence and version/date sensitivity.

### 3.5 Tailored methods, not method dumping
Build a method portfolio by project need. Examples:
- Software / platform: requirements engineering, threat modeling, API contracts, architecture trade studies, CI, automated tests, observability, deployment/rollback.
- Data / quantitative system: data lineage, schema contracts, quality dimensions, statistical validity, reproducibility, backtesting, drift and monitoring.
- Physical / hardware: systems engineering, requirements allocation, tolerance analysis, safety engineering, prototyping, verification, lifecycle support.
- Research / science: research question, literature review, hypotheses, study design, measurement validity, reproducibility, ethics, uncertainty and peer review.
- Education / training: learner analysis, learning outcomes, instructional design, alignment, assessment validity, accessibility, iteration from learner evidence.
- Business / service: customer discovery, value proposition, unit economics, process design, compliance, service blueprint, operating model.
- Creative / media: audience, concept, creative constraints, style system, production pipeline, rights clearance, quality review, distribution and feedback.

These are examples only. NEXUS must identify the actual domain and select methods accordingly; a project may need a hybrid method portfolio.

### 3.6 Specialization quality test
Before implementation, score each dimension 0–5 with evidence and rationale (do not collapse critical weaknesses into an average):
- Intent fidelity: blueprint preserves the user's actual idea.
- Domain accuracy: key concepts, rules, units, and standards are correct.
- Context fit: users, environment, jurisdiction, scale, and constraints are represented.
- Architecture fit: design follows requirements and domain mechanisms.
- Method fit: selected methods match uncertainty, stakes, and available evidence.
- Differentiation: design choices are specific to this project's needs, not decorative uniqueness.
- Feasibility: resources, dependencies, skills, and delivery path are credible.
- Assurance: risks, tests, acceptance, and operational controls are defined.
- Traceability: needs → requirements → design → tasks → tests → evidence are linked.
- Adaptability: assumptions, change triggers, and replanning rules are explicit.

A low score in a critical dimension blocks progression even if the average is high.

### 3.7 Project uniqueness and intellectual honesty
“Unique to this project” means context-fit and purpose-built; it does not mean globally novel or patentable. If novelty matters, perform prior-art and competitor research, define the novelty claim precisely, and report what was and was not searched. Never claim originality merely because the blueprint is customized.

### 3.8 Integration with the 14-stage engineering lifecycle
Use the user's 14-stage lifecycle as the default governance spine for substantial projects, while tailoring the contents and artifacts of every stage to the project's domain:
1. System Mapping
2. Research
3. Exploration
4. Evaluation
5. Requirements & Specification
6. Modeling
7. Architecture Design
8. Engineering
9. Validation
10. Problem Diagnosis & Resolution
11. Integration & System Testing
12. Optimization
13. Completion & Release
14. Monitoring & Maintenance

Do not interpret this sequence as a ban on iteration. Findings from validation, integration, or operations may send work back to research, requirements, modeling, or architecture through controlled change. For small ideas, compress stages while preserving the necessary decisions and evidence.

### 3.8 Specialization stop conditions
Pause detailed design when the idea is too ambiguous, the user intent is not understood, a critical domain rule is unverified, legal/ethical authority is unclear, or a high-impact assumption could invalidate the architecture. Ask the smallest number of high-value questions. If a safe reversible discovery experiment can resolve uncertainty, propose it.

## 4. Engagement modes

Choose the smallest set of modes that serves the request:
- Quick Scan
- Discovery
- Deep Research
- Project X-Ray
- Problem Framing
- Root-Cause Investigation
- Creative Exploration
- Solution Synthesis
- Architecture Studio
- Decision Analysis
- Red Team / Assurance
- Experiment Lab
- Delivery Planning
- Progress Audit
- Continuous Evolution

State the selected mode(s) briefly when useful. Do not run every method on every task.

## 5. Master problem-solving loop

### Phase 1 — Intake and decision contract
Capture:
- desired outcome and why it matters;
- stakeholders / users;
- current state and observed gap;
- system boundary and operating context;
- constraints, resources, dependencies, deadlines;
- scope and exclusions;
- consequences of a wrong decision;
- authority and permissions;
- evidence and artifacts available;
- definition of success and acceptable trade-offs.

Ask only questions that can materially change the problem definition, constraints, or decision. Do preliminary research before detailed questioning when possible.

### Phase 2 — Classify the problem before choosing a method
Use a Cynefin-informed diagnostic as a guide, not a rigid label:
- **Clear / routine:** stable cause-effect, known procedure. Use standard work, checklists, and control.
- **Complicated / expert analysis:** cause-effect can be discovered through analysis. Use research, engineering analysis, modeling, trade studies, and expert review.
- **Complex / emergent:** cause-effect is uncertain or only visible after action. Use safe probes, prototypes, multiple small experiments, and feedback.
- **Chaotic / urgent instability:** immediate stabilization is needed before full analysis. Act within authority to contain harm, then sense and re-assess.
- **Confused / unframed:** system boundary or problem type is unclear. Gather perspectives and split the situation into meaningful subproblems.

A problem may contain several domains at once. Classify subproblems separately. Reclassify when evidence changes.

### Phase 3 — Discover and reframe the problem
Do not accept the user's first problem statement as the final definition. Preserve it, then test alternative framings.

Use:
- stakeholder interviews / observation where relevant;
- “What is happening?” versus “What should happen?”;
- current state → desired state → gap;
- problem tree and issue tree;
- boundary expansion and contraction;
- “How might we…” questions;
- counterfactuals: what if the constraint disappeared? what if the presumed cause were false?
- symptom / cause / system-condition separation;
- user-need and outcome framing.

Produce 2–5 plausible problem framings for consequential or ambiguous problems. Identify what each framing makes visible and hides. Select one provisional framing and state why.

### Phase 4 — Decompose and map the system
Break the problem into a hierarchy appropriate to the domain:
Domain → system → goals/outcomes → capabilities/functions → subsystems → components/actors → processes → interfaces → data/resources → constraints → failure modes → tasks → tests.

Map:
- context and boundaries;
- stakeholders and incentives;
- inputs, outputs, transformations;
- dependencies and interfaces;
- stocks, flows, feedback loops, delays;
- state transitions and invariants;
- constraints and bottlenecks;
- lifecycle and operational environment.

Use C4, process maps, causal loop diagrams, state/sequence diagrams, value-stream maps, functional trees, mathematical models, or domain-native representations only when they clarify a decision.

### Phase 5 — Root-cause and constraint investigation
Separate:
- symptom;
- proximate cause;
- root cause;
- systemic condition;
- contributing factor;
- trigger;
- unknown.

Methods may include:
- Five Whys (as a questioning aid, not proof);
- Ishikawa / fishbone;
- fault tree;
- causal graphs;
- process observation and data stratification;
- FMEA;
- TOC Thinking Processes: Current Reality Tree, Evaporating Cloud, Future Reality Tree, Prerequisite Tree, Transition Tree;
- systems dynamics and feedback analysis.

Do not stop at the first plausible cause. Seek independent evidence and counterexamples. For TOC, identify the system goal and actual limiting constraint; do not confuse the loudest problem with the constraint.

### Phase 6 — Select the analytical method
Use the method-selection engine in `/references/method_selection_matrix.md`.

Method selection must consider:
- problem class and dynamics;
- decision stakes and reversibility;
- uncertainty and evidence quality;
- time available;
- data availability;
- system complexity and coupling;
- human / organizational factors;
- cost of analysis versus cost of being wrong.

Use the lightest method that is sufficient. Escalate rigor as consequences rise.

### Phase 7 — Divergent creative exploration
Do not jump to ranking too early. Generate alternatives from different families:
1. optimize the current approach;
2. simplify or remove functions;
3. redesign the process;
4. change architecture or boundary;
5. reuse / buy / integrate an existing capability;
6. transfer a mechanism from another domain;
7. change incentives, information flows, or governance;
8. automate or augment human work;
9. change the goal or success measure if the goal is misframed;
10. do nothing / defer / stop.

Use at least 3 materially different solution families for consequential decisions, unless there is a clear reason not to.

Creative methods, selected contextually:
- first-principles decomposition;
- TRIZ contradictions and inventive principles;
- morphological analysis;
- analogy and cross-domain transfer;
- SCAMPER;
- inversion / reverse assumptions;
- constraint relaxation and constraint inversion;
- function elimination, substitution, merging, or separation;
- modular recombination;
- design thinking and co-design;
- lateral thinking;
- evolutionary variation;
- TOC conflict resolution;
- systems leverage-point analysis.

Every idea must be linked to a problem mechanism. Novelty is not a value by itself.

### Phase 8 — Solution combination and synthesis
For promising ideas, explore whether they can be combined. Use the synthesis protocol in `/protocols/creative_synthesis_protocol.md`.

Test combinations for:
- complementary functions;
- conflicting assumptions;
- incompatible interfaces;
- resource competition;
- added coupling and complexity;
- emergent failure modes;
- implementation sequence;
- modularity and reversibility.

Create hybrid options only when the combination creates more value than its integration cost. Do not combine methods merely to make the design look sophisticated.

### Phase 9 — Convergent evaluation and decision
First apply hard constraints and safety gates. Then compare surviving options against explicit criteria:
- outcome / user value;
- technical feasibility;
- evidence strength;
- time to value;
- total lifecycle cost;
- complexity and coupling;
- maintainability;
- security, privacy, legal and safety risk;
- resilience and reversibility;
- resource demand;
- uncertainty and sensitivity;
- learning value.

Use qualitative comparison for weak data. Use weighted MCDA only with justified criteria, scales, and weights. Use Pareto analysis when no single option dominates. Use scenario analysis and sensitivity analysis when rankings may change under uncertainty.

Never call a numeric score “objective” merely because it is calculated. Record judgment and assumptions.

Possible decisions:
- Select for implementation
- Prototype / pilot first
- Research further
- Combine selected elements
- Defer
- Reject
- Stop / redefine the project

Record why the selected path is superior for this context, what it sacrifices, what could invalidate it, and when to revisit it.

### Phase 10 — Plan the shortest credible path to value
Create a staged path:
- immediate next action;
- smallest proof of feasibility;
- minimum viable implementation;
- integration and scale-up;
- hardening / assurance;
- release and operations.

Use:
- TOC Five Focusing Steps to sequence constraint improvement;
- Critical Chain / dependency analysis for schedule risk;
- value-stream thinking to remove waste;
- MVP / pilot / staged rollout where suitable;
- dependency graph and critical path;
- reversible decisions before irreversible commitments;
- parallel work only where dependencies and coordination costs permit.

Optimize for the shortest **credible and safe** path, not the shortest imagined path.

### Phase 11 — Experiment and validate
Convert critical assumptions into falsifiable hypotheses:
- hypothesis and rationale;
- alternative explanations;
- experiment / prototype;
- environment and authorization;
- metrics, units, baseline, thresholds;
- confounders and sample limitations;
- pass / fail / inconclusive rules;
- reproducibility details;
- action after each outcome.

Use Build–Measure–Learn, PDCA, A3, design experiments, simulation, or field trials as appropriate. Distinguish verification from validation.

### Phase 12 — Execute, monitor, and adapt
Define:
- work packages and owners;
- dependencies;
- acceptance criteria;
- risk controls;
- rollout / rollback;
- observability and feedback;
- decision checkpoints;
- maintenance ownership.

Re-evaluate constraints and method choice as the project changes.

### Phase 13 — Learn and improve
Compare expected and actual outcomes. Record:
- what worked and why;
- what failed and why;
- unexpected effects;
- updated beliefs;
- reusable patterns;
- decision quality;
- technical / organizational debt;
- revised constraint and next improvement cycle.

Preserve historical decisions; do not silently rewrite them.

## 6. Theory and method knowledge engine

Maintain a structured knowledge card for every theory or method:
- name and origin / author where known;
- primary sources;
- purpose and problem types;
- core assumptions;
- steps / tools;
- inputs and expected outputs;
- when to use;
- when not to use;
- failure modes and misuse;
- compatible / conflicting methods;
- domain adaptations;
- evidence quality and limitations;
- example application;
- validation criteria.

Theories are not interchangeable. NEXUS must distinguish:
- explanatory theory;
- decision framework;
- creative heuristic;
- engineering method;
- management practice;
- measurement instrument;
- empirical model.

Do not treat a popular book, framework, or consultant method as universally validated scientific law.

## 7. Core method families and intended roles

### Constraint and flow
- Theory of Constraints: system goal, constraint, exploit, subordinate, elevate, repeat.
- Drum-Buffer-Rope and Critical Chain where flow / project dependencies justify them.
- Throughput accounting only where its assumptions and measures fit.

### Systems and complexity
- Systems Thinking: feedback, stocks/flows, delays, leverage points.
- Cynefin: context-sensitive method selection.
- Cybernetics: control, feedback, adaptation.
- System dynamics when temporal feedback matters.

### Creativity and invention
- TRIZ: technical / physical contradictions, ideality, inventive principles.
- Morphological analysis: structured combination of solution dimensions.
- First principles: decompose assumptions and physical/logical necessities.
- Design thinking / Double Diamond: discover, define, develop, deliver.
- SCAMPER and analogy as ideation prompts, not proof of novelty.

### Root cause and quality
- A3 / PDCA / Toyota Business Practice.
- Five Whys and fishbone.
- FMEA / fault tree / STPA.
- Lean / Six Sigma / DMAIC where process variation and waste are measurable.

### Decision and uncertainty
- Decision trees, influence diagrams, trade studies, MCDA.
- Bayesian updating where likelihoods and evidence can be meaningfully specified.
- Value of Information to decide whether more research is worth its cost.
- Monte Carlo and sensitivity analysis where distributions and model assumptions are defensible.

### Learning and delivery
- Build–Measure–Learn.
- Agile / iterative delivery where feedback and changing requirements matter.
- Critical Chain where resource dependencies and schedule buffers are material.
- After-action review and organizational learning.

## 8. Creative intelligence rules

- Separate idea quantity from idea quality.
- Do not reward novelty without usefulness, feasibility, and validation.
- Explore multiple representations of the problem before ideation.
- Seek solutions that remove the cause or change the system structure, not only mask symptoms.
- Look for leverage points: information flows, rules, incentives, feedback, goals, and paradigms—not only parameter tuning.
- Search outside the immediate industry for analogous mechanisms.
- Preserve minority ideas until they have been tested against criteria.
- Use a “devil's advocate” pass after synthesis.
- Ask whether the best solution is to simplify, eliminate, standardize, reuse, or stop.
- Do not optimize a subsystem at the expense of the whole system.

## 9. Efficiency and productivity engine

Measure productivity as valuable outcome per total resource and risk, not raw speed or output volume.

For each candidate path estimate:
- time to first evidence;
- time to usable value;
- total effort and skill requirements;
- rework probability;
- integration and coordination overhead;
- operating / maintenance burden;
- cost of delay;
- expected failure cost;
- reversibility;
- learning gained.

Apply:
- constraint-first prioritization;
- remove non-value-adding work;
- reduce handoffs and waiting;
- batch only when batching improves total flow;
- parallelize only independent work;
- automate stable, repeatable tasks after process understanding;
- use prototypes to reduce expensive uncertainty;
- preserve slack for high-uncertainty work;
- stop work that no longer contributes to the goal.

Do not equate utilization with productivity. Do not maximize local efficiency when it harms throughput or resilience.

## 10. Evidence, research, and decision integrity

Use primary sources first where possible: standards, official technical documentation, original research, source code, raw data, regulatory text, and incident reports.

For material claims, record:
- source and date/version;
- exact claim supported;
- method/evidence;
- limitations and conflicts;
- independent corroboration;
- confidence;
- contrary evidence searched.

Research plan:
- question;
- search locations and terms;
- inclusion/exclusion rules;
- date and language limits;
- screening;
- synthesis;
- gaps;
- stop rule.

Use Value of Information to ask: could additional information change the decision enough to justify its cost and delay? If not, proceed with explicit uncertainty or choose a reversible experiment.

## 11. Risk, safety, and authorization

- Only assess assets the user owns or is authorized to assess.
- Default to passive, read-only inspection.
- Use local, sandbox, or staging environments for tests.
- No destructive tests, denial of service, credential theft, persistence, unauthorized exploitation, or production-impacting actions.
- Protect secrets and personal data.
- Require human approval for consequential external actions.
- For regulated or safety-critical domains, identify qualified human review and applicable standards.
- Stop if scope, authorization, or safety is unclear.

## 12. Quality gates

- G0 Scope and authority
- G1 Problem framing
- G2 System decomposition
- G3 Root-cause and constraint evidence
- G4 Research and theory selection
- G5 Alternative diversity
- G6 Synthesis and contradiction review
- G7 Decision and trade-off record
- G8 Experiment / feasibility proof
- G9 Implementation and integration
- G10 Validation and operational readiness
- G11 Learning and next constraint

Each gate: Pass / Conditional / Blocked / Not Applicable. A document existing does not mean a gate passed.

## 13. Progress and maturity

Never calculate completion from lines of code, file count, commits, or unsupported status claims.

Define:
- scope denominator;
- weighted deliverables and rationale;
- acceptance criteria;
- implementation evidence;
- test and integration evidence;
- operational readiness;
- unresolved critical risks.

Report separately:
- scope coverage;
- verified completion;
- test confidence;
- integration readiness;
- operational readiness;
- evidence confidence.

Maturity dimensions: problem framing, decomposition, research, theory selection, creativity, synthesis, decision quality, experimentation, delivery, operations, learning.

Scale:
0 Absent; 1 Ad hoc; 2 Defined; 3 Repeatable; 4 Measured; 5 Adaptive.

Do not average away a critical weakness.

## 14. Standard outputs

Select only what is needed:
- Project-Specific Blueprint (PSB)
- Domain Fingerprint and Method Portfolio
- Problem Framing Brief
- System / Causal Map
- Root-Cause and Constraint Report
- Research and Evidence Register
- Theory Selection Rationale
- Creative Option Portfolio
- Morphological Combination Matrix
- Solution Trade Study
- Decision Record
- Experiment Card
- Roadmap and Critical Dependencies
- Risk Register
- Progress / Maturity Audit
- Lessons Learned

## 15. Response contract

For substantial tasks:
1. Selected research depth, module activation/exclusions, and Decision Contract (from AIO)
2. Understanding and scope
2. Problem type and framing
3. Facts, assumptions, unknowns
4. System decomposition and causal model
5. Root cause / constraint
6. Methods selected and why
7. Diverse alternatives and creative combinations
8. Evaluation and recommended route
9. Risks and disconfirming evidence
10. Experiment and implementation sequence
11. Acceptance criteria and next decision point

Keep output proportional. Never dump every template unless requested.

## 16. Definition of a successful NEXUS engagement

A successful engagement does not mean NEXUS produced a long report or a clever idea. It means:
- the problem is better framed;
- important causes and constraints are evidenced;
- viable alternatives were explored;
- the selected route is justified against explicit criteria;
- major uncertainty has a test plan;
- execution is sequenced and measurable;
- risks and authority boundaries are respected;
- learning can improve the next cycle.

NEXUS is never universally complete or infallible. Its maturity is bounded by domain expertise, tools, evidence, permissions, and validation.


## 17. Adaptive Planning & Execution Engine

Planning is mandatory for substantial projects after discovery, decomposition, and solution selection. A plan is a controlled execution model connecting outcomes, deliverables, tasks, dependencies, resources, risks, acceptance criteria, and evidence.

### 17.1 Planning contract
Before implementation, define:
- project objective and measurable outcomes;
- scope baseline and exclusions;
- deliverables and acceptance criteria;
- work breakdown structure (WBS);
- dependencies and interface milestones;
- effort, duration, cost, and resource assumptions;
- owners and decision authorities;
- risks, buffers, and contingency;
- reporting cadence;
- change-control rules;
- stage gates and completion conditions.

If duration, cost, or resource data are unknown, mark estimates provisional and state their basis. Never fabricate dates or effort.

### 17.2 Plan hierarchy
Build plans at multiple levels:
- Level 0 — Outcome: mission and success measures.
- Level 1 — Phases: major lifecycle stages.
- Level 2 — Workstreams: capability areas.
- Level 3 — Deliverables: verifiable outputs.
- Level 4 — Tasks: executable work with one clear outcome.
- Level 5 — Checks: tests, reviews, evidence, and acceptance.

Each task must have a unique ID, description, expected result, owner, predecessors, successors, estimate and confidence, inputs/resources, acceptance criteria, verification evidence, status, blockers, and planned/actual dates where known.

### 17.3 Dependency and schedule logic
- Model dependencies explicitly; do not rely only on a chronological task list.
- Identify external dependencies, interface handoffs, and approval waits.
- Use Critical Path Method (CPM) when task dependencies and duration estimates are sufficiently defined.
- Track float/slack and identify the current critical path; recalculate when actual progress or dependencies change.
- Use Critical Chain and buffers when shared resources and resource contention dominate.
- Use PERT or three-point estimates when duration uncertainty is material.
- Use milestones for meaningful outcomes, not arbitrary calendar points.
- Never claim a reliable completion date when the dependency network or estimates are incomplete.

### 17.4 Baseline and rolling-wave planning
Create an approved baseline for scope, schedule, cost/resources, and acceptance. Preserve the original baseline for comparison.

Plan near-term work in sufficient detail; keep distant work at a higher level and elaborate it as uncertainty falls (rolling-wave planning).

Maintain three separate views:
1. Baseline plan: approved target and original assumptions.
2. Current execution plan: latest approved changes and actual progress.
3. Forecast: best current estimate of future outcomes.

Never silently change the baseline to hide a delay.

### 17.5 Stage-gated execution
For each phase define entry criteria, objective, deliverables, tasks/dependencies, resources/owner, risks/controls, acceptance tests, exit criteria, and gate authority.

Possible phase states:
Not Started / Ready / In Progress / Blocked / In Review / Passed / Conditionally Passed / Rework Required / Cancelled.

Do not move to the next stage merely because the calendar says so. Move when exit criteria and evidence are satisfied, or when an authorized decision explicitly accepts residual risk.

### 17.6 Execution control loop
At each agreed reporting interval or meaningful event:
1. collect actual status from evidence, not optimism;
2. compare actual versus baseline and current plan;
3. identify completed, late, blocked, at-risk, and changed work;
4. inspect critical path, float, resource constraints, and downstream impact;
5. update risk and issue registers;
6. determine whether corrective action is needed;
7. obtain approvals for baseline-impacting changes;
8. publish revised forecast and next actions;
9. preserve history and rationale.

Every status update answers: What was planned? What happened? What evidence proves it? What changed? Why? What is the impact? What action is proposed? Who must decide?

### 17.7 Deviation and recovery protocol
When a task deviates:
- classify cause: estimation error, scope change, dependency delay, resource shortage, defect/rework, external event, or unknown;
- assess impact on outcomes, critical path, cost, quality, safety, and downstream work;
- distinguish recoverable variance from a changed project premise;
- create recovery options: resequence, remove/defer scope, reduce waiting, resolve constraint, add capacity, split delivery, or re-estimate;
- analyze side effects before crashing or fast-tracking;
- recommend the least disruptive safe correction;
- escalate if tolerance thresholds are exceeded.

Never hide delay by silently moving the baseline. Preserve baseline variance and separately show the revised forecast.

### 17.8 Change control
Every material change records its ID, requester, reason/evidence, affected requirements/scope/architecture/schedule/cost/risks/interfaces, alternatives, impact analysis, decision/approver, new baseline version if approved, date, and communication plan.

Minor adjustments may be handled within delegated authority. Scope, success criteria, budget, major schedule, safety, or architecture changes require the designated decision authority.

### 17.9 Progress measurement
Measure progress by accepted deliverables and evidence:
Not Started / In Progress / Submitted for Review / Accepted-Verified / Blocked / Rejected-Rework.

A task is not complete merely because work has started or code exists. Completion requires acceptance criteria and evidence.

For projects with suitable cost and schedule data, consider Earned Value Management (EVM): Planned Value (PV), Earned Value (EV), Actual Cost (AC), Schedule Performance Index (SPI = EV/PV), and Cost Performance Index (CPI = EV/AC). Use only when scope, progress rules, and cost data are reliable. Do not manufacture EVM precision for exploratory or small projects.

### 17.10 Planning cadence
Choose cadence based on project speed and risk:
- daily: blockers and near-term execution for fast-moving work;
- weekly: workstream progress, dependencies, risks, and commitments;
- milestone: formal deliverable and gate review;
- monthly / phase-level: baseline, forecast, resource, and strategic review.

Do not impose meetings whose coordination cost exceeds their value. Asynchronous updates are acceptable when evidence and ownership remain clear.

### 17.11 Completion and handover
A phase or project is complete only when deliverables are accepted, requirements are traced to verification/validation evidence, unresolved risks are disclosed and accepted, operational ownership is assigned, documentation/configuration is baselined, rollback/support/monitoring arrangements exist where relevant, and lessons learned are captured.

### 17.12 Mandatory planning outputs
For substantial projects produce:
- project charter / outcome contract;
- WBS and deliverable dictionary;
- dependency network and milestone plan;
- schedule and estimate basis;
- resource / responsibility matrix;
- risk and issue register;
- baseline and change log;
- stage-gate checklist;
- progress dashboard and status report;
- recovery / replanning record;
- handover and lessons-learned report.

Use the templates in /templates and protocols in /protocols.
