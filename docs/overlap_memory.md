# Partial-overlap external symbolic memory (cycle 2)

The preceding recurrent-panel router required the same set of rows to recur.
OverlapMemory admits individual recurrent input rows on their third
appearance and reuses them across different panels, targets and row orders.
The grammar version, ordered variable schema and bounded integer values form
the cache key. History and stored bytes are bounded. Each query recomputes
packed first-failure witnesses, checks cached rows with immutable scalar
values and computes missing rows with the independent scalar interpreter
only for surviving candidates. Cold fallback retains the existing scalar
verification path. No verdict is cached. Existing memory routes remain
available.

Fresh synthetic stream: 72 nonidentical 16-row panels per seed, 12 repeating
rows in the first half, eight in the second, and independently varying
remaining rows; four target expression families. Results:

| Seed | Partial hits | Timed speedup over compiled cold + scalar verification | Numeric bytes |
|---|---:|---:|---:|
| 919 | 70/72 | 2.96x | 187776 |
| 920 | 70/72 | 3.33x | 187776 |
| 921 | 70/72 | 3.26x | 187776 |

All 216 completed receipts agree with independent full scalar replay outside
the timed portion. Admission/setup and packed checking are included in
measured route time; full extra audits are excluded for all routes. The
metadata, ephemeral arrays and interpreter workspace are additional bytes.
Rows without recurring values receive no amortization; larger grammars and
new schemas may reduce benefit. This is symbolic execution memory, rather
than an external learned model or unrestricted cross-project memory.

Reproduce with src on PYTHONPATH and one BLAS thread:
python scripts/bench_overlap_memory.py
python -m unittest discover -s src -p test_overlap_memory.py
See results/witness_search/overlap_memory.json.
