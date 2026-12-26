# ArtCog follow-up — actual production grammar and score routing

The synthetic DAG win does not automatically generalize to existing production
scoring. This opt-in adapter uses the same `_training_mse` score arithmetic,
including ordered subtraction, multiplication, fsum, division and invalid
handling. At fewer than 32 rows or candidates it routes to the scalar scorer;
otherwise it uses bounded 64-expression chunks. Unsupported grammar (including
division) routes to scalar. No production default modified.

Two seeds × six existing generated task families × two row sizes, 1,160 actual
canonical grammar expressions each: **27,840 score bit comparisons**, all equal
against `_training_mse`. Existing 10-row task protocol retained; 64-row task
extensions independently generated with same target definitions. Median of
11 paired timings per panel after 3 warmups:

| Rows | Forced live median | Routed median | Routed range | Route |
|---|---:|---:|---:|---|
| 10 | 0.934x | 1.002x | 0.923–1.070x | scalar |
| 64 | 2.093x | 2.144x | 1.931–2.290x | chunked live |

Memory trade-off: confirmation product_plus_one, 64 rows: baseline 38,488 B;
routed 371,072 B traced peak, approximately 9.64x higher. At 10 rows routing
retains scalar-like allocation (36,808 vs 36,848 B). The 32-row threshold was
selected on a separate preliminary size pilot and the reported two-seed study
uses fixed 10/64 row panels. No automatic universal routing or end-to-end
proposer integration is claimed; RAM-sensitive use should select scalar.

13 focused unittest methods passed (5 original, 5 liveness, 3 scorer adapter).
Reproduce `PYTHONPATH=src python -m scientia_x.artcog_proposer_study` and
`PYTHONPATH=src python -m unittest discover -s src -p 'test_artcog*.py'`.
Raw measurements: `docs/artcog_proposer_receipt.json`. Generated task families
and real source grammar, not measured on external scientific datasets.
