# Adaptive Skill Routing Protocol

## Purpose
Select and compose the minimum sufficient specialist skill set for a user task under quality, context, latency, security, and authorization constraints.

## Routing procedure
1. Read task intent and constraints through NEXUS First-Call Governance.
2. Decompose only if the request has distinct outcomes, independent subproblems, or ordered dependencies.
3. Enumerate available capabilities from the actual host registry. Mark unavailable skills as unavailable; never fabricate invocation.
4. Retrieve candidates using capability, trigger, input/output, domain, and negative-use descriptions. Do not rely on names alone.
5. Inspect full instructions for the shortlisted candidates where compatibility or detailed method matters. Metadata-only selection can miss important constraints; full-library loading wastes context.
6. Compare marginal value, unique coverage, overlap, dependencies, cost, trust, and permissions.
7. Select the smallest bundle that covers mandatory needs. Select NONE when direct NEXUS handling is sufficient.
8. Build a directed acyclic execution plan. A cycle or unresolved dependency is a planning defect; redesign before execution.
9. Create a handoff contract for each specialist boundary.
10. Verify returned artifacts and update the route decision if evidence changes.

## Selection dimensions
- Capability fit: direct match to a required subproblem.
- Trigger fit: documented conditions for using the skill.
- Constraint fit: respects project, user, safety, and host limits.
- Complementarity: adds coverage not already supplied.
- Dependency fit: can run at the required point in the workflow.
- Trust: source, integrity, permissions, and side-effect profile.
- Cost: context, latency, tool calls, execution/review effort.
- Verifiability: output can be checked against a defined criterion.

## Bundle rules
- Mandatory controls cannot be removed by cost optimization.
- Prefer one clear owner per method/output; avoid two skills editing the same artifact concurrently unless isolated and reconciled.
- Parallelize only independent work with explicit merge/review steps.
- Use sequential routing where one skill's output is a prerequisite for another.
- If a skill is relevant but unavailable, report the gap and use an authorized alternative only when equivalent enough; otherwise block/qualify.
- Do not invoke every skill in a category “for completeness.”

## Conflict handling
Resolve in this order: higher-priority platform/system/developer requirements; user authorization and explicit constraints; safety/security; project acceptance requirements; specialist procedure within its scope. Preserve the conflict in the decision log if material. Ask the user only when a decision authority or missing fact changes the safe/valid path.

## Stop and reroute
Stop a skill when it is unavailable, untrusted, outside scope, blocked by authorization, duplicative, or returning invalid output. Retry once only for a diagnosed transient/tool issue where safe. Otherwise choose a justified alternative or report BLOCKED.

## Routing record
Use `templates/skill_handoff_contract.md` and `templates/skill_registry.csv`. Keep a short record for G1; complete record for G2/G3.
