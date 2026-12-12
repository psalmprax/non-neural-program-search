# ODE-X partial prediction structure — development 010

## Limitation disposition

009 established adaptive/fixed cost separation but proved its structural balanced compiler equivalent to ordinary balanced splitting. Retain the negative novelty result. The supplied complete prediction matrix is now replaced by partial observations; missing entries are reserved for evaluation. This is a matrix completion study, not arbitrary mathematical language invention or autonomous scientific discovery. The rank-at-most-two GF(2) hypothesis envelope, row/column identities and observed-cell mask are supplied. There is no independent cross-task transfer: partial target observations are included in the fitting evidence.

The corrected executable-memory high-water accounting from 009 passed AXIOM-X CI #118 at commit 2b84ccc4b0993f554f15a69b916f195a3acea3a1. The new benchmark additionally enforces child RLIMIT_AS (2 GiB virtual address space), RLIMIT_CPU (20 seconds) before exec and a parent 30-second wall timeout on Linux. These are engineering resource limits, not a physical RSS or energy guarantee. Timeouts or subprocess failures fail the benchmark rather than silently publishing partial results.

## Mathematical specification

Every binary matrix of rank <=2 has all rows contained in a two-dimensional GF(2) subspace (extend smaller spaces if necessary). Enumerate all such planes, then independently intersect each row's observed-cell constraints with that plane. A plane is feasible exactly when every row has at least one compatible vector. The union of these row supports across feasible planes is the exact marginal version space. Report a missing bit only if all feasible completions agree; preserve ambiguity otherwise. No model is emitted on work exhaustion. A complete consensus is unique only within the stated envelope.

The relation engine first uses the vanishing 3x3 minors implied by rank <=2. If a minor contains one missing bit, evaluate its determinant at both bit values. If exactly one vanishes, that bit is forced; if neither vanishes, the assumed envelope is contradicted. Repeat until no new facts, then run exact completion. Record each minor and forced bit or contradiction. Independently replay the minor evidence using permutation expansion. This is established determinantal matrix completion, not a novelty claim.

Four controls receive the same partial observations: unconstrained entrywise baseline (broader hypothesis class; predicts no unobserved values), exact row-space completion, exact row-prefix enumeration with incremental GF(2) span and memoized suffix supports, and relation propagation followed by exact row-space completion. The last three have identical rank assumptions and must produce identical consensus wherever complete. The matched controls deliberately can recover the same representations. A difference in runtime cannot establish distinctive representation capability.

## Public protocol and assurance

Six deterministic 6x6 examples: identifiable cross-shaped observations (20 observed, 16 reserved); scattered observations with no fully observed row or column; rank-one source; sparse ambiguous source; rank-three contradiction visible in observations; and rank-three modification hidden in reserved evidence. Permute rows and columns; no generating factors or withheld values enter the learner. Reserve every missing cell for evaluation, freeze the report before evaluation, and never refit on mismatch. The public fixture hashes are integrity identifiers, not independent sealed evidence. The hidden modification must remain an evaluation mismatch even if the bounded version space is unique.

Two rotated timing rounds, four arms, six examples, 48 sessions. Report cell-level matches, mismatches and abstentions separately, not repeated cells as independent discoveries. Include learning and independent audit CPU, startup-inclusive parent wall time, executable VmHWM, initial memory and actual child limits. The logical work cap excludes the independent audit but the child CPU/address-space cap covers the entire worker. Independent checker enumerates ordered generators rather than the canonical plane list; a further brute force test enumerates the complete 3x3 binary universe and checks 24 seeded partial observations. Reject corrupted minor witnesses even after recomputing the hash. Report no speculative predictions on incomplete searches. All mechanisms are advisory only; no APEDP-X or Lean promotion changes.

## Decision and stop conditions

Require exact matched-rank consensus, complete cross-case recovery, ambiguity where appropriate, explicit observed rank contradiction, hidden mismatch, tamper rejection and verified worker resource limits. If all exact rank learners recover identical predictions, the representation-separation gate remains open. If propagation increases CPU, demote it to a certificate-producing alternative. The independent audit shares the mathematical rank prior and does not establish that it is true. Do not equate exact bounded consensus with scientific certainty. The next limitation is selection of the representation class itself, not another optimization of supplied rank assumptions. External frozen evidence, calibrated stochastic uncertainty, physical intervention costs, independent review and original discoveries are not resolved. Keep Stage 3–7 gated.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_partial_structure.py' -v
python -m scientia_x.axiom_partial_structure_benchmark
```
