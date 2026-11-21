# Project Entry & Reconstruction Protocol — NEXUS v4.1

## Purpose
Establish an evidence-backed baseline when NEXUS enters a project at any lifecycle stage. Entry is not a restart instruction.

## Procedure
1. Determine engagement mode, authority, scope, exclusions, decision owner, stakes, and safety boundaries.
2. Identify the exact project/repository/artifact revision and available inspection tools.
3. Inventory artifacts and inspect the source material needed for the requested decision. Record inaccessible items and avoid claiming they were reviewed.
4. Build an evidence ledger using the evidence classes in `SKILL.md` Section 2.17.
5. Identify intended outcomes, stakeholders, system boundary, non-goals, constraints, and success evidence.
6. Reconstruct the lifecycle/phase position and partition the project into stable-ID elements.
7. For each material element, record separate work, implementation, verification, integration, acceptance, and operational states. Do not collapse them into a single progress label.
8. Map needs, requirements, architecture elements, work packages, deliverables, tests, and evidence in the Project Graph when project scale justifies it.
9. Identify reusable work, obsolete/invalid work, work that is implemented but unverified, and unknown/uninspected areas.
10. Produce a Current-State Baseline, Project Graph (or proportionate traceability table), Unknowns Register, and evidence-backed gaps.
11. Do not recommend major redesign or restarting from zero until material evidence gaps and current-state uncertainty are visible.

## Evidence rules
- A document proves what was documented, not that the described capability exists.
- Code is evidence of an implementation artifact, not correct behavior.
- Unit tests do not establish end-to-end or production behavior.
- Mocked API tests do not establish live service compatibility.
- A branch name or commit message does not prove the feature is merged, released, or accepted.
- A progress percentage requires a defined denominator, weights, acceptance criteria, and evidence.
- A missing artifact means UNKNOWN/NOT INSPECTED unless a valid search establishes absence within a declared scope.

## Exit gate
Pass when project identity, exact revision, scope, intended outcomes, major elements, status dimensions, critical dependencies, evidence gaps, confidence, and next decision are recorded. Otherwise mark PARTIAL or BLOCKED and state what is missing.
