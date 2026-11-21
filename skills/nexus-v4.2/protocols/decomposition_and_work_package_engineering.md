# Decomposition & Work Package Engineering Protocol

## Purpose
Convert approved outcomes and target architecture into a complete, non-duplicative, dependency-aware set of deliverables.

## Decomposition views
Select as needed: outcome/product, capability/functional, structural, process/behavior, dependency, resource, and constraint/risk decomposition. Maintain stable IDs and cross-links in the Project Graph; branches need not mirror one another.

## Hierarchy
`Outcome → Product/Deliverable → Capability/Function → System/Subsystem → Component/Interface → Work Package → Task → Test/Acceptance Evidence`.

## Split/stop rule
Split a node when it contains multiple independent outcomes/responsibilities, has unmanageable dependencies, lacks a clear acceptance test, or has risk/complexity requiring separate control. Stop when one owner role, bounded inputs, manageable dependencies, one identifiable output, and testable acceptance criteria exist. Merge microtasks when management overhead exceeds value.

## 100% scope rule
All approved scope must be represented. Do not silently add speculative scope. Record exclusions and deferred items.

## Work Package Contract
Each material package has ID, parent, purpose, outcome link, current/target state, scope/exclusions, inputs, assumptions, tasks, dependencies/interfaces, resources, risks, deliverable type/format, acceptance criteria, verification method, evidence, owner/reviewer, estimate basis, fallback, exit condition, and status.

## Adaptive deliverables
Choose deliverable format by work purpose/domain: code+tests, research dossier, design specification, experiment package, process plan, financial model, market evidence, runbook, or other appropriate artifact. Standardize metadata and traceability, not the substantive body of every deliverable.

## Exit gate
Every leaf package has an output, owner, dependencies, acceptance criteria, and verification method; all approved outcomes trace to one or more packages and tests.
