# ODE-X adaptive-gap certification — development 009

## Limitation disposition and precheck

008 showed that a fixed parity code already attained the optimal adaptive worst-case cost. Retain the negative result and do not claim a new planning advantage. Before implementing 009, an independent exhaustive decision-tree calculation on hierarchical binary cut matrices established clean worst-case costs of 3 adaptive versus 7 fixed (eight states), and 4 versus 15 (sixteen states). With one detectable erasure, the bounds become 4 versus 14 and 5 versus 30. The current study tests an acquired structural representation, not a new general decision-tree optimality result.

Input is a complete binary hypothesis-by-query prediction matrix, with unit measurement cost and distinct row signatures. The simulator generates cut matrices from trees, permutes rows and columns and complements query outputs; no tree topology is supplied to the acquisition routine. This is stronger structural concealment than passing a known tree, but supplying the prediction matrix is substantive prior information. No physical hidden-variable inference, arbitrary experiment semantics or new mathematical primitives are claimed.

A private witness for query q is a pair of rows differing only at q. If every query has a private witness, any guaranteed fixed design must contain every query. For one detectable erasure, it must contain each at least twice: erase its sole occurrence to make the private pair indistinguishable. These bounds are attainable by measuring every query once or twice. Fixed schedules may stop early only on unique identification; this does not change the worst-case lower bound. If a matrix lacks the private-witness property, the bounded precheck declines to certify the fixed optimum; it does not pretend to solve general fixed-design optimization.

Exact adaptive recursion over surviving candidate sets minimizes worst-case clean depth, with a 100,000 logical operation cap. An erasure returns no information. Retrying once after an erased query attains clean optimum plus one, and an adversary erasing the first query proves the matching lower bound. This is a different noise envelope from the undetectable one-flip model in 008, not a replacement or a general noise solution.

Precheck both regimes and require a strict clean adaptive/fixed gap before running comparative sessions. Include a star cut matrix as a clean no-gap negative control (it does have an erasure gap, reported separately). Public families include balanced trees of eight and sixteen states, an eight-state path and an irregular eight-state tree. The independent clean lower-bound checker explores feasible candidate tuples and budgets for the eight-state cases; the fixed bound is additionally checked by exhaustive subset enumeration on these small cases.

## Acquisition and matched controls

Acquire a private-witness edge per query; require exactly one such pair, n-1 edges, connectivity, and exact agreement between each edge-cut component and the prediction matrix. Independently validate the certificate using component merging. Compile a balanced edge-split program on this representation. This is a conventional structural tree-search construction, not an asserted new algorithmic breakthrough.

Four arms receive the identical full prediction matrix: optimal fixed design; generic balanced split over matrix columns; exact optimal adaptive dynamic programming; acquired tree-cut balanced compiler. The generic balanced control is deliberately allowed to produce the same program; equality is a negative result for representation separation. There is no artificial withholding of information or operator access. The exact planner is the stronger worst-case cost control. Do not equate the certified adaptive/fixed gap with an advantage over exact planning or generic balanced splitting.

Compare shared generous budgets (the optimal fixed cost) and shared tight budgets (the exact adaptive cost), with zero or one detectable erasure. Enumerate every state and every possible erasure location up to the generous budget, plus no erasure; many trajectories duplicate after early termination. Two timing rounds. Independently replay responses against the full matrix and evaluate against the reserved simulator state after discovery. More erasures than admitted force abstention; reserved mismatch and forged transcripts are tested. Finite certificates and internal replay are not independent scientific adjudication.

## Resource accounting and gates

Each benchmark session executes in a fresh subprocess with a sixty-second timeout, reports acquisition-inclusive process CPU and Linux peak RSS (KiB, including interpreter/imports), and parent elapsed wall time including startup and serialization. RSS is high-water observation, not enforced memory containment. No GPU or network required by the experiment. Shared protocol precheck, fixture generation and parent aggregation are outside child CPU; the same precheck applies to all arms. Physical intervention costs and energy are not measured. Unit cost is a declared synthetic assumption. CPU and memory figures are descriptive, not inferential statistics.

Require the declared strict gap for each comparison family, correct no-gap rejection, valid tree and program certificates, no incorrect unique outputs in the admitted envelope, and strict evidence accounting. Preserve every result. If structural and balanced programs are identical, do not claim representation separation or attribute the gap to a distinctive mechanism. If exact planning is better on irregular cases, report that rather than tuning the family. Do not promote scientific discoveries or advance stages 3–7.

Open limitations: full predicted response matrix is supplied; tree-cut structure and unit-cost/erasure assumptions are restricted; externally frozen and genuinely different mathematical families are absent; calibrated stochastic noise, authenticated real interventions, energy, enforced memory and external adjudication remain open. The next research effort should focus on acquiring a useful prediction representation from incomplete evidence rather than repeating fixed-grammar planning comparisons. A failure to demonstrate distinctive capability must remain a failed research gate.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_adaptive_gap.py' -v
python -m scientia_x.axiom_adaptive_gap_benchmark
```

## Measured result — 2026-12-12

Implementation commit e3badfc6ba58310266a95a7a2ad57b99e0e53a58; AXIOM-X CI #115 https://github.com/psalmprax/non-neural-program-search/actions/runs/48931873548. All six initial regression tests and the benchmark step passed.

| Family | Fixed clean | Exact adaptive clean | Fixed one erasure | Exact adaptive one erasure |
|---|---:|---:|---:|---:|
| Balanced 8 | 7 | 3 | 14 | 4 |
| Balanced 16 | 15 | 4 | 30 | 5 |
| Path 8 | 7 | 3 | 14 | 4 |
| Irregular 8 | 7 | 4 | 14 | 5 |
| Star 8 (negative control) | 7 | 7 | 14 | 8 |

The star fails the required clean gap and was excluded from comparative timing by the predeclared rule; its erasure gap is reported separately. Four comparison families, four arms, two measurement envelopes, two budget levels and two rounds yielded 14,336 records, including repeated trajectories. No evaluation mismatches in any arm. Every arm solved all 1,792 records per arm under the generous budgets. At the tight adaptive budgets, every adaptive arm solved 1,792/1,792; fixed solved 18/80 clean and 272/1,712 erasure records, total 290/1,792. Unsolved fixed cases abstained. These are constructed exhaustive scenarios, not independent discoveries.

Measured median total CPU per isolated session, one-erasure regime (ms, includes both budget levels and independent replay):

| Family | Fixed | Generic balanced | Exact adaptive | Acquired structural |
|---|---:|---:|---:|---:|
| Balanced 8 | 27.834 | 21.116 | 21.026 | 21.321 |
| Balanced 16 | 321.855 | 182.313 | 199.281 | 193.413 |
| Path 8 | 27.988 | 21.125 | 22.012 | 22.063 |
| Irregular 8 | 28.467 | 20.825 | 21.833 | 22.141 |

The structural compiler has identical programs to the generic balanced control and higher descriptive CPU medians in every family in both regimes. Fixed arm CPU is not an equal-coverage comparison at tight budgets; the table includes generous and tight runs. The measured adaptive/fixed cost gap cannot be attributed to an ODE-X-specific mechanism.

## Stronger mathematical disposition: structural equivalence

For a certified tree and a connected surviving vertex set S, a cut induced by edge (u,v) partitions S nontrivially if and only if both u and v belong to S: if S intersects both sides, the unique tree path between those vertices crosses (u,v) and lies in S. Conversely, if both endpoints are in S the cut necessarily splits S. Either response restricts S to a connected component, preserving the invariant by induction. Hence the structural edge compiler and generic matrix compiler consider precisely the same informative queries at each node, apply the same balance score and query-ID tie break, and generate identical decision trees. This conclusion is independent of CPU timing.

A separate local exhaustive check enumerated all connected vertex subsets of the five generating trees and compared these two query-eligibility predicates: balanced8 392, balanced16 28,140, path8 252, irregular8 371, star8 945 comparisons, total 30,100, without disagreement. The proof, not the finite checks alone, establishes equivalence within the specified tree class.

## Resource-accounting correction

Initial run #115 reported rusage peak RSS per subprocess. Some smaller later sessions had higher values than larger earlier sessions; this may reflect interpreter/startup or inherited process high-water effects and retained benchmark data, so do not interpret those values as algorithm-only memory or a reliable memory advantage. Follow-up commits 5a436636761b315e8865164d5b9c27e1dd17f21f and 66f0b4bf3325f7adc34247b82702fd6bfc4d3ce9 separate Linux executable VmHWM from rusage peak, record initial VmRSS/VmHWM, and add parser and missing-metric regressions. The revised memory metric remains inclusive of imports and retained records; no hard memory enforcement or energy measurement. Revised CI is separate from run #115; do not claim those follow-up tests passed until verified.

**Decision:** accept the strict adaptive-gap precheck, tree-cut certificates, independent replay and isolated CPU measurement as bounded capabilities. Demote the structural balanced compiler to a certificate-producing alternative, not a distinctive discovery policy. The generic balanced compiler is the simpler preferred method for these fixtures. This resolves the 008 no-gap limitation in the specified families, not the broader representation-separation problem. Detectable erasure handling does not establish robustness to unknown corruption or continuous noise.

**Next gate:** stop iterating on supplied complete prediction matrices as a proxy for autonomous intelligence. Require a task where the prediction structure itself must be acquired from incomplete source observations, with independently sealed target evidence, a competitive generic representation learner and a matched exact or symbolic control. Test whether the acquired representation enables a capability unavailable to those controls under the same evidence and resource bounds. Register missing physical costs, calibration, external adjudication and scientific novelty as open blockers. No stage 3–7 advancement or governance changes.
