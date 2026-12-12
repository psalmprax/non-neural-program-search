# Cross-representation affine alignment development control

Restricted single-variable affine coefficient extraction (checked i64) aligns expanded and factored expressions by exact coefficient comparison. Non-affine expressions, other variables, zero slopes and nonintegral factor ratios abstain; overflow fails explicitly. The normal form a(x+b) is manually specified, not invented. The checker recomputes both coefficient pairs but shares the normaliser, so is not independent formal verification. Algebraic equivalence does not imply bounded-machine equivalence; no automatic replacement.

Mixed training forms 3x+6, 5(x+2), 7x+14 align to a(x+2); the unseen parameter 11 is a designed control. Different offsets yield separate parameters; nonintegral ratios abstain. No general search integration, blind transfer, cost savings or novelty is claimed. Next: independent polynomial semantics, generic representation alignment and executable parameter ports.
