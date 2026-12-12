# ODE-X relation-driven compositional representation synthesis — development 005

## Purpose and limits

Preserve experiments 001–004B, especially the failed amortization gate and the collision-consensus falsification. Do not advance stages 3–7. This study tests a bounded form of nonlinear representation construction, not unrestricted mathematical operator invention.

Input consists of partial observation panels declaring local input/output channel names, but not equations. For each signature combine observations by input tuple, reject contradictory values, and require a unique exact polynomial of degree at most two. A single three-row panel cannot identify the six coefficients of a general bivariate quadratic. Compose identified relations in topological order, beginning at x,y, and reject cyclic, missing or competing relations. The designated endpoint is z. No hidden target values enter acquisition. The supplied channel roles are substantive structural information; the system does not infer causal orientation or arbitrary graph topology from unlabelled observations.

The executable graph uses local degree-two polynomials over rational arithmetic. A canonical expanded polynomial over Q[x,y] is emitted and independently checked by a separate coefficient-expansion implementation. A second local evaluator checks all source observations, and deterministic replay binds the source panels. This establishes exact equality of the fitted expressions, conditional on their rules, not a proof of universal empirical validity or a Lean certificate. All paths are advisory and bounded; no scientific verdict authority.

## Public experimental design

Three constructed families, six partial source panels per family, two panels per local relation. All individual panels are underdetermined. The combined local designs are unisolvent. Two intermediate outputs a,b are acquired from x,y, and z is acquired from a,b. The source schema supplies these input/output roles, but not coefficients. The endpoint has exact degree four. Target tasks fit a new quadratic link from sparse observations in the inherited coordinate; its nonzero highest term gives exact total degree eight. This proves exclusion from the declared dense degree-four polynomial class, not exclusion from general symbolic search or a degree-eight grammar.

Four arms:
- Dense degree-four fit from target observations alone.
- Dense degree-eight fit from target observations alone.
- Relation DAG composition, with source acquisition and replay.
- Ordinary flat polynomial substitution from identical source evidence, with the same acquisition and replay.

The dense arms are information-limited diagnostic controls, not matched-source competitors. The flat arm is the principal matched-source control: it is deliberately permitted to construct an identical canonical representation. The DAG/flat CPU comparison is descriptive only and includes source fit, canonical expansion, replay, independent checks and target evaluation. It does not isolate a unique acquisition mechanism because both share the same acquisition implementation.

Three families, nine target tasks each, three timing rounds, four arms (324 task records; 27 distinct target tasks). Six targets per family use three to five training points and disjoint evaluation points. Controls include insufficient observations, evaluation regime change, and a link outside the admitted quadratic family. Preserve mismatches and abstentions. A passing test is not a discovery verdict. No automatic fallback to a stronger representation after a failed link; that would alter the scope of the comparison.

## Decision criteria

Require exact graph/certificate equality, correct source replay, abstention on underdetermination, detection of corrupted certificates and holdout mismatch, and eighteen distinct degree-eight target matches for both composition arms. Compare matched-source arms task by task. If the flat control produces the identical canonical model and coverage, representation separation remains unresolved even if DAG evaluation is cheaper. Generic polynomial substitution is already established mathematics.

A future experiment must infer useful relations without being supplied the graph roles or desired endpoint, compare strong joint symbolic/program synthesis and algebraic elimination on identical information, and use externally frozen problem families. Source intervention cost, isolated memory, energy, resource enforcement, uncertainty and independent proof/adjudication remain outstanding. Keep all existing governance gates.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_relations.py' -v
python -m scientia_x.axiom_relations_benchmark
```

## Measured result — 2026-12-12

Implementation commit c7bd6704756d6a5178f8fb105ac91a64465f320c; AXIOM-X CI #85 https://github.com/psalmprax/non-neural-program-search/actions/runs/48928609029 passed all five new test methods and the benchmark step.

| Arm | Matches | Mismatches | Abstentions | Median acquisition CPU ns | Median total CPU ns |
|---|---:|---:|---:|---:|---:|
| Dense degree 4 | 0 | 0 | 81 | 1162 | 4003067 |
| Dense degree 8 | 0 | 0 | 81 | 1122 | 10491049 |
| Relation DAG | 54 | 9 | 18 | 3354857 | 14141828 |
| Flat polynomial | 54 | 9 | 18 | 3289826 | 9783920 |

Counts represent 27 distinct tasks repeated three times per arm. Both composition arms matched all eighteen distinct intended degree-eight targets, detected each evaluation regime change, and abstained on insufficient observations and out-of-link cases. No training mismatches. The dense controls saw only target observations and abstained on every task; they are not matched-information competitors. The two matched-source arms achieved identical per-task outcomes and canonical polynomial representations. The paired median CPU ratio of DAG to flat was 1.424260, i.e. DAG was 42.4% more expensive on this workload. These are descriptive timing results, not an inferential speed claim.

**Decision:** the bounded compositional mechanism is functional, but the representation-separation and computational superiority hypotheses fail against the ordinary polynomial substitution control. Do not privilege the DAG over flat evaluation on this evidence. Do not claim that discovering degree-eight expressions from sparse data establishes a new mathematical intelligence; the source panels explicitly supply the local channel roles and the degree ceiling. The next research hypothesis must acquire relation structure without supplied input/output signatures and select experiments to discriminate competing graphs, comparing with matched-information exact algebraic elimination and joint symbolic synthesis. Preserve this negative result and keep stage 3–7 gated.
