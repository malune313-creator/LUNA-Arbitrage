# Project Graph Schema — NEXUS v4.1

## Purpose and scale rule
The Project Graph is a traceability model, not a requirement to install graph-database software. Use the node and edge CSV templates, Markdown tables, or a structured model that supports stable IDs and explicit links. For a small task, a short traceability table may be sufficient.

## Node types
`OUTCOME`, `STAKEHOLDER`, `NEED`, `REQUIREMENT`, `CAPABILITY`, `SYSTEM`, `SUBSYSTEM`, `COMPONENT`, `INTERFACE`, `DATA_ENTITY`, `PROCESS`, `STATE`, `WORK_PACKAGE`, `TASK`, `DELIVERABLE`, `TEST`, `EVIDENCE`, `DECISION`, `ASSUMPTION`, `RISK`, `CONSTRAINT`, `RESOURCE`, `CHANGE`, `RELEASE`.

Suggested ID prefixes: OUT, STK, NED, REQ, CAP, SYS, SUB, CMP, INT, DAT, PRC, STA, WP, TSK, DLV, TST, EVD, DEC, ASM, RSK, CST, RSC, CHG, REL. IDs are unique within the project and never reused after retirement.

## Edge types and direction
| Relationship | Direction convention |
|---|---|
| `derives-from` | Derived node → originating node |
| `supports` | Supporting node → outcome/decision/claim it supports |
| `implements` | Implementing element → requirement/capability it realizes |
| `depends-on` | Dependent node → prerequisite node |
| `interfaces-with` | Source element → target element; use reciprocal edge only if needed for queries |
| `produces` | Work package/task → deliverable |
| `consumes` | Consumer → consumed input/data/deliverable |
| `verifies` | Test/review/analysis → requirement or work product verified |
| `validates` | Validation activity → need/outcome/use case validated |
| `evidences` | Evidence item → claim/status/decision it supports |
| `constrains` | Constraint/risk/obligation → affected element or decision |
| `mitigates` | Control/action → risk/constraint addressed |
| `owned-by` | Work item/asset → accountable owner role/person |
| `changed-by` | Artifact/node → change record |
| `supersedes` | New baseline/item → superseded baseline/item |

Do not use an edge unless its direction and meaning are clear in the local model. A relation's rationale and evidence are recorded where material.

## Minimum node fields
`node_id`, `node_type`, `title`, `description`, `baseline_id`, `work_state`, `implementation_state`, `verification_state`, `integration_state`, `acceptance_state`, `operational_state`, `owner`, `confidence`, `evidence_ids`, `created_at`, `updated_at`.

## Minimum edge fields
`edge_id`, `source_node_id`, `relationship_type`, `target_node_id`, `rationale`, `evidence_ids`, `change_id`, `valid_from`, `valid_to`.

## Invariants
- Every accepted material requirement has an originating need/obligation/approved decision and a disposition or implementation link.
- Every material work package is linked to an outcome or requirement and produces a deliverable.
- Every accepted deliverable has acceptance evidence or an explicit authorized exception.
- Every verification/validation claim points to the exact tested baseline/configuration and evidence.
- Every material change has impact links to affected requirements, components, interfaces, work packages, tests, risks, and operational documentation as applicable.
- Unknown links remain explicitly unknown; diagrams are not evidence by themselves.
- Retired or superseded nodes remain in history for traceability.

## Core graph queries
1. Which outcomes lack requirements, implementation, validation, or evidence?
2. Which requirements have no design allocation or verification method?
3. Which components have no originating requirement or approved rationale?
4. Which work packages have no acceptance evidence?
5. Which interface changes affect downstream elements and tests?
6. Which accepted claims depend on assumptions or unverified inputs?
7. Which risks have no owner, mitigation, or accepted residual-risk decision?

## Integrity checks
Reject self-referential edges unless explicitly permitted; reject missing endpoint IDs; detect duplicate IDs; flag cycles in `depends-on` unless the cycle is intentional and modeled as a controlled iterative dependency; flag orphan nodes; flag terminal accepted states with missing evidence. Do not delete history to make the graph appear clean.
