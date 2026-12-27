# SCIENTIA-X VQC R4.1: exact independent tensor-factor sample cache

The R4 algebraic query solver is unchanged (frozen prior source SHA
c67fa97f9b796ca066b4d7bd144f784556b95029d4ae9b93fa82ddc374397efc).
R4.1 source SHA
407eab5772de803ab4a58c9ba6a315a95dd0830fa9927da8a2ccb07aa740d9ae
changes the conditional sampler only.

For a tensor-product state, the conditional probability of an output bit
given all earlier measured wires depends only on the already measured wires
in its own factor. Maintain one exact parent numerator and one local packed
label per factor per shot, with cache keys (factor, local prefix length,
local label). Iterate the requested global measurement order unchanged.
The ratio passed to exact_bernoulli is mathematically identical to the
global ratio; seeded pseudorandom draws and consumed random bits are
therefore identical, including deterministic zero/one branches. Global
output labels preserve the original wire ordering, even if it interleaves
unrelated factors. The cap counts actual local marginal cache misses, with
no more than query_limit entries. Branch and random-bit limits still apply
to each actual query/trial; no partial sample batch is emitted upon failure.
For connected circuits the single factor retains the previous prefix
semantics, not a new speedup claim.

The following measured compile+sample batch times include initial basis
preparation (nonzero basis), full shuffled output wire order, and equal
shot count/seed, with all labels and random-bit counts identical. Each row
is a single matched in-process run with no import time.

| Circuit | Shots | V1.1 | R4 | R4.1 | V1.1/R4.1 |
|---|---:|---:|---:|---:|---:|
| Product HTH 64 | 4 | 1.245 s | 0.764 s | 0.0110 s | 112.9x |
| Product HTH 128 | 4 | 8.720 s | 2.965 s | 0.0202 s | 431.8x |
| Mixed entangled blocks 64 | 8 | 0.546 s | 0.393 s | 0.00940 s | 58.1x |

These are measured improvements against earlier SCIENTIA implementations
on matched structured cases, not against all classical or quantum
simulators. Cache misses fall from 232→64, 473→128 and 492→137,
respectively. The source factorization is conservative: a connected source
with a product final state may not benefit; no general entangled-state
simulation claim is made. Larger factor sizes and diverse local prefixes
can still increase cost or hit the explicit cap.

The test suite verifies 128 independent exact oracle labels for a mixed
five-wire circuit with three interleaved factors, nonzero input basis,
complex phases and entangling gates. The 128-wire HTH test validates the
cache count at 32 shots. Total focused tests: 13/13, including independent
exact ring controls and prior connected/GHZ sampling tests.

```sh
PYTHONPATH=src:. python scripts/quantum_path_r4_sampling_benchmark.py HEAD~2 HEAD~1 results/quantum-path-discovery/r4.1-sampling.json
PYTHONPATH=src:<APEDP checkout>:<GTC checkout>/src python -m unittest discover -s tests -p 'test_quantum_path*.py'
```

As in R4, the script verifies source hashes of the benchmark revisions.
The separate APEDP audit and external simulator comparison are maintained
in the cross-repo checkpoint.
