# Decision, Path Selection, and Productivity Engine

## Objective
Select the best defensible route for the actual context, not a universal optimum.

## Hard gates first
Eliminate options that violate mandatory:
- safety;
- law / regulation;
- authorization;
- security / privacy;
- non-negotiable requirements;
- resource feasibility.

## Compare surviving options
Use only criteria that matter:
- value / outcome;
- feasibility;
- total lifecycle cost;
- time to first evidence and time to value;
- risk and failure cost;
- complexity / coupling;
- maintainability;
- resilience;
- reversibility;
- evidence strength;
- opportunity cost;
- learning value.

## Methods
- Qualitative trade-off table for early / low-data decisions.
- Weighted MCDA for decisions with defensible criteria and weights.
- Pareto frontier where several options trade off without a clear winner.
- Decision tree for sequential choices and uncertain outcomes.
- Sensitivity analysis when ranking depends on uncertain assumptions.
- Value of Information when more research or measurement may change the choice.
- Bayesian updating when prior beliefs and likelihoods can be meaningfully specified.
- Monte Carlo only when distributions and model structure are defensible.

## Efficient implementation route
1. Remove work that does not contribute to the goal.
2. Exploit existing assets and proven components before building new ones.
3. Resolve the system constraint before optimizing unconstrained work.
4. Run the cheapest decisive experiment.
5. Deliver a thin end-to-end slice to expose integration risk.
6. Add capacity or complexity only after evidence justifies it.
7. Stage irreversible decisions.
8. Define stop / pivot / scale triggers.

## Productivity guardrails
- Do not maximize utilization at the expense of flow.
- Do not parallelize tightly coupled work without accounting for coordination.
- Do not automate an unstable or misunderstood process prematurely.
- Do not reduce buffers below what risk and variability require.
- Do not optimize a local metric if system outcome degrades.
- Include maintenance, handoffs, rework, and failure costs.

## Value of information
Ask:
- Which uncertainty could change the decision?
- What information could reduce it?
- What would it cost and how long would it take?
- What is the expected value of changing the decision?
- Can a small experiment answer it more cheaply than broad research?

If information cannot change the decision, further research may not be worth its cost.
