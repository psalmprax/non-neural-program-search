# ArtCog follow-up — liveness-aware exact expression evaluation

25 December 2026. Research sidecar; no production routing/default changes.
Replaces the previous experimental DAG evaluation path with column-wise native
Python operators and last-use release. Drops the intern table before execution.
Preserves expression order and signed-zero bits; on missing values or invalid
arithmetic, falls back to original tree evaluation, preserving error precedence.
Supported fragment remains add/sub/mul with variable and constant leaves.

Three seeds, four sharing levels, 21 paired timings after five warmups. In every
panel exact value bits and ranking matched. The held-out 98231 seed gave
1.569x / 1.918x / 2.344x / 2.832x tree-relative throughput (0/25/50/90% sharing).
Across all three seeds, speedup range 1.499x–3.231x. At 50% the new path clears
1.20x for all seeds; at 0% it clears the no-regression gate. Traced allocation
at 50% confirmation: tree 66,008 B; old DAG 247,034 B; new 90,784 B (63.25%
less than old DAG, 37.5% more than the tree). These are synthetic wall-time and
tracemalloc measurements, not process RSS or real-discovery throughput.
Production evaluator source Git blob 9e48199dc458f81e0226b1a9c4084dcc604f0997
verified against current stage; five new and five old focused unittest methods
passed, including 2,400 independent random expression/row comparisons and
40 seeded ranking panels. The actual stage source baseline was not modified.

Reproduce: `PYTHONPATH=src python -m unittest discover -s src -p 'test_artcog*.py'`
and `PYTHONPATH=src python -m scientia_x.artcog_liveness_study`.
Raw measurements are in `docs/artcog_liveness_receipt.json`.
Remaining: broader expression language, real workload/end-to-end time and
memory gate, hosted CI. Do not treat synthetic timing as universal acceleration.
