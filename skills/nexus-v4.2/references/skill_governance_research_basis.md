# Skill Governance Research Basis

## Purpose and evidence class
This note records the external design basis used for NEXUS v4.2. Official platform documentation is treated as authoritative for the documented behavior of that platform, not as a universal guarantee across hosts. Recent arXiv papers are research preprints; their reported results are hypotheses/evidence from their own benchmarks, not guaranteed performance for NEXUS.

## Design implications

1. **Progressive disclosure and concise entrypoint.** Anthropic's official Skill authoring guidance recommends concise skills, staged loading of metadata/body/references, and keeping `SKILL.md` under 500 lines, with supporting details in separate files. This supports a compact NEXUS Core and on-demand protocol loading.
2. **Host-dependent skill activation.** OpenAI's official Skills documentation describes skills as directories with `SKILL.md`; in its Responses API flow, skill metadata/path are exposed and the model decides whether to invoke a skill and read the body. Consequently, a first-call guarantee must be placed in host-level instructions or deterministic middleware and verified in traces; a skill cannot enforce its own loading order by itself.
3. **Trace-based workflow evaluation.** OpenAI's official agent-evaluation guidance recommends traces to inspect model/tool calls, guardrails, and handoffs, then graders and repeatable eval runs to detect workflow failures and regressions. NEXUS therefore defines trace fields and a repeated A/B/C evaluation design.
4. **Capability-tree discovery and DAG composition.** AgentSkillOS (arXiv:2603.02176, 2026 preprint) proposes capability-tree organization and DAG-based multi-skill orchestration; its reported benchmark results motivate structured discovery and dependency-aware composition, but do not prove the same gains for NEXUS.
5. **Cost-aware set selection.** Optimal Skill Selection for LLM Agents (arXiv:2608.19993, 2026 preprint) formalizes skill-bundle selection under context budgets and reports gains on a benchmark variant. NEXUS adopts the qualitative principles of marginal contribution, redundancy, and context cost, without importing its claimed guarantees or hard-coded scores.
6. **Retrieve-and-rerank / inspect candidate content.** SkillRouter (arXiv:2603.22455, 2026 preprint) reports that skill-body information materially affects retrieval performance in its benchmark. NEXUS therefore does not select solely from names: it shortlists first, then inspects the full instructions of a limited candidate set when compatibility matters. This is balanced against progressive disclosure by avoiding full-library loading.

## Sources

- OpenAI, *Skills* documentation: https://developers.openai.com/api/docs/guides/tools-skills
- OpenAI, *Evaluate agent workflows*: https://developers.openai.com/api/docs/guides/agent-evals
- OpenAI, *Trace grading*: https://developers.openai.com/api/docs/guides/trace-grading
- Anthropic, *Skill authoring best practices*: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices
- Li et al., *Organizing, Orchestrating, and Benchmarking Agent Skills at Ecosystem Scale*, arXiv:2603.02176: https://arxiv.org/abs/2603.02176
- Chen et al., *Optimal Skill Selection for LLM Agents with Provable Bicriteria Guarantees*, arXiv:2608.19993: https://arxiv.org/abs/2608.19993
- Zheng et al., *SkillRouter: Retrieve-and-Rerank Skill Selection for LLM Agents at Scale*, arXiv:2603.22455: https://arxiv.org/abs/2603.22455

## Limitations
- The research papers are preprints and benchmark-specific; external replication and applicability to the user's host/model/skill collection must be evaluated.
- The NEXUS routing score is intentionally qualitative until real traces provide calibrated measurements.
- A capability DAG is a planning representation; it does not itself provide parallel execution, agent isolation, or transaction safety. Those depend on host/runtime capabilities.
- No measured efficiency improvement is claimed in this package. Efficiency gains must be established through paired, repeated evaluations.
