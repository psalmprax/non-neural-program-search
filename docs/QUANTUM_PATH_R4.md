# SCIENTIA-X VQC R4: accelerated exact algebraic queries

R4 preserves V1.1's exact `Z[zeta8] / sqrt(2)^h` API and the original
source circuits, not only approximate complex outputs. The implementation is
a bounded classical simulator, not evidence of quantum advantage.

## What changed

1. **Bitset quadratic Gauss sum.** If the restricted phase has only even
   linear coefficients and coefficient-four pair terms, view it as
   i^(L*x + 2 sum E*x*x), with one integer adjacency mask per variable.
   Summing a variable with odd local coefficient a produces the scalar
   (1+i^a) and a phase i^(-a parity(neighbors)); this adjusts local
   coefficients and toggles the neighbor clique. For even a, the sum is
   zero unless parity(neighbors)=a/2. If a neighbor exists, eliminate it
   simultaneously using that affine relation, accumulating the exact
   constant, linear and pair effects. This avoids rebuilding sparse
   dictionaries, affine polynomial multiplication and recursive calls.
   A nonquadratic polynomial falls back to the existing branch solver.
2. **Union-find factor discovery.** Phase monomials form a hypergraph:
   components and their term bags are computed once rather than repeatedly
   scanning all terms for each connected component.
3. **Source tensor trace.** Multi-wire gates conservatively join their
   incident wires. Each connected source factor receives its locally
   renumbered path variables and phase terms. Marginal/Pauli queries over
   factors not referenced by the request use the exact identity trace,
   multiplying by the appropriate integer denominator factor. This is
   valid for arbitrary unitary circuits of the admitted gates and
   computational-basis initial state. Global scalar phase cancels for
   observables; amplitudes retain the original global phase.
4. **Monomial restriction.** If affine substitution maps only to constants
   or positive single variables, apply bit masks directly, using Boolean
   idempotency. More general substitutions retain the bounded prior code.

The implementation does not expand all outcomes. Graph masks remain bounded
by the declared path cap; source factors hold compact copies of terms, so the
original packed payload estimate still describes only the original symbolic
encoding and not process memory. The recursion limit is a limit on recursive
solver calls: the iterative Gauss solver can solve instances that formerly
exhausted it. Nonlinear recursion/branch caps remain fail-closed. A marginal
over multiple factors shares the residual branch budget (not one budget per
factor). The sampler's existing query and bit caps remain unchanged.

## Measurements

`results/quantum-path-discovery/r4-benchmark.json` compares the latest
V1.1 source SHA-256 `956c7098da62cdfd576444a3e7c1fe3e7476fecd7fb2613b017c59d7a55972e2`
against R4 source SHA-256
`c67fa97f9b796ca066b4d7bd144f784556b95029d4ae9b93fa82ddc374397efc`.
Five alternating in-process repetitions include compile, amplitude at zero,
and joint first-eight-zero marginal. All 15 workloads additionally compare
fresh exact marginal and Pauli results: 60 raw numerator/denominator matches.

| 128 wires | V1.1 (ms) | R4 (ms) | Speedup |
|---|---:|---:|---:|
| Product H-T-H | 36.27 | 11.40 | 3.18x |
| Connected cluster | 362.09 | 19.29 | 18.77x |
| Disjoint CCZ triads | 12.35 | 4.73 | 2.61x |
| Permuted long-range cluster | 288.64 | 19.32 | 14.94x |
| Fresh mixed entangled blocks | 6.18 | 4.40 | 1.40x |

The small 12-wire mixed entangled-block control regressed (0.85x speedup).
The old hard mixed-control cap rejection is preserved. Four 64-wire product
shots with seed 42381 produced identical labels and improved from 1.523 to
0.851 s (1.79x); independent factorized samplers can still be faster.
These single-host times are not universal, and concurrent jobs can add noise.

## Verification and reproduction

The focused suite includes all previous independent exact-oracle and
sampling tests plus 288 directly enumerated random quadratic ring sums
(widths 1–12), factor trace and global-phase controls, branch cap tests,
and an iterative-vs-recursive limit check. CLI output is saved in
`results/quantum-path-discovery/r4-cli-example.json`.

```sh
PYTHONPATH=src:<APEDP checkout>:<GTC checkout>/src python -m unittest discover -s tests -p 'test_quantum_path*.py'
PYTHONPATH=src python scripts/quantum_path_r4_benchmark.py HEAD^ results/quantum-path-discovery/r4-benchmark.json
PYTHONPATH=src python scripts/quantum_path_discovery_cli.py results/quantum-path-discovery/v1-cli-input.json
```

The benchmark argument must identify the exact V1.1 source; it checks the
source hash before running. A separate external Aer MPS comparator and
independent APEDP panel are maintained in the cross-repo checkpoint rather
than baking package/environment-specific dependencies into this simulator.
