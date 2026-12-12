# ODE-X autonomous relationship discovery — public development 006

## Objective and boundary

Experiment 005 provided local input/output signatures. This experiment removes that information in a finite three-channel laboratory. The proposer sees three named binary channels, one passive observation, a catalog of permitted perfect interventions and observed intervention responses. No causal order, parent sets or target truth tables are supplied. Channel identities, deterministic acyclic semantics, the binary domain and ability to clamp and measure all channels remain supplied assumptions. This is not arbitrary mathematical structure inference, a latent-variable method, or an originality claim.

Represent a mechanism by three four-bit truth tables, each indexed by the other two channels in ascending order. A parent is present exactly when changing that coordinate can change the truth table. Exhaustively enumerate 16^3 assignments and reject cyclic parent graphs. Filter the finite archive by exact passive and intervention consistency. A unique model is unique only in the declared finite grammar and collected evidence. If the catalog cannot distinguish surviving models, abstain; if the intervention or planner budget expires, abstain; if all models are contradicted, report NO_MODEL. The engine is advisory and does not change Lean or APEDP-X verdict authority.

## Experimental interventions and competing policies

There are eighteen distinct interventions clamping one or two nodes, two double-clamp settings are reserved exclusively for evaluation. Single clamps cost one synthetic unit, double clamps cost three. All arms use the same sixteen-action discovery catalog, initial archive, simulator and ten-unit intervention budget. Interventions are executed through a callback that rejects evaluation actions. Each policy sees all observed channels; no target truth tables are passed to it.

- Fixed: first affordable informative action in canonical catalog order.
- Entropy: maximize uniform-prior outcome entropy per declared cost.
- Minimax: maximize worst-case candidate-count reduction per declared cost.
- Obstruction: prioritize worst-case reduction in pairs of candidates with different dependency graphs per cost, then reduction in total model pairs.
- Exact policy: finite dynamic program minimizing worst-case total cost to reach a catalog-indistinguishable class. The exact planner is subject to the same 100,000 logical planner-operation cap. Its unrestricted cost-to-go objective is not an optimal finite-budget success-probability objective; if the preferred first action is unaffordable, select the cheapest worst-case cost-to-go among affordable informative actions.

For a surviving set S, let n=|S| and n_g be the count with graph g. The obstruction score uses D(S)=(n^2-sum_g n_g^2)/2, the number of unordered graph-disagreeing pairs. For action a with outcome classes S_o, prioritize (D(S)-max_o D(S_o))/cost(a). This is a finite decision heuristic related to established active learning, not an asserted new theory. Compare against entropy, minimax and exact decision-tree controls instead of only fixed querying.

## Verification and experimental accounting

The independent checker enumerates acyclic models by topological ordering rather than cycle-filtering all truth tables, and evaluates each intervention by exhaustive fixed-point enumeration rather than topological execution. Test equality of the complete model universes and all response signatures. A hash-chained transcript binds passive observations, selected actions, outcomes, costs and survivor counts; replay verifies the surviving archive and unique-model decision. The hash chain is not an external signature or independent evidence provenance. The reserved evaluation catalog is evaluated only after discovery freezes. A mismatch cannot trigger refitting or rescue.

Ten constructed cases include chain, reversed chain, fork, nonlinear XOR/AND/OR gates, inverted functions, independent channels, a shifted reserved response and feedback outside the acyclic class. The holdout-shift case shares a discovery model with the chain; it is a separate negative control, not an independent mathematical family. Three rounds repeat the same cases across five arms, for 150 task records. Record complete traces, bounded uniqueness, graph count, intervention expenditure, logical planner work and discovery/end-to-end CPU and wall time. End-to-end timing includes independent archive replay. Synthetic intervention costs and the fixed six-unit evaluation charge are reported separately; they are not physical energy or monetary costs. Initial passive measurement and generation of fixture code are excluded. Planner charges are coarse counts of partition/graph operations, not a physical matched CPU budget. The external execution callback is trusted development code, not a secure instrument adapter.

## Decision gate

Require complete grammar agreement, preservation of every in-class true model, no wrong unique in-class outputs, strict intervention accounting, tamper detection and no evaluation rescue. Retain all unresolved cases. A finite held-out mismatch or abstention on a negative control is not proof of universal reliability. A policy that buys a different number of correct discoveries cannot claim equal-work speed superiority based solely on CPU. Compare correct coverage, wrong unique models, graph ambiguity, intervention costs and computational costs separately. The exact adaptive policy is a strong bounded decision-tree control, but not a general causal discovery or symbolic synthesis state-of-the-art benchmark. If conventional policies recover the same representations, do not claim unique mathematical capability. Even a measured advantage does not satisfy the external novelty gate. The source protocol and fixture families are public and developer-authored, not independently frozen.

Stages 3–7 remain gated. Further research needs larger continuous/noisy families, hidden structure, typed operator synthesis, uncertainty calibration, matched external baselines, independently sealed evidence and explicit intervention/resource costs. No governance or APEDP-X promotion rules are changed.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_graph_discovery.py' -v
python -m scientia_x.axiom_graph_benchmark
```
