# Project Graph & Traceability Protocol — NEXUS v4.1

## Purpose
Maintain one proportionate model connecting why the project exists to what is designed, built, tested, accepted, and operated.

## When to use
Use a Project Graph for substantial, multi-component, dependency-rich, regulated, long-lived, or frequently changing projects. For small or short-lived work, use a compact traceability table. A graph database is optional and must be justified by scale/query needs.

## Node families
Outcome, stakeholder, need, requirement, capability, system, subsystem, component, interface, data entity, process/state, work package, task, deliverable, test, evidence, decision, assumption, risk, constraint, resource, change, release.

## Relationship families
Use the direction conventions in `../references/project_graph_schema.md`: derives-from, supports, implements, depends-on, interfaces-with, produces, consumes, verifies, validates, evidences, constrains, mitigates, owned-by, changed-by, supersedes.

## Rules
- Stable IDs; never use names alone as identity.
- Every material requirement links to its origin and to implementation/design or explicit disposition.
- Every material work package links to an outcome/requirement and produces an identifiable deliverable.
- Every acceptance claim links to an exact test/review/analysis/demonstration result and evidence.
- Every test result records the configuration/baseline tested.
- Every material change triggers downstream impact analysis.
- Unknown links remain explicitly unknown; do not infer certainty from a diagram.
- Keep node registers and edge registers separate using the supplied CSV templates.
- Preserve superseded nodes and relationships for historical traceability.

## Core queries
- Which outcomes lack requirements, implementation, validation, or evidence?
- Which components have no originating requirement or approved rationale?
- Which requirements have no verification method or result?
- Which work packages are blocked by a dependency or constraint?
- What is affected by a proposed change?
- Which accepted deliverables depend on unverified assumptions?
- Which risks have no owner or mitigation/acceptance decision?

## Exit gate
The graph is adequate when material elements and relationships are represented, missing links are disclosed, stable IDs are used, key queries can be answered, and all acceptance claims can be traced to evidence. Do not claim complete traceability if only a sample or subset was inspected.
