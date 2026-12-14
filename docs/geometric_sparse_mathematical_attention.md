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
