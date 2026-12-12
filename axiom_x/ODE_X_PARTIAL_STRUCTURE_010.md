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

## Measured result — 2026-12-12

Implementation commit 2df6d660ce71f7e047f597ba8ebe1fd81a540251; AXIOM-X CI #123 https://github.com/psalmprax/non-neural-program-search/actions/runs/48932711943. All five regression methods, the 48 resource-limited benchmark sessions, and artifact publication passed. Matched rank predictions were identical in every session.

Per distinct fixture (one round; all three rank-two arms had the same values):

| Fixture | Correct withheld cells | Incorrect | Abstentions | Bounded status |
|---|---:|---:|---:|---|
| Cross rank 2 | 16 | 0 | 0 | UNIQUE_BOUNDED |
| Scattered rank 2 | 12 | 0 | 0 | UNIQUE_BOUNDED |
| Rank-one generating matrix | 0 | 0 | 16 | AMBIGUOUS |
| Sparse ambiguous | 0 | 0 | 32 | AMBIGUOUS |
| Observed rank-three contradiction | 0 | 0 | 15 | NO_MODEL |
| Hidden rank-three change | 15 | 1 | 0 | UNIQUE_BOUNDED |
| Total | 43 | 1 | 63 | |

Two rounds therefore give 86 matches, 2 mismatches and 126 abstentions per rank-two arm. The unconstrained diagnostic abstained on all 214 missing-cell records. The two positive rank-two families recovered all 28 distinct missing entries. Crucially, the hidden modification remained a wrong prediction even though it was a logically forced value within the incorrect rank-two envelope. This is not a universal zero-error guarantee.

End-to-end median CPU in ms (learning and independent audit):

| Fixture | Row-space | Prefix | Relations |
|---|---:|---:|---:|
| Cross rank 2 | 19.944 | 18.992 | 21.994 |
| Scattered rank 2 | 20.494 | 19.494 | 20.995 |
| Rank-one | 20.487 | 19.995 | 20.995 |
| Sparse ambiguous | 21.998 | 38.987 | 21.995 |
| Observed rank 3 | 19.992 | 19.495 | 18.994 |
| Hidden change | 19.994 | 18.493 | 21.490 |

The relation method generated sixteen forced-entry witnesses in the cross and hidden-change examples, and six events including a contradiction in the observed rank-three example. It generated no forced entries in the scattered example before exact fallback. Some submillisecond learning times were recorded as zero; the end-to-end medians are descriptive, not statistically significant performance estimates. Process peak executable RSS was approximately 23–24 MiB for the rank-bounded runs. The isolated test explicitly verified the child's actual 2 GiB address-space and 20-second CPU limits. This does not measure energy or physical experiment cost.

**Decision:** accept incomplete prediction matrix acquisition, conditional exact consensus, replay and resource enforcement as bounded engineering capabilities. Retain the relation propagator for certificates or early contradiction detection, not as a distinct or uniformly superior discovery engine. Ordinary exact completion has identical predictions. The hidden regime change exposes a material model-class risk that exact verification alone cannot fix.

## Follow-up 010B — rank-assumption sensitivity

Before adding the wider-envelope engine, independently enumerate all GF(2) subspaces of dimension two and three in six coordinates (651 and 1,395, respectively), intersect with each observed row, and union bit supports. The independent local calculation found:

| Fixture | Feasible dim-2 spaces | Feasible dim-3 spaces | Withheld cells forced at rank <=3 |
|---|---:|---:|---:|
| Cross | 1 | 15 | 0/16 |
| Scattered | 1 | 56 | 0/12 |
| Rank-one | 31 | 155 | 0/16 |
| Sparse ambiguous | 256 | 960 | 0/32 |
| Observed rank-three | 0 | 8 | 0/15 |
| Hidden change | 1 | 15 | 0/16 |

Counts are compatible containing subspaces, not counts of distinct full matrices or posterior probabilities. The independent calculation is invariant under the fixture's row and column permutations. Implemented an explicit rank-ceiling sensitivity report using unique reduced-row-echelon bases, checked by independent generator extension, for ceilings 1,2,3. A conservative robust prediction is permitted only on consensus in the largest declared envelope. Because these envelopes are nested, this is simply exact rank-at-most-three consensus, not a learned rank selection algorithm. Four new tests and CI integration added; see axiom_partial_structure_sensitivity.py. No holdout data enter sensitivity inference. This benchmark uses the same public fixtures for stress testing, not new independent evidence. The expected effect is all 107 withheld entries abstained on, including the hidden wrong value; the loss of all correct conditional predictions is material and must not be hidden. Follow-up commits 916cd989cab4d7ec1e377f4de2f1587a3581c731 and 508eb8aeba7d318896b0e43545e8fc3bd45db7ae apply the same Linux subprocess address-space, CPU and wall-clock limits to the full sensitivity benchmark, including its independent audit. The worker reports actual limits and memory high-water marks; a regression test checks them. The logical cap applies to inference, not the independent audit. Follow-up CI is required to validate these changes.

The remaining research problem is evidence-based acquisition of the applicable hypothesis envelope. Finite observations do not establish an upper-rank assumption; wider envelopes avoid this particular mismatch at the price of predictive usefulness. Do not claim that abstention solved model uncertainty. Require future costed acquisition experiments with a separate reserved evaluation partition, explicit alternative model classes, and a matched exact active-observation baseline; where evidence cannot identify the class, preserve the uncertainty. Independent external family freezing, physical costs, calibration, energy and original scientific novelty remain outstanding. Stages 3–7 remain gated.
