# Consolidated remediation increment 04 — 2026-12-15

Predecessor `27f4ad36e036c53aeb3642609702e6f41dd60e2d`: all six exact-head CI workflows passed. Single PR #43, stage unchanged. This increment addresses an independent RDTE V.2/RD-09 verifier correctness defect and avoidable verification work. It does not close the parent research gate or all remaining implementation limitations.

## Lower-set exact polynomial verification

The prior checker used the full Cartesian product of axis-degree bounds. Add a conservative total-degree bound: constants have degree zero, variables one, negation preserves degree, addition takes the maximum, and multiplication adds degrees. For the difference between the executable DAG and the declared sparse polynomial, take the componentwise maximum of their axis bounds and maximum total bound. Let S consist of nonnegative integer vectors inside both bounds. S is downward closed. Monomials indexed by S span the polynomial difference. Products of univariate falling factorials indexed by S are another basis of the same space, because their leading monomials have coefficient one and all lower monomials stay in S. Evaluating these basis functions at S gives a triangular matrix under total-degree ordering, with nonzero diagonal (products of factorials). Thus exact equality at every point of S proves equality over Q. No probabilistic testing or shared symbolic expansion kernel is substituted for proof.

The checker counts points by truncated integer convolution before evaluation and enumerates only the lower set. Existing per-axis degree, instruction, rational intermediate and evaluation work caps remain. The work proxy still excludes validation and bit-level arithmetic cost; no hard memory or total CPU guarantee. Conservative syntactic degrees may still force abstention for identities involving cancellations. Successful exact proof and counterexample statuses unchanged; point and work counts change. The existing four-variable separable example now expects eleven points rather than sixteen; this integration assertion and full repository suite require new-head CI.

## Bind pin to executable instructions

The prior verifier constructed executable operations from mutable instruction rows, then serialized the original nested lists to check the pin. A deterministic mutation injected at the serialization boundary caused the original constant-one program to be evaluated against target one while the expected pin committed to constant two; the old checker did not reject. The repair copies the envelope, snapshots bounded rows into validated tuples, reconstructs the canonical JSON from the values actually used by evaluation, and snapshots target terms. The old wire encoding and program hash remain unchanged for valid stable inputs. The injected mismatch now raises ValueError. This ensures the verified program pin matches the executable snapshot, not an atomic transactional snapshot of an arbitrarily concurrently mutated input graph; callers must retain stable intended targets. This test is a boundary fault injection, not measured race incidence.

## Focused actual local validation

Reconstructed the complete previous checker, verified Git blob SHA 9b6f554f69bf8a1f4add30e6590509417d629bf6 before applying changes. Ran the new dedicated test file against the predecessor: four failed, one passed. New checker: five passed in 0.06 seconds, including 48 seeded rational-polynomial identities and 48 altered-target counterexamples, mixed axis/total-degree grids, degree-sensitive vanishing polynomial, exact budget refusal, degenerate constants and malformed inputs, and the injected pin mismatch. Compilation and tracked diff whitespace checks passed. Exact locally tested checker and standalone test blob hashes matched GitHub uploads. Added the dedicated test to the explicit Discovery workflow list. Full installed-package integration tests were not run locally; only the independent checker and new focused tests were executed in an isolated source subset.

For the constructed sum of four sixth powers, identical 27-instruction DAG (23 arithmetic operations):
| Metric | Old Cartesian | New lower set |
|---|---:|---:|
| Evaluation points | 2401 | 210 |
| Metered scalar work | 122451 | 10710 |
| Median verification time, seven local runs per arm | 50.161 ms | 4.514 ms |
| Proof at 12000 work cap | UNRESOLVED | EXACT_GRID_PROOF |

The high-cap timing comparison uses identical fixed inputs, both return EXACT_GRID_PROOF, no changed arithmetic DAG. Development-only local timing, not a representative scientific workload or general speed guarantee. No change to physical resource enforcement.

## Remaining work

All closure criteria in consolidated_limitation_increment_02.md and subsequent scoped reports remain active except the two repaired verifier limitations above. Broader independent certificate kinds, general grammar, engine integration, native refactors, mandatory authority, OS containment and aggregate resource control, matched scientific comparisons and independent acceptance remain open. No parent checkbox closed (17 checked, 85 open). Independent deployment and review dependencies are separately tracked. Stage remains unmerged under the owner condition.
