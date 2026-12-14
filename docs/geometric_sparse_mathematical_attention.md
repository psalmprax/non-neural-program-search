# GSMA-X — geometric sparse mathematical attention

Status: proposed research architecture with a bounded structural retrieval
pilot prepared on 14 December 2026. The full architecture is not implemented.

## Purpose and scope

The non-neural core does not require learned query/key/value transformer
attention. Investigate sparse mathematical selection as a shared scheduling
and retrieval layer for NNPS, GICO-X, UMSD, RDTE/SCIENTIA-X, RME DAGs, ATG and
QPhase/TGSC. Reuse existing constraint, search, information-gain and resource
mechanisms before introducing new machinery. Neural sparse attention remains
an optional external comparator, not a required core dependency.

Attention determines what to investigate first, not what is mathematically
true. A low score is not a proof of irrelevance. Exact proofs, empirical
evidence and heuristic priorities are distinct types. No change to existing
scientific, governance, release or independent review gates.

## Proposed typed graph

Let G=(V,E) represent typed mathematical objects: expressions, tensors,
equations, operators, hypotheses, constraints, evidence and counterexamples.
Record canonical identity, domain/field/shape, dependency relation, provenance,
evidence status and bounded cost estimates. Preserve mandatory transitive
dependencies irrespective of score. Distinguish certified incompatibility
from unknown compatibility; use deterministic stable tie breaking.

Six selection signals:

| Signal | Proposed role |
|---|---|
| Structural | Variables, dependencies, reusable subexpressions |
| Geometric | Symmetry, compatible tensor cuts, rank and transformations |
| Obstruction | Relevant counterexamples and certified exclusions |
| Evidence | Expected information gain under declared uncertainty |
| Resource | Estimated CPU, memory, storage, verification and acquisition cost |
| Memory | Retrieve scoped, verified prior discoveries; honor revocation |

Illustrative priority score (not a theorem):
`S(i,j) = a*R(i,j) + b*I(i,j) + c*G(i,j) + d*O(i,j) - lambda*C(i,j)`.
Normalize heterogeneous signals under a declared resource model; record
weights, uncertainty and provenance. Start with fixed deterministic rules;
learned non-neural policies are optional, developed only on development
evidence and independently evaluated. A score cannot authorize evidence
access, certify feasibility, or replace proof replay.

## Bounded selection and complexity

Use typed indexes, adjacency lists and incremental retrieval, not a dense
all-pairs score matrix followed by top-k masking. If N objects each retain
at most k optional interactions, the optional edge count is at most N*k;
mandatory dependency closure may be larger. An all-pairs baseline can have
N^2 interactions. This is a count comparison, not a runtime guarantee.
Index build/update, candidate generation, scoring, mandatory edges,
verification, storage and repeated evaluation must all be measured.
Worst-case retrieval or dense dependency closure can erase savings.

Suggested bounded loop: retrieve compatible candidates; include mandatory
dependencies; rank optional candidates; allocate budget; execute using the
existing engine; independently verify the result or scoped obstruction;
record proof/evidence and defer other candidates; expand or abstain when
needed. Permanent exclusions require checked certificates under the active
domain and assumptions. For finite tractable spaces, compare exhaustive
fallback and prove coverage when claiming completeness. Otherwise report
UNRESOLVED rather than absence of a solution. No unbounded retries.

## Safety and acceptance

- Test distant but mandatory dependencies, misleading relevance scores,
  invalid domains, adversarial omitted candidates, stale evidence,
  duplicate/cyclic states and exhausted budgets.
- Verify identical semantics and proof obligations for any accepted result;
  check scope and replay of exclusion certificates. Selection must not
  modify the independent verifier, evidence ACL or protected holdout.
- Persist attention/memory only after RME II–V prerequisites; invalidate
  cached scores and indexes when dependencies or policy change. Governed
  promotion, rollback and replay remain required.
- Benchmark ordinary heuristics, constraint propagation, indexed retrieval,
  exhaustive bounded search and relevant sparse neural baselines with
  matched information, resources and tasks. Report candidate recall,
  verified solution rate, abstention, counterexamples, costs and uncertainty.
  Ablate structural, geometric, obstruction, evidence, resource and memory
  signals. Preserve negative results and reject unnecessary complexity.

## Sequencing and integration

GSMA-01 shares ENG-01/02, UNI-01 and TG-01 inventories. A small bounded
GSMA-02/03/06/07/08 experiment belongs within RME1-06/UNI-03, after the
engineering prerequisites and baseline are established. Geometric selection
links TG-04/05; verified operator reuse links RME1-07; evidence scheduling
links RD-05; proof integration links RME1-09. GSMA-09 remains gated by
RME II–V. GSMA-10 shares CMP-01–04 and independent benchmark requirements.
Do not start deferred SEMANTIA-X or other gated stages through this track.

See [ordered TODO](rdte_rme_todo.md) for GSMA-01–10. If conventional
heuristics are equally good or cheaper, retain them. No claim of novel
mathematical intelligence, general speedup, quantum advantage or LLM
superiority follows from this proposal.


### Paired GSMA structural retrieval and static boundary enforcement

At 2b0829c1 all five applicable workflows passed. Advanced the sole feature
ref to e4768cf5 (UMSD shared types, separable factors, five-arm DAG benchmark).
Its exact-head CI is running; inspect all five results and actual benchmark
artifact before promoting this dependent candidate.

GSMA-02/03/07 first bounded structural pilot: gsma_index.py indexes an
already-authorized in-memory snapshot by caller-declared signature/tag.
No all-pairs matrix; deterministic overlap ranking, top-k optional roots,
mandatory transitive dependencies across signatures, reject duplicates,
missing dependencies and cycles. Explicit build/query counted budgets;
no partial closure on exhaustion. A query result is scheduling evidence
only, no mathematical proof or permanent exclusion. Snapshot hash binds
metadata bytes, not mathematical content, provenance or access authority.
Bounds: 4096 objects, 32 tags/deps each, 64 optional roots; dependency
closure can exceed k. Sorting, serialization, Python allocations and OS
resources are not fully metered. No persistence, neural attention, learned
scores or integration with actual PCRG/DAG execution yet.

Actual local tests using exact module in an isolated minimal package:
5 tests passed (100 seeded exhaustive overlap-ranking comparisons,
mandatory cross-signature transitive dependencies, deterministic order,
missing/cyclic/duplicate inputs, budget refusal, sparse postings).
1002-object rare-tag fixture: build 3006 counted units, query 6 units,
one optional root and 1000 unselected objects; no runtime comparison or
universal recall claim. Dense matching and index amortization remain open.
This is a pilot, not closure of GSMA-01/02/03/07.

Engineering: iterative Kosaraju replaces repeated reachability
intersections; graph traversal O(V+E) excluding deterministic output sort.
Preserves nontrivial SCC semantics (single-vertex self edges not reported).
3 local tests passed: 250 random graphs against exhaustive reachability
including reversed inputs, 20000-node acyclic and cyclic graphs, boundary
and self-edge cases. Added opt-in packaged static acyclic gate and CI
invocation, after expected removal of last UMSD cycle. Full audit and
installed package checks pending; do not promote if predecessor failed.
Static analysis does not prove dynamic runtime import closure.
Exact local source and test blobs: GSMA 68348a972b8d1fa06fc4aa2cf5c3ec2da3d74f02,
GSMA tests dacbd68d0bdf8ca2f1d1536441cb833b52c45db9;
SCC 7a823002cadc35d3e9ef8bb2824ba8380088a6a8,
SCC tests e199d64f41c103b261000b496fb84110bfa828a3.
No new branch/PR, no closed research acceptance checkbox.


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


### Paired GSMA batch execution and atomic resource enforcement — 14 December 2026

All five workflows at 0d87310c passed (Engineering 49371296368,
bridge 49371296697, Discovery 49371296461, Core 49371296444,
Geometry 49371296379). Advance research and engineering together.

Implement evaluate_batch in gsma_execution.py, sharing the unchanged
point arithmetic with evaluate_selection. Each invocation copies stable
caller-authorized inputs, recomputes exact proof and selection receipt
once, then evaluates up to 64 canonical rational points in order using
fresh per-point value maps and a single cumulative instruction budget
(max 65536). Coefficient bound stays 4096 bits maximum. Explicit canonical
rows-list byte ceiling (max 1048576; excludes fixed metadata envelope),
ordered coordinate hash, and no partial rows even after late failure.
No persistent trust token, cross-call cache, weakened proof or pruning.
Separate proof/index/query/evaluation units; not complete OS accounting.

Actual local minimal package used exact active source hashes (kernel,
compiler, index, DAG, execution); 17 tests passed in 0.41s. New tests
include 64-point single/batch parity and one replay instrumentation,
reordered batch commitment, every insufficient cumulative budget for
two points, late coefficient/output-byte failure, receipt/claim refusal,
three selection budget refusals, malformed input before replay, repeated
points and whole output. Modified execution blob expected
5bfe734424c1889ccfac1278981fcbae7e2e7288, tests
f9754789395fa5ec77209a25a12f5bf058f0ba06.
Local six-instruction fixture, 64 points, 12 alternating repetitions
per arm (Python 3.13.5): median wall ns singles 66610512, batch 3510698.5;
CPU ns 66615357 vs 3512274. Exact values identical, 320 evaluation
instructions both, canonical rows payload 3909 bytes. Per replay
verification 35, adapter 20, index 46, query 26; singles incur 64
replays, batch one. This is measured in-process small-fixture
amortization, not universal speedup or independent scientific result.
Initial common receipt generated outside both timed arms. New CI
benchmark covers 1/4/16/64 points, reports actual work/time samples and
checks direct rational arithmetic; not yet executed in full checkout.
Remaining: actual CI profile, larger diverse graphs, independent proof,
geometric ranking, bounded multi-query reuse and OS-level containment.
No acceptance gate closed.


### Batch CI evidence and paired coefficient-flattening rank certificates

Discovery run 49375255329 at bec5dc41 passed 681 main + 9 legacy tests,
one external APEDP skip. Downloaded actual artifact 16802485440.
Twelve alternating samples per arm; median wall ns singles/batch:
1 point 296921.5/296741.5, 4 points 1166110/338914.5,
16 points 4763227.5/509293, 64 points 19432304.5/1176014.5.
64-point speedup 16.5239x, identical results and 320 instruction visits.
Each replay charges 35 verification, 20 adapter, 46 index, 26 query
units; 64 vs one replay. Same constructed six-instruction DAG, initial
common receipt outside both timed arms. No independent workload or
general speedup claim. Engineering, Geometry and bridge green; Core
still active at preparation.

Research GSMA-04/TG-04: gsma_rank.py constructs an exact rational
coefficient matrix across a canonical nonempty variable bipartition,
bounded to 2–4 variables and 16 rows/columns. Exact pivot search proposes
a rank-r minor and its inverse. Verification checks B*inverse=I
(rank lower bound) and A=A[:,J]*inverse*A[I,:] (rank upper bound).
Only the conjunction establishes exact matrix rank. A polynomial
flattening rank is not tensor rank/border rank or a computation lower
bound in general. Rank one identifies a separability signal for this
partition; rank above one rules out a single separated product in this
scope, not arbitrary decomposition. No automatic pruning or scheduling
policy yet; existing separability/DAG and proof algorithms unchanged.

Engineering counterpart: distinct certificate checker uses matrix
products and full reconstruction, not the producer's elimination.
Bind canonical input polynomial, dimension and mask; refuse forged
inverse, incorrect rank or changed claim even with recomputed input
hash. Check exact typed indices, witness shape and bounded arithmetic.
Shared counted producer/checker budget and 4096-bit intermediate ceiling;
unencodable rational witnesses, excessive shape and exhausted budgets
return UNRESOLVED. Count model is not comprehensive CPU/OS accounting.
Trusted stable caller inputs required; shared Python rational kernel is
not an independently implemented formal proof system.

Actual local minimal-package pytest: four tests passed in 0.44s,
100 constructed rational matrices of known ranks 1–4, six fixed cases,
forged witness and changed claim controls, all insufficient producer
and verifier budgets on a 2x2 fixture, and four-variable partition
contrast. Local exact kernel blob e087318897faab8fdd97004576f119a892b92074;
new production blob expected 9b5273ee3a1406e0e64088c97df546df73dc2233
and tests 7f81f8c89ffe79f50b7f8326ea6251987200e6ed. Full CI pending.
Next: connect certified ranks to bounded candidate ordering and compare
against cheaper rank-one/support heuristics and stronger conventional
factorization, charging the certificate acquisition/replay cost.
No new branch/PR, no closed research acceptance gate.


### Paired certified rank-informed DAG representation and work accounting

All five exact-head workflows at 44a2ec8f succeeded (Engineering
49377345668, bridge 49377345713, Geometry 49377345813, Discovery
49377345642, Core 49377345686). GSMA-04 first certified rank pilot is
validated, not full tensor-aware attention.

New experimental gsma_rank_dag.py: order variable bipartitions by cheap
support balance, obtain exact certified flattening ranks under a shared
counted budget, order proposed factorizations by r*(m+n) footprint
estimate, reconstruct A=C*(B inverse R) as a sum of products across
disjoint variables, compile and compare actual unique arithmetic DAG
cost, then replay the selected DAG against original polynomial. Expanded
CSE is always a candidate. Untried cuts explicitly deferred; unresolved
rank or bounded-language encoding not treated as false or pruned.
Separate cap on certificate attempts and compiled candidates. Failure
of required final verification emits no selected program. No claim
rank is a lower bound for arbitrary arithmetic or actual runtime.
Engineering fix: charge previously uncharged rational division in
pivot elimination. Shared budget across rank acquisition/checking,
support, proposal, compilation and final replay; no OS bound.
Actual local minimal package pytest: seven tests passed in 0.42s
(4 existing rank tests and 3 new rank-DAG tests), including 30 constructed
rank-at-most-two rational matrices, 7-cut factor fixture, zero/constant/
monomial, exact replay and wrong-claim rejection, deterministic ranking,
deferred cuts, cumulative budget and malformed limits. Exact local kernel
and DAG blobs e087318897faab8fdd97004576f119a892b92074 and
4dad595dc073a130ccb53785a7a10730ec65f53e; changed rank blob
4dc861dd52e6626d9c674ad3da2b96363344109a; new implementation and tests
8d93c4c8e5f8d250f51fd2316ef6d0a4e4c798c7 and
62c4888ddf2630e1133ccdbccd1abceb4eef2965.

Actual local comparison using exact 68 polynomial inputs and recorded
arithmetic costs in prior seven-arm CI artifact 16798232014:
all 68 exact selected DAGs independently replayed; rank-informed 1201
operations vs expanded 1404, fixed Horner 1023, separable 1007, extended
rewrite 981. Rank-informed vs separable 1 win/9 ties/58 losses, vs fixed
8/2/58, vs extended 0/9/59. Total counted work 130170, selected rank-cut
candidate in 65 cases (includes ties with expanded by storage/pin).
Against separable the aggregate cost is 19.27% worse. Retain the negative
result: do not make rank-informed search the default. Same-input
arithmetic comparison only, not matched wall-time comparison. Prior
development cases do not establish independent generalization.
Extend CI benchmark with an eighth rank-informed arm under identical
cap and exact-point checks; full integrated timing and CI pending.
Need stronger conventional low-rank decomposition/optimization
comparators, diverse higher-rank families, and independent verification.
No research acceptance gate closed, no new branch or PR.


### Paired basis-orientation research and verified optional portfolio

At preparation active head 14e31eee integrates certified rank-informed
DAG search and metered pivot divisions; its CI is active. The preceding
44a2ec8f rank-certificate pilot had all five applicable workflows green.
Retain the negative prior rank-vs-separable comparison.

Research: add row-basis orientation (C B^-1)R alongside the original
column-basis C(B^-1 R), same exact certificate, grammar and final replay.
The alternative basis changes arithmetic sharing, not mathematical rank.
On the same 68 prior development polynomials from artifact 16798232014,
actual isolated local comparison completed and replayed all 68 per arm:
column 1201 operations / 130170 counted work; row 1212 / 133426;
optional two-basis portfolio starting from expanded CSE 1170 / 271555
(excludes expanded baseline compilation, includes baseline replay).
Row vs column 20 wins/22 ties/26 losses. Two-basis portfolio vs recorded
separable CSE (1007 operations): 3 wins/7 ties/58 losses. This is still
inferior; do not make either rank method default. Same-input arithmetic
comparison, not matched wall time or independent generalization.

Engineering: new optimize_rank_portfolio accepts caller-supplied pinned
baseline, copies and verifies it against canonical polynomial before
optional trials. Baseline failure exposes no program or trials. Total
counted work includes baseline replay and both optional rank trials;
cap is split deterministically, zero disables trials, unused trial
allowance not redistributed. Retain the verified baseline if optional
trials abstain or do not improve lexicographic arithmetic/storage/pin
score. No assertion of lower total cost; baseline acquisition is external
and must be counted by caller. No persistent trust or OS bounds.
Add row and optional portfolio arms to CI benchmark, ten arms total.
Portfolio benchmark charges prior conventional separable acquisition,
mandatory replay and optional rank attempts in the SAME 100000-unit cap.
Full integrated timings pending. No new default policy.

Actual local minimal package pytest 11 passed in 0.71s, using exact
active kernel/compiler/rank/rank-DAG sources. New four tests cover 40
rank-at-most-two rational matrices in both orientations, exact proof
replay, stronger baseline non-regression, 40 optional budget caps,
baseline budget refusal and forged/false baseline rejection before
optional search. Exact locally tested Git blob IDs:
gsma_rank_dag 268226cf5509dfb353e81d5f90a9fe57c7974b70;
gsma_rank_portfolio 43e0682d0f44568ae32a91a1674c725c3b523b87;
tests ac0975920ecdc4bc1b5208482280d3746d356682.
Full checkout/CI and actual conventional-baseline portfolio timing
pending. Unused budget reallocation, stronger low-rank and rewrite
competitors, general tensor semantics, independent proof and external
frozen families remain open. No new branch/PR, no closed acceptance gate.
