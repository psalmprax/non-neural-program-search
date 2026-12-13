# RDTE V.1 — Pinned prediction protocol (limitation repair)

The opt-in prediction_provenance module binds the model, declared training-unit
IDs, prediction mode, batch size, alpha, replacement budget and shift allowance
to one canonical SHA-256 commitment. A separate calibration commitment binds the
model pin, labeled rows and calibration-unit IDs. evaluate_pinned requires both
externally retained pins and rejects duplicate or overlapping declared sampling
units, altered commitments, and mismatched point/batch protocols. Query receipts
bind the calibration pin, query features and IDs. The underlying point and batch
conformal algorithms and default behavior are unchanged.

Usage order: independently retain pin(freeze_model(...)) before opening
calibration labels; retain pin(freeze_calibration(...)) before the target
evaluation; pass both pins unchanged to evaluate_pinned. IDs must identify
actual sampling units (whole batches for batch mode), not coordinates. Repeated
feature values are allowed. The wrapper does not certify training-data contents,
actual identity or disjointness of underlying units, model fitting history, time
ordering, signer identity, exchangeability or joint-law TV bounds. It cannot
stop an untrusted caller inventing IDs/pins or repeatedly querying the same
holdout. External authenticated append-only records, single-use evaluation
authorization, empirical calibration, OS isolation and independent review remain
required. Do not equate hash consistency with measurement authenticity.

Five regression cases are included in the existing predictive calibration
test file and discovery CI: numerical equivalence, pin tampering, duplicate
and overlapping IDs, batch protocol. No independent coverage or novel
mathematical primitive claim; do not advance RDTE V.2 or RME II on this alone.
