# Verified recurrent row memory

23 December 2026. Opt-in bounded symbolic evaluation memory.

A memory entry stores immutable scalar evaluation values for every grammar
word on a panel, keyed by grammar, ordered variable schema and row values.
It is independent of the requested target. The receipt is regenerated for
the current law with an independent packed evaluation of the candidate
witnesses, comparing every witness against the cached scalar result.
Novel panels use the normal verified search. RecurrentPanels waits for the
third appearance before building a cache for a panel; a bounded history
and LRU prevent unbounded residency. The selected row order only affects
elimination work, not the set of verified survivors.

| Three independent seeds | Fixed panel, 48 tasks each | Mixed panels, 72 tasks each |
|---|---:|---:|
| Latency ratio vs compiled cold search + scalar verification | 4.29x / 5.33x / 3.54x | 1.73x / 1.67x / 1.62x |
| Resident cached value bytes | 219,072 each | 422,496 / 406,848 / 422,496 |
| Routed hits | 48/48 after setup | 44/72 each |

The fixed-panel route includes cache construction in measured total time.
The mixed stream includes two repeating panels, 24 one-time panels and
full setup cost. Both routes were independently audited again outside the
timed interval; the cold timed path includes scalar verification and the
warm timed path includes packed replay plus comparison against immutable
scalar values. All routes agree on survivors. The capacity bound applies
to stored numeric arrays, excluding Python metadata, temporary buffers and
compiler cost. These are synthetic recurrent workloads; disjoint panels
and large grammars may erase savings. This is symbolic evaluation memory,
complementary to predictive memory, and not a learned general memory.

Run from repository root with src on PYTHONPATH:
```sh
python scripts/bench_row_memory.py
python scripts/bench_recurrent.py
python -m unittest discover -s src -p test_row_memory.py
```
Results are retained in results/witness_search/.
