# RME1-05 — verified arithmetic DAG and matched CSE controls

Compile bounded rational polynomial ASTs to a deterministic hash-consed
straight-line program (constants, variables, add, multiply, negate; powers
lowered to repeated multiplication). Commutative binary operand indices are
sorted; instruction dependencies precede their consumers. Duplicate and dead
instructions, forward references, cycles, invalid arities/types and incorrect
pins are rejected. Deterministic compilation is not a unique normal form for
all equivalent programs. The pin identifies bytes, not signer identity.

Replay evaluates the program in exact polynomial semantics under the existing
PCRG arithmetic bounds. The caller supplies the target expression and expected
program pin; arithmetic cost is recomputed from instructions. The graph's
dag_identity rule binds a program to a claim and checks both sides against
the program with the shared arithmetic budget. It participates in transitivity
and quarantine. The checker shares the existing rational normalization kernel;
this is not independent Lean verification. No untrusted code is executed.

Bound: 1024 instructions, 1–4 variables, existing PCRG input/bit/degree limits,
100000 default work units per compile or verify. Structural checks and hash
costs are not fully metered. The graph charges both replay checks; benchmark
work sums individual calls. No hard OS memory/time isolation or exact global
canonicalization claim.

## Actual local tests and development experiment

Command from local package directory: PYTHONPATH=. python -m pytest -q
test_computational_dag.py /mnt/data/rme_i_representation/test_representation_search.py
Result: 14 passed in 0.39s (7 DAG tests plus 7 prior Horner tests).
The new suite includes 100 seeded repeated-subexpression cases and false
identity controls, malformed programs, commitment mismatch, budget abstention,
quarantine and transitivity.

Reproduce from repository root:
    PYTHONPATH=src python scripts/bench_computational_dag.py

Same 60 constructed cases as RME I.3, not independent unseen data.
All 60 verified. Fixed baseline verifies all six global variable orders
and the expanded form under the same DAG arithmetic model.

| Representation | Aggregate arithmetic operations |
|---|---:|
| Expanded unshared | 1552 |
| Expanded DAG | 1309 |
| Adaptive tree-selected unshared | 1010 |
| Adaptive tree-selected DAG | 963 |
| Best fixed-order DAG (including expanded) | 953 |
| Per-case minimum over verified candidates | 943 |

Adaptive vs fixed DAG: 8 wins, 35 ties, 17 losses. Adaptive costs 10 more
operations in aggregate (1.05% more than 953). Choosing the cheaper existing
verified graph case-by-case saves 10 operations (1.05%). This is a retrospective
portfolio statistic, not a new DAG-objective optimizer or independent result.
The previous tree-cost advantage does not survive the stronger baseline.

Total counted work: prior optimizer 82798, additional fixed proposals 13784,
compilation 27543, verification 54043. These units differ from evaluation
operation counts; do not infer a runtime break-even. Cost model: one operation
per unique add/mul/neg instruction; constants and variables free. Unshared
counts arithmetic emissions before deduplication (power lowering reuses the
base); this is not hardware cost, allocation, or measured runtime.

## Remaining gates

RME1-05 locally validated, integrated CI pending. RME1-06 must optimize the
actual DAG objective, compare conventional factorization and competitive
rewrite/equality-saturation methods, and measure acquisition plus repeated
evaluation time/memory/storage with matched budgets. RME1-07 operator
invention, RME1-08 broader semantics, independent checking and frozen
benchmarks remain open. No RME II, RDTE V.2, Experiment 015B or stage promotion.


## Shared exact-arithmetic boundary (ENG-01/04/08)

The 14 December static inventory at fe026377 reported a DAG/reasoning_graph
cycle through the verifier's deferred import. Move shared canonical JSON,
bounded rational/polynomial parsing, arithmetic and budget helpers unchanged
into _rational_kernel.py. Keep legacy graph aliases for existing consumers.
The DAG verifier imports this leaf, while the graph calls the DAG verifier.
The new regression pins a shared-subexpression program and its SHA-256,
compilation/verification work, exact proof and budget exhaustion. This is
an engineering prerequisite for RME1-06 and GSMA-08, not independent proof
or DAG optimization. CI is required to confirm parity and the cycle count.


### RME1-06 bounded direct-DAG objective increment (14 December 2026)

RDTE separation at 0e1ae8b2 passed all five applicable workflows. Actual
engineering audit: 255 packaged Python sources, one remaining static cycle
(UMSD constraint/polyhedral), zero missing or unreviewed edges. Do not
block independent mathematical increments on that unrelated remediation.
New dag_rewrite.py ranks complete compiled candidates by unique arithmetic
instructions, then serialized program size and deterministic expression
order. Mandatory expanded CSE and every global fixed Horner order are
included. Bounded best-first search factors variable-bearing groups and
structurally common factors at arbitrary expression subtrees. Baseline
winner and final winner receive exact DAG replay under a shared work cap;
work failure returns no selected program. State/candidate caps report
truncation, never global optimality. New discovery regressions test
non-regression against fixed/expanded costs, deterministic replay, false
identity rejection, bounded work and zero/constant cases. This is a
conventional bounded rewrite-search pilot, not full equality saturation,
operator invention or an independent scientific result. Local full checkout
unavailable; CI pending. Remaining: matched adaptive-tree baseline, stronger
factorization/rewrite competitors, actual whole-cost measurements, frozen
independent families and separate verification. RME1-06 remains open.


### Paired RME1-06 factorization baseline and UMSD boundary increment

The first rewrite optimizer's main discovery regression step passed on
2b0829c1; downstream workflow validation is still in progress at preparation.
Address a research limitation: variable extraction alone misses direct
separable factors. Enumerate disjoint variable bipartitions (at most seven
for dimension four), require complete Cartesian support and exact rational
rank-one cross-products. The factors multiply back to the polynomial.
Include these conventional candidates after expanded/fixed Horner CSE
and before bounded rewrites; report a separate cumulative factor baseline
cost and factor work, and replay the best factor candidate if selected.
Reject factors outside the existing canonical leaf encoding. No learned
operator or general factorization claim. Local isolated exact-source test
passed 100 rational product cases, 100 coefficient-mutation controls,
100 missing-support controls and budget exhaustion. Actual factor module
blob expected ef523479edf0210c3c9533d825a29e46785583be. Integration tests
retain the factor baseline, require three operations on the constructed
four-variable product, and replay the selected DAG. Full integration and
performance comparison remain pending.

Engineering counterpart: dependent UMSD shared constraint type extraction
b2127897 prepared previously; source bodies and direct/wrapper verdict
controls retained. Removed stale comment about the old reverse import.
This commit builds directly on that candidate; no new branch or PR.
No acceptance checkbox closed. Stronger independent factorization and
rewrite baselines, matched adaptive Horner, acquisition/replay/evaluation
CPU and wall-time measurements, and independent frozen families remain open.


### RME1-06 matched five-arm benchmark prepared

Add scripts/bench_dag_rewrite.py: exact original 60 development polynomials
plus eight constructed separable products. Five arms (expanded CSE, fixed
Horner+CSE, fixed plus separable factorization, adaptive tree+CSE, direct
DAG rewrite) independently acquire under the same 100000 counted-work cap.
All accepted programs replay before timing and must agree with direct
rational evaluation at the same 16 points, four repetitions. Rotate arm
order; record per-case status/work, acquisition and evaluation CPU/wall
nanoseconds, Python allocation peak and serialized storage. Retain all
abstentions and compare aggregate arithmetic costs only on common completed
cases. Python allocation peaks are not RSS; tracemalloc affects timings.
No fixed success or speedup threshold. No full benchmark executed yet;
CI artifact required. Still need external independent checker, stronger
factorization/rewrite competitors, frozen families and commensurate
break-even analysis. No acceptance gate closure.


### Matched DAG evidence and paired bounded scheduling increment — 14 December 2026

At e4768cf5 Discovery run 49362741943 passed 663 main and 9 legacy tests,
one external APEDP skip. Downloaded actual artifact 16796870004 and
examined dag-rewrite-profile.json: all five arms completed all 68 cases,
4352 exact rational evaluation checks per arm. Aggregate arithmetic counts:
expanded 1404, fixed Horner 1023, adaptive tree 1036, separable 1007,
direct rewrite 981. Direct vs separable 20 wins/48 ties/0 losses, 26 fewer
operations (2.582%); eight constructed separable products tied 54 each.
Direct vs separable acquisition wall ns 3944969635 vs 1020369400;
evaluation wall ns 185599555 vs 193492541; counted acquisition work
150278 vs 50797; storage bytes 22796 vs 23333; peak traced Python
acquisition bytes 207559 vs 57476. Higher discovery cost overwhelms
the small evaluation saving on this workload. Instrumented single CI
experiment, not RSS, independent data, or universal break-even estimate.
Engineering and Geometry/bridge passed; Core still active at preparation.

RME1-06 response: permit explicit zero rewrite states/candidates to
select the already verified baseline portfolio, retain exact replay
and total-work refusal. When the best item is still the identical
previously checked factor-baseline item, reuse its already charged proof
instead of repeating replay (report verification_reused, final_replay_work).
No adaptive horizon policy or guarantee of lower elapsed time. Extend
benchmark from five to seven arms with baseline-only and limited
(4 states/12 proposals) alongside existing full (16/48) search.
Add zero-cap, bounded-search and insufficient-work controls. Full
integration and seven-arm measurements pending; no new speed claim.

GSMA-08/ENG-08 bounded verified-DAG adapter: derive structural signatures,
operation/variable-support tags and mandatory operand edges from a copied
pinned DAG only after exact replay of caller-provided expression. Select
internal roots and transitive prerequisites using the existing index.
Bind program/claim pins, root, optional cap and all declared budgets in a
deterministic receipt. Recompute the entire receipt against externally
supplied inputs to reject alterations; no selection on proof or budget
failure. Selection remains scheduling metadata, not execution, proof,
pruning or authorization. Separate verification, adapter/index and query
work; failed index construction does not report its exact consumed build
work. No OS limits, authenticated provenance or independent proof kernel.
Four actual local integration tests passed (0.07s) using exact existing
DAG/kernel/index sources (Git blobs e087318897faab8fdd97004576f119a892b92074,
4dad595dc073a130ccb53785a7a10730ec65f53e,
68348a972b8d1fa06fc4aa2cf5c3ec2da3d74f02).
New adapter and test expected blobs a58674ed8c7b2ac944b32df43a9dd5ab9b309f91
and 341d78d017e37cf000eaac5899afa8783e80b213. Covered internal/output
closure, repeated operands, tampered receipts/query/limits, wrong claim
and separate budget refusals. Minimal local package, not full checkout.
Prepared child of b6e59324; preserve active CI and one feature ref.
All formal acceptance gates remain open.


### Seven-arm evidence and bounded GSMA execution — 14 December 2026

All five workflows at 0ce94965 passed. Discovery 49365639613 job
151924430751: 673 main + 9 legacy tests, one external APEDP skip.
Engineering 49365639646 passed new acyclic gate, 260 packaged sources,
zero static cycles, missing or unreviewed edges or wheel differences.
Downloaded actual Discovery artifact 16798232014, seven-arm profile:
all 68 cases per arm, 4352 exact rational evaluation checks per arm.

| Arm | Arithmetic operations | Acquisition wall ns | Acquisition work |
|---|---:|---:|---:|
| Expanded CSE | 1404 | 168523899 | 11086 |
| Fixed Horner CSE | 1023 | 666127789 | 48810 |
| Separable CSE | 1007 | 683670592 | 50797 |
| Adaptive tree CSE | 1036 | 1287167266 | 101313 |
| Baseline-only DAG | 1007 | 849610328 | 51228 |
| Limited DAG rewrite | 1007 | 911487632 | 57858 |
| Extended DAG rewrite | 981 | 2568430809 | 147076 |

Limited search vs separable 0 wins/68 ties/0 losses; extended 20/48/0.
Extended vs separable evaluation wall ns 143957144 vs 148482912.
Retain negative limited-search result; do not make it the default.
Neither count reductions nor cross-run acquisition changes establish
whole-workload superiority. Instrumented development-only results.
RME1-06 remains open, including stronger independent competitors and
frozen evaluation. No horizon-policy learning from these test results.

Research: gsma_execution.py evaluates requested roots and their verified
transitive operand closure in topological order, with exact bounded rational
coordinates and numerator/denominator bits and instruction work caps.
Recompute the selection receipt from externally supplied inputs before
execution; bind point and selection hashes; no partial values on refusal.
For x*y+x*z at (2,3,5), internal root returns 6 using 3/6 instructions,
two selected roots return 6 and 10 using 5/6 instructions, and whole
output returns 16 using all 6 instructions. These are visited-instruction
counts only. Every call also repeats full proof/index/query replay
(e.g. 35 verification, 20 adapter, 46 index, 21 query units for internal
root); units are heterogeneous, so no whole-request speedup or pruning
claim. Internal values are not whole-claim outputs or new proof certificates.
No persistence, arbitrary execution, or OS containment.

Engineering: WorkLimit reports used and limit, excludes refused charge;
failed index construction records exact consumed counted build work
separately from adapter work (previously omitted). Structural bounds and
all prior guard behavior retained. Local isolated pytest 13 passed in
0.27s, including nine prior tests and four new tests with 100 exact
rational point evaluations, receipt/claim refusal, canonical point and
coefficient bounds, work refusal, and every insufficient index budget
in the six-instruction fixture. Exact tested production blobs expected:
gsma_index 93207728bb8a867a272d0cc05a547a721bfbd534;
gsma_dag be5c71e2a21906377c021da04e352bc0c0f50ef3;
gsma_execution e5b48eaf3d9b087e33c5888c6360c0cecede624d;
new tests 2f275dbc479978f3ffe8b42dc4589d0fd5aefefe.
Existing kernel/compiler and prior tests match the active source blobs.
Full repository CI pending. No new branch/PR and no acceptance gate closed.
Next: amortized multi-root/batch verification with explicit costs,
geometric signals and matched exhaustive/conventional selection controls.


### RME1-07 first typed operator transfer and paired proof/resource safeguards

All five workflows at 14e31eee passed. Retrieved actual eight-arm
Discovery artifact 16803458869 (run 49381288644): all eight arms
completed all 68 cases and 4352 exact evaluations per arm. Rank-informed
1201 operations, 839404892 acquisition wall ns, 164279013 evaluation wall
ns, 130170 counted work, 26401 serialized program bytes; separable CSE
1007, 646337132 ns, 141083946 ns, 50797 work, 23333 bytes respectively.
Rank vs separable 1 win/9 ties/58 losses. Retain the negative result.
Advanced sole feature ref to dc0a5bb0 for two-basis portfolio and ten-arm
benchmark. Its exact-head CI must finish before promoting this child.

Existing operator_learning.py learns univariate natural-number recovery
operators with a different domain and Lean monotonicity checks. Do not
duplicate or alter that mechanism. New rme_operator.py admits proposed
rational-polynomial DAG templates (e.g. from existing rank search) after
exact formal-variable proof replay. Typed field Q, 1–4 formal parameters,
1–4 target variables, canonical bounded polynomial arguments. Explicit
substitutions only: no automatic pattern retrieval/unification, no
persistent library, no new proof authority. Direct monomial substitution
independently binds the external target, while a distinct DAG inliner
substitutes actual argument programs with hash-consed sharing. Exact
final target replay required before selecting transfer.

Engineering: operator and application content commitments, replay on
every application, wrong-claim/tampered-rehashed template refusal,
canonical input and arity/domain bounds. Shared total work cap covers
template replay, direct substitution, expanded baseline acquisition and
replay, optional inlining and replay. A smaller optional-transfer cap
cannot discard a valid expanded baseline; required proof failure returns
no program. Operator acquisition/admission outside application must be
counted separately in whole-cost comparisons. No OS containment or
authenticated provenance. Not an independent formal proof kernel.

Actual local minimal package pytest 5 passed in 0.25s (Python 3.13.5);
first run correctly rejected an erroneously expected target in test
fixture, fixed the argument mapping and reran all tests. Exact existing
kernel/compiler hashes e087318897faab8fdd97004576f119a892b92074 and
4dad595dc073a130ccb53785a7a10730ec65f53e; rank source
4dc861dd52e6626d9c674ad3da2b96363344109a and two-basis rank DAG
268226cf5509dfb353e81d5f90a9fe57c7974b70. New tested blobs:
rme_operator d79f31343d179d542241d69ef00641f8f5451b5d;
tests 1b405459a0931bde0566df1d4f26ae4139410513.
50 deliberately constructed square-template applications: all replayed,
expanded CSE aggregate 615 operations, transferred 215, same hand-designed
template 215 (50/50 wins vs expanded; no improvement over equal library).
Application counted work 11717 total = 8104 required + 3613 optional,
excludes prior template acquisition and admission. No matched runtime
or strong conventional factorization claim. Existing rank search also
supplied a four-parameter product template transferred to two variables
with repeated arguments: 6 expanded operations to 2. Negative controls:
93 insufficient mandatory caps, optional caps 0–34, false/rehashed
template, unrelated target, invalid arity/canonical types, cancellation,
constant substitution and non-polynomial domain refusal. Full repository
CI pending. Still need autonomous template discovery/retrieval, stronger
equal-budget competitors, acquisition and amortization measurements,
independent families/checkers and resource isolation. RME1-07 remains
open. No new branch/PR, no closed research acceptance gate.


### RME1-07 finite automatic operator binding and catalog integrity

Research: new rme_retrieval.py enumerates bounded formal-variable bindings
from a default pool of variables, signed variables and translations by
+1/-1, or a caller-declared pool of up to 24 canonical polynomials.
Up to eight pinned operators and 256 binding attempts, interleaved
round-robin across admitted entries. Match by exact monomial substitution,
not finite point agreement; inline only exact matches and verify final
DAG against externally supplied target. Compare actual arithmetic cost,
serialized size and pin. No unrestricted unification or automatic
learning of new operators; library is supplied, not inferred.

Engineering: require external catalog commitment and exact per-entry
content commitments; replay each operator's formal proof before binding.
Rehashed false operators cannot authorize transfer. Mandatory expanded
baseline compiled/replayed first; all optional search uses one capped
budget covering pool preparation, operator replay, substitution and final
candidate replay. Refusals preserve verified baseline, report deferred,
capped, unresolved or exhausted finite pool without claiming global
nonexistence. Canonical field/arity/pool checks, duplicate refusal and
bounded JSON. Parsing, allocation, hashing and other work not fully
metered; no OS bound or authentication claim.

Actual local minimal package pytest: nine passed in 0.38s (five prior
operator tests plus four new tests). Active/prepared exact blobs:
kernel e087318897faab8fdd97004576f119a892b92074, compiler
4dad595dc073a130ccb53785a7a10730ec65f53e, operator
d79f31343d179d542241d69ef00641f8f5451b5d, prior operator test
1b405459a0931bde0566df1d4f26ae4139410513. New tested blobs:
retrieval 25d98cfb050b098284225b04ae5566c1c0b18fe5;
tests 6c18974301190343b5b9e560dbc97ad440e840f8.
Automatic shifts, rational custom pool, missing matches, exact replay,
determinism, required budget refusal, all 81 optional caps 0–80,
rehashed false catalog, duplicates and malformed types tested.

Actual local deliberately constructed nine-case shift grid:
F(x+i,y+j)=(x+i+y+j)^2, i,j in {-1,0,1}. All nine accepted and replayed.
Aggregate arithmetic costs expanded 84, retrieval 26, explicit supplied
binding 30; retrieval improves two cases and ties seven, no losses.
576 binding attempts, 44 exact matches; 30804 counted work retrieval
vs 1843 explicit transfer. Five alternating repetitions per case/arm;
sum of per-case median wall ns 53029322 vs 10450711, ~5.07x slower.
Same supplied square template, different search breadth/information.
Not an equal-search-budget conventional optimization comparison or
independent scientific result. Operator acquisition/admission excluded
from both arms. No speedup claim. Stronger binding inference, multi-entry
fairness tests, independent families, hand-designed equal-search
baseline, full cost comparison and proof/resource isolation remain open.

At preparation, sole branch dc0a5bb0 has Discovery, Engineering, Geometry
and bridge green; Core still running. This candidate follows prepared
557b7e67; preserve current CI head until exact-head workflows pass.
Do not close RME1-07 or ENG-08. No new branches or PRs.


### Owner limitation gate: finite binding correctness and acquisition audit

Owner clarified: resolve correctable limitations of the current
implementation before proceeding to a subsequent research component;
record external blockers separately. Passing CI is not evidence that
no limitations remain. All five workflows at dc0a5bb0 passed, including
Core 49383536151. Review and repair current RME1-07 finite retrieval,
not advance the next research milestone.

Fixed two observable search defects: exact cardinality at max_bindings
no longer produces a spurious capped status (track remaining tuples
per entry); a single unrepresentable substitution or candidate no
longer stops unrelated binding exploration. Distinguish shared local
budget refusal from per-binding representation failure; count unresolved
bindings and preserve incomplete search status rather than certify
nonexistence. Round-robin fairness control with two operators added.

Research performance repair: optional two-point finite-field mismatch
screen (prime 65521), precomputed argument residues/powers. Equal
rational polynomials with denominators invertible modulo p necessarily
have equal residues; a mismatch rejects only that concrete binding.
Noninvertible denominators abstain from screening. Coinciding residues
never accept an identity: every surviving binding uses exact rational
substitution and accepted programs replay against the target. Explicit
screen=False exhaustive comparator. Charge residue construction,
fixed modular exponentiation allowance, powers and modular evaluations
inside shared optional budget. Not an instruction count or OS limit.

Actual isolated local pytest: 13 passed in 0.61s, including nine prior
operator/retrieval tests and four new tests: 50 seeded screened/exhaustive
parity cases and exact-cap boundaries, deliberate modular collision,
noninvertible denominators, per-binding representation refusal with later
valid match, two-entry interleaving and input checks. Tested source blobs:
_rme_binding_screen 4ac5fa40634a62573563d3542954f88aa0c978a4,
rme_retrieval e7435ec5609cd83a03498d9e3b814ad7ab343829,
tests a85a5ba66c0165413347985aa835b04220c21810.
Actual matched benchmark script blob 76926eb4c05f4eb575f9308db20da245787e376c:
eight alternating repetitions on each of nine previous shift cases,
exhaustive/screened: 576/576 bindings, 576/52 exact checks, 0/524
certified modular mismatches, 44/44 exact matches and replays,
26/26 selected arithmetic operations, identical selected program pins.
Counted work 30804/13802; aggregate per-case median wall ns
58765154.5/32314231.0, CPU ns 58777902/32325427.
This is a local constructed fixture, not a universal improvement;
screening can consume more work on dense collisions or small pools.
Include same benchmark in Discovery CI and artifact. Common initial
operator acquisition/admission excluded equally. Independent full-cost
conventional comparisons, stronger argument inference, full OS and
allocation accounting and independent formal verification still open;
do not claim no remaining limitations, close RME1-07, or move to the
next research milestone on this evidence. No new branches or PRs.


### Current RME1-07 limitation repair: exact complement inference

At active head 4a3e12b6 Discovery 49387787417 passed 705 main +9 legacy
tests (one skip). Downloaded actual artifact 16808655211; exhaustive
vs modular-screened retrieval on nine constructed shift cases:
576 vs 52 exact checks, 44/44 exact matches and identical selected
programs (26 arithmetic operations). Counted work 30804 vs 13802,
sum per-case median wall ns 41428129.5 vs 21293699.0. Other Engineering,
Geometry and bridge workflows passed; Core still active at preparation.

Research improvement: for the exact two-argument template (a+b)^2,
derive a rational affine root of the supplied quadratic target using
integer square roots and coefficients, then verify its square exactly.
In Q[x], an integral domain, (a+b)^2=L^2 implies a+b=L or -L.
Index canonical pool polynomials and compute +/-L-a complements.
This rejects only impossible concrete bindings; all surviving bindings
still require independent-of-inlining exact substitution and final DAG
replay. Unsupported/non-affine/nonsquare targets abstain and use existing
modular screening; tiny searches (min(pool cardinality, binding cap)<16)
skip screening setup. No unrestricted solver, no global completeness
claim, and no removal of enumeration or weakening of the baseline.

Engineering: shared optional work cap includes exact root recovery,
lookup keys and complement construction, per-binding lookups and all
replays. Explicit infer=False retains modular-only comparator; screen=False
disables both. Reports distinguish exact complement, modular and no screen.
Threshold is a conservative heuristic, not a proved optimal policy.
No OS or complete bit-complexity limit. Existing proof/fallback preserved.

Actual local minimal-package tests: 16 passed in 0.76s, including prior
13 tests, 2235 exact pairwise lookup/direct-substitution checks (60
six-argument pools and three five-argument controls), rational affine
roots, nonlinear argument cancellation, zero/constant targets, unsupported
targets, small-search bypass, actual modular fallback collision/denominator
controls and nine optional budget caps. Exact source/test/benchmark blobs:
join 94c539af42c04ab09c1cfe74200d85d3afff81f1;
retrieval d42c1f126bab35ba1ea54e09a4a5eb18c0adaec7;
tests 2a42789813f9f1354309944905f99e3d088683c6;
benchmark 31ac3ea26d0323df91db328129a3b8973ea0ab7c.
Actual local three-arm benchmark, eight alternating repetitions per
case, exhaustive/modular/inferred: 576 bindings each, exact checks
576/52/44, matches and replays 44 each, identical program pins and
26 total arithmetic operations. Work 30804/13802/8863. Summed per-case
median wall ns 55996635.5/31694256.5/29403976.5; CPU ns
56002665/31702006.5/29414101.5. Modest measured time improvement over
modular despite counted-work reduction; constructed square family
only, no independent generalization or equal-budget conventional
superiority. Modular remains middle arm in alternating order;
operator acquisition/admission equally excluded. Updated actual CI
benchmark; full integration pending.

Current implementation limitations remain: special-case inference,
general bounded constraint-guided binding, dense/collision-heavy and
larger multi-entry workloads, stronger equal-search conventional
comparators, complete allocation/bit-cost accounting and OS containment.
External independent review and running predecessor CI are blockers,
not substitute names for correctable defects. Remain in RME1-07;
no acceptance gate closure, no new branch or PR.
