# NEXUS v4.1 Static Package Check Results

Command: `python validation/run_package_checks.py`

```text
PASS | Skill frontmatter version | 4.1.0
PASS | Skill title version
PASS | Persian README version
PASS | Changelog v4.1 entry
PASS | 12-step cycle wired into core
PASS | Lifecycle distinction wired into core
PASS | Status model wired into core
PASS | Project Graph schema wired into core
PASS | Work package and deliverable contracts wired
PASS | Assurance distinction wired
PASS | Correct gate range
PASS | No stale metadata version
PASS | Normative task template uses canonical work state
PASS | Current work package contract is v4.1
PASS | Corrected test baseline statement
PASS | Graph nodes schema | node_id,node_type,title,description,baseline_id,work_state,implementation_state,verification_state,integration_state,acceptance_state,operational_state,owner,confidence,evidence_ids,created_at,updated_at
PASS | Graph edges schema | edge_id,source_node_id,relationship_type,target_node_id,rationale,evidence_ids,change_id,valid_from,valid_to
PASS | Local Markdown links
PASS | Manifest file inventory | listed=67 actual=67 missing=[] extra=[]
PASS | Unique numbered core headings | duplicates=[]
RESULT: 20/20 PASS; 0 FAIL
```

These checks confirm package structure and selected invariants only. Behavioral execution in a skill host is still required.
