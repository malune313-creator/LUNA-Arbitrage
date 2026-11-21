# Project X-Ray v2.2 → NEXUS v4.1 Integration Map

NEXUS v4.1 incorporates the useful Project X-Ray capabilities into one project-intelligence operating model. X-Ray is not retained as a parallel skill or as a separate mandatory workflow.

| Project X-Ray capability | NEXUS v4.1 destination | Operational rule |
|---|---|---|
| Mid-project entry and project identity | `SKILL.md` Section 2.15; `protocols/project_entry_and_reconstruction.md` | Start with intake and exact artifact revision; never assume a project begins at zero |
| Evidence-led current-state reconstruction | `SKILL.md` Section 2.17; `templates/project_reconstruction_baseline.md` | Distinguish observed, documented, inferred, assumed, hypothesized, proposed, and unknown |
| Repository/artifact inspection | `protocols/project_entry_and_reconstruction.md` | Inspect exact files/revisions; state what could not be inspected |
| Hierarchical project partitioning | `SKILL.md` Section 2.18; `protocols/decomposition_and_work_package_engineering.md` | Use multiple decomposition views and stable IDs |
| Context, functional, structural, behavioral, data, interface, deployment, security, and operational models | `SKILL.md` Section 2.15; Section 5; `references/project_graph_schema.md` | Select models based on questions and domain; no model is mandatory by default |
| Lifecycle reconstruction | `SKILL.md` Sections 2.15–2.16; Section 3.8 | Record project lifecycle state separately from NEXUS's 12-step operating cycle |
| Requirements traceability | `SKILL.md` Section 2.18; `protocols/project_graph_and_traceability.md` | Maintain directional, evidence-backed links across the project graph |
| Prior-art and domain research | `SKILL.md` Sections 2.3–2.5 and 3; `protocols/research_depth_and_stopping_protocol.md` | Research depth and stopping criteria are risk- and decision-proportionate |
| Constraint, contradiction, and root-cause diagnosis | Section 5; `protocols/constraint_contradiction_resolution.md` | Separate symptoms, causes, constraints, and design contradictions |
| Adversarial engineering review | Section 8; `protocols/project_specialization_protocol.md` | Red-team assumptions, hidden coupling, generic boilerplate, and failure modes |
| Gap and maturity analysis | Section 13; `validation/nexus_v4_1_acceptance_tests.md` | Report evidence-backed maturity; never average away a critical weakness |
| Dependency-aware planning | Section 17; `protocols/planning_and_execution_protocol.md` | Preserve baseline, current plan, and forecast separately |
| Change impact and regression control | Sections 2.18 and 17.8; `protocols/project_graph_and_traceability.md` | Trace changes to affected requirements, components, work packages, tests, risks, and releases |
| Release readiness and operational handover | Sections 2.20 and 17.11; `templates/stage_gate_review.md` | Require explicit acceptance, residual risk, operational owner, monitoring, and rollback where relevant |

## Gate model correction
The current NEXUS quality-gate set is G0–G11 (12 gates), defined in `SKILL.md` Section 12. The earlier incorrect gate-range and section references have been removed. Section 14 is the standard-output catalogue, not the quality-gate section.

## Non-duplication rule
If an existing NEXUS module already performs the required function, use it. Add a new module only when it provides a distinct decision capability, output, owner, and acceptance test. The integration map is a routing index, not a second operating manual.
