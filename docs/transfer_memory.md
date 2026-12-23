# Reusing a search grammar across new schemas

[TransferMemory](../src/scientia_x/transfer_memory.py) compiles the integer
witness grammar into an index of polynomial coefficients. Variable names
become ordered slots. The key binds the grammar version, arity and canonical
packed operands. Each query orders its input columns accordingly and restores
the original order of variable leaves for the receipt. An equivalent
expression shares evaluation with its class and keeps its own witness.

A hit reuses no target, measured value or verdict. The polynomial engine
computes each class's first failing row on the new examples. A second
implementation executes all packed trees and must agree on every first
failure. The result uses the existing receipt and scalar verifier. A byte
limit controls LRU eviction and oversized entries fall back to cold search.
The limit counts compiled arrays and serialized operands. Python bookkeeping,
the existing grammar cache and temporary arrays require additional memory.

## Experiment

Each seed starts with empty structural and row caches. Each of four phases
has 36 fresh panels of 16 rows. The numeric supports are disjoint between
phases. Variable names, column order relative to lexical order, and target
expressions change. Each phase after the first reuses the structural entry
on 36 of 36 tasks, even with no shared rows across phases. The three-input
grammar has 1,956 trees, 262 distinct polynomials and a 23,628-byte entry.
All 432 tasks produced identical survivor sets on all three routes.

| Seed | Cold with scalar verification (ms) | Prior overlap route (ms) | Structural route (ms) | Cold / structural |
| --- | ---: | ---: | ---: | ---: |
| 208 | 290.39 | 298.34 | 96.98 | 2.99× |
| 209 | 294.81 | 317.45 | 118.87 | 2.48× |
| 210 | 290.32 | 287.48 | 109.83 | 2.64× |

The shared CPU compiler is warmed before timing. Timings include structural
compilation, verification by the second engine and all cache operations.
The cold route uses fused CPU-O3 screening and scalar verification. Every
route also gets a full scalar audit outside timing. This comparison measures
two verified pipelines. It does not isolate a speedup of screening alone.

Generalization is limited to the supported integer grammar with at most
three leaves. Changing arity or the canonical grammar requires another
entry. These results establish structural reuse across schemas. General
learned routing across unrelated domains remains open.

Run from the repository root with NumPy and a C compiler.

```sh
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest discover -s src -p test_transfer_memory.py
python scripts/bench_transfer_memory.py
```

[Measured runs](../results/witness_search/transfer_memory.json)
