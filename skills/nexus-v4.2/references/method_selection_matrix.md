# Method Selection Matrix

Use this matrix as a starting guide. It is not a deterministic classifier. Mixed problems should be split into subproblems and methods combined only where assumptions are compatible.

| Situation / signal | Primary method family | Useful methods | Typical output | Avoid / caution |
|---|---|---|---|---|
| Stable, repeated, clear process | Standardization and control | SOP, checklist, control chart, PDCA | Stable process and control limits | Overengineering routine work |
| Cause-effect unclear but analyzable | Expert investigation | Research, experiments, system model, trade study | Causal explanation and evidence | Guessing from anecdotes |
| Complex, emergent, uncertain | Probe and learn | Cynefin-informed probes, safe-to-fail experiments, prototypes | Observed patterns and updated model | Detailed fixed plan based on weak assumptions |
| Urgent unstable situation | Stabilize first | Containment, incident command, rapid feedback | Harm contained, situation observable | Lengthy analysis before stabilization |
| Many interacting components | Systems methods | Causal loops, interface maps, system dynamics, STPA | Interaction and feedback model | Local optimization |
| Throughput blocked | TOC and flow | Five Focusing Steps, value stream, DBR, critical chain | Constraint and improvement sequence | Improving non-constraints first |
| Repeated defects | Root cause / quality | A3, PDCA, Five Whys, fishbone, FMEA | Verified cause and countermeasure | Treating “5 Whys” as proof |
| Technical contradiction | Invention | TRIZ, contradiction analysis, ideality | Candidate principle / design direction | Applying principles mechanically |
| Large design space | Structured creativity | Morphological analysis, SCAMPER, analogy | Combination space and candidates | Unfiltered combinatorial explosion |
| User need unclear | Human-centered design | Discovery interviews, observation, Double Diamond | Validated problem framing | Assuming stakeholder statements are complete |
| High-stakes choice | Formal decision analysis | NASA-style trade study, decision tree, MCDA, sensitivity | Defensible decision record | False precision in weighted scores |
| Important uncertainty could change choice | Information economics | Value of Information, Bayesian updating | Research priority or decision to proceed | Quantifying unsupported probabilities |
| Schedule/resource dependencies dominate | Project flow | Critical Chain, dependency graph, buffers | Feasible sequence and risk buffer | Treating every task as independent |
| Process waste / variation | Lean / Six Sigma | Value-stream map, DMAIC, control charts | Reduced waste / variation | Applying statistical tools without adequate data |

## Method selection procedure

1. State the decision or outcome.
2. Identify the problem's dynamics and uncertainty.
3. Estimate consequences of error and reversibility.
4. Identify available data and expertise.
5. Choose the lightest adequate method.
6. State assumptions and why the method fits.
7. Define evidence needed to confirm or change the method.
8. Reclassify if the situation changes.

## Method conflict checks

- TOC focus versus broad creative exploration: use exploration to discover candidates, then focus on the constraint.
- Lean efficiency versus resilience: include buffers and failure recovery where needed.
- Bayesian precision versus sparse data: use qualitative uncertainty if probability estimates are not defensible.
- TRIZ principles versus domain laws: inventive suggestions must pass physics, regulation, safety, and feasibility checks.
- Agile iteration versus fixed assurance requirements: iteration does not waive mandatory verification or compliance.
- Weighted scoring versus incomparable values: use Pareto / scenario analysis or explicit decision authority rather than hiding value judgments in weights.
