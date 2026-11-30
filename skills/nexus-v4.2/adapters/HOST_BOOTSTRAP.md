# Host Bootstrap Adapters — NEXUS First

## Core limitation
A Skill package cannot force its own loading order. Some hosts expose only Skill metadata and let the model choose which Skill body to read. Therefore “NEXUS first” requires a host-level instruction or explicit orchestrator configuration in addition to this Skill. Verify host behavior; never claim the guarantee without a trace.

## Codex / AGENTS.md pattern
Place a concise project instruction in the applicable `AGENTS.md` (user-level or repository-level according to host rules):

```markdown
## NEXUS First Governance
For every user task, first inspect and apply the `nexus` skill as the managerial governance layer before selecting or invoking specialist skills/tools. NEXUS decides execution gate, risk/research depth, skill routing, permissions, handoff, and acceptance. Do not load all NEXUS references by default; load only those selected by NEXUS. For G0 tasks, answer directly after the brief NEXUS check. If the skill is unavailable, disclose this and do not claim NEXUS ran.
```

## Claude Code / CLAUDE.md pattern
Use the equivalent concise instruction in the applicable `CLAUDE.md`, and verify skill discovery/precedence for the installed version. Do not assume AGENTS.md is automatically read by every host.

## Responses API / custom orchestrator pattern
- Register the NEXUS directory in the agent's available skill/capability directories.
- Put the NEXUS-first requirement in the agent-level developer instructions or orchestrator policy, not only in the skill body.
- If strict deterministic order is required, implement a pre-routing middleware that calls/loads NEXUS policy before exposing specialist execution. Log the route decision and handoff trace.
- Validate the exact uploaded skill version and file inventory.

## Acceptance check
Capture a fresh-session trace for direct, specialist, project, and high-risk prompts. The trace must show NEXUS governance before specialist activation. If the host trace cannot show this, classify first-call ordering as NOT VERIFIED.
