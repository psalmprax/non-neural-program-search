# R14 exact sparse rational symbolic synthesis (research snapshot)

Selected, byte-exact SCIENTIA-X symbolic discovery and independent verification components from the verified R15 checkpoint, archive SHA256 `77c3e1b03633705ec6377375f3af6232c2bdad3951c64288d6b4655152bd8870`. `discover.py` and `verify.py` originate in `AXIOM-R15/AXIOM-R14/R14-DISCOVERY/`; `discovery_check.py` and its result originate in `AXIOM-R15/AXIOM-R14/r14-independent/`.

The bounded grammar consists of 140 sparse rational vector-field support templates with two numerator monomials and a single denominator monomial. Exact rational row elimination produces inconsistent-row/forced-pole witnesses or an affine coefficient space; polynomial cross-multiplication determines whether an entire parameter nullspace denotes the same rational function. The independent checker uses separately written determinant rank and cross-convolution calculations. Neither arbitrary physical laws nor quantum advantage are certified.

Run the selected independent check from this directory with `python discovery_check.py` (NumPy and SciPy). This independently tests 12 arbitrary rational coefficient cases, including zero and polynomial degeneracy, 96 unseen rational predictions and 12 contradictory repeated-measurement negatives. `verify.py` exposes independent `equivalent`, `vfield` and certificate-checking functions; its full-panel CLI needs the original experiment fixtures, intentionally not duplicated in this snapshot. No learned model or noisy interval experiment included here; those belong to the separate discovery workstream. Not wired into the production entry point.

Verify source and preserved receipt with `sha256sum -c MANIFEST.sha256`.
