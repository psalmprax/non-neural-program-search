# Shifted coordinates: development-only negative control

Engine pinned to `207989d27e25f759f0f771e7a1c1a5891e7b665f`. This is a
synthetic review experiment, not a held-out scientific validation.

The fixture rules were specified before sampling outcomes: seed
`2026121629`, 12 cases each of shifted-even, shifted-cubic, ordinary
sparse, perturbed shifted-even, and dense univariate polynomials. Degree
is at most six. No sealed data was read. The candidate infers the center
from the top two coefficients, uses an exact binomial basis change,
and factors the gcd of occupied exponents before lowering to a DAG.

The ordinary comparator is the best available of expanded CSE, fixed
Horner with stride compression, and ordinary exact SymPy factorization.
The repository comparator uses its existing verified `optimize_dag`.
The **strong centered comparator** performs the conventional identical
centering identity through SymPy's rational-polynomial Taylor shift
rather than the candidate's binomial code, then uses matched lowering.
This tests whether the improvement needs a new representation method
rather than merely a known preprocessing step. All compared program costs
are exact SCIENTIA-X verifier results; an expression the current grammar
cannot represent is an abstention, not a correctness failure.

| Comparator | Candidate wins | Ties | Losses | Abstentions |
|---|---:|---:|---:|---:|
| Ordinary expanded/Horner/factorization portfolio | 36 | 11 | 1 | 12 |
| Repository DAG rewrite | 36 | 10 | 2 | 12 |
| Stronger centered SymPy shift | 0 | 48 | 0 | 12 |

The candidate can help on these constructed shifted families, but
matched program cost is indistinguishable from conventional centering.
The two centered arms abstained on all 12 dense cases at the existing
expression-depth bound. No claim of novel mathematics, general
superiority, or production performance follows.

Each row records the synthetic input digest, verified unique arithmetic
operations, metered engine work, and four process-CPU measurements after
one untimed-for-report warm-up. CPU includes candidate generation,
compilation, verification, and the same call environment. Metered engine
work is not total acquisition work and does not include SymPy or candidate
preprocessing. A null result is an abstention; associated CPU samples
are not execution speed. This local run used Python 3.12.16 and SymPy 1.14.0.
No default policy is changed.

```sh
PYTHONPATH=src python scripts/bench_shifted_dag_negative.py
```

[Raw rows](shifted-dag-negative.jsonl)
