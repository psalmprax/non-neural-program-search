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

## Measured result — 2026-12-12

Implementation commit 5ed7608a621b7893629eb01e25701f698a58bcad; AXIOM-X CI #92 https://github.com/psalmprax/non-neural-program-search/actions/runs/48929383152. All six graph-discovery regression test methods passed in 9.670 seconds; the full benchmark emitted the following actual results.

| Policy | Matches | Mismatches | Abstentions | Unique bounded before evaluation | Total discovery cost units | Median planner work | Median end-to-end CPU ns |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed | 21 | 3 | 6 | 24 | 174 | 16.5 | 86051118.5 |
| Entropy | 21 | 3 | 6 | 24 | 177 | 56 | 86074789 |
| Minimax | 21 | 3 | 6 | 24 | 177 | 56 | 86042808 |
| Obstruction | 21 | 3 | 6 | 24 | 177 | 110.5 | 86600309 |
| Exact policy | 21 | 3 | 6 | 24 | 186 | 10395 | 96454222.5 |

These counts repeat ten distinct cases three times per policy. All five policies had identical case-level verification outcomes. Seven distinct in-class discovery cases passed reserved evaluation; the independent-channel case remained ambiguous, the feedback case eliminated all candidates, and the held-out shift contradicted a bounded-unique candidate. There were zero wrong unique outputs relative to the generating in-class discovery model, but the held-out regime shift produced a mismatch on every policy; uniqueness must never be treated as promotion. The fixed six-unit evaluation charge per task is separate from the discovery expenditure above.

ODE-X had no advantage in predictive coverage or intervention cost over entropy or minimax; its median logical planner work was almost twice as high. Fixed order spent 58 rather than 59 discovery units per ten-case round. The exact policy spent 62, which is not a contradiction of its optimality objective: it minimizes worst-case catalog resolution cost, not average expenditure on this particular public fixture set. CPU includes common full enumeration, prediction and independent audit; timing differences between inexpensive policies are descriptive and small.

**Decision:** accept bounded autonomous graph construction and intervention/replay as functional development capabilities. Reject any claim that the current structural-disagreement criterion produces a distinctive or superior discovery policy on this evidence. Do not privilege it over existing policies. Next, test whether the system can acquire an executable compositional relation not supplied in a fixed hypothesis grammar and then construct a previously unavailable discriminating experiment. Use independently frozen non-binary/hidden-structure families and matched generic symbolic synthesis, algebraic elimination, causal structure learning and adaptive experiment controls. Require explicit applicability certificates, intervention cost measurement, resource isolation, and external verification. The previous negative results and Stage 3–7 gate remain binding.
