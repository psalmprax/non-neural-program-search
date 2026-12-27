# AXIOM-IR R2.1: exact degree-three marker obstruction

This is bounded research on the published 889-wire DQI reference, not our
internal 900-wire decoder, and not an official score or a new candidate width.

APEDP generated 512 fresh legal weight-34/35 inputs (eight batches of 64)
and exactly matched the carry rows from its independent native KMB prefix
replay and the official-source runtime. SCIENTIA-X independently regenerates
all sparse error-case lists using the pinned RNG seed, reproduces the eight
error-list SHA256 hashes, validates legal positions, values and counts,
recomputes the rare witness's scalar GF syndrome, verifies the exact binary,
runtime and prefix digests, and recomputes feature ranks and nullspaces.

The prefix contains 15,160,278 events and ends just before first gauge CSWAP.
Observed 511 ordinary nonzero-low carries, zero all-zero carry words, and
one genuine chart-one case (batch 6, lane 41, low=0, high=164, flag=1).
Its complete legal weight-35 error word, 70 syndromes and runtime/MBUC seeds
are pinned in the result. Hence chart-zero-only deletion is directly
contradicted on sampled legal prefix support. This extended panel is a
prefix check, not a full decoder verification; the separate previous 64
high-weight panel had successful full value/phase controls.

For a width n and degree d, take all nonconstant squarefree Boolean
monomials up through d. If a nonconstant polynomial is fixed on ordinary
rows, its coefficients annihilate every feature difference relative to a
base row. Full affine rank excludes every such polynomial, regardless of
the constant value. Exact GF(2) results:

| Coordinates | Degree | Features | Affine rank | Nullspace |
|---|---:|---:|---:|---:|
| High half | 1 | 12 | 12 | 0 |
| High half | 2 | 78 | 78 | 0 |
| High half | 3 | 298 | 298 | 0 |
| Low half | 1 | 12 | 12 | 0 |
| Low half | 2 | 78 | 78 | 0 |
| Low half | 3 | 298 | 298 | 0 |
| Joint carry | 1 | 24 | 24 | 0 |
| Joint carry | 2 | 300 | 300 | 0 |
| Joint carry | 3 | 2324 | 510 | 1814 |

This excludes every fixed nonconstant cubic or lower-degree parity of
either 12-bit half, every fixed degree-two or lower joint carry polynomial,
and no claim of exclusion is made for all joint cubic polynomials. Joint
rank reaches the finite sample bound of 511-1=510, not the feature-space
dimension. The compact result includes the exact 1814-dimensional nullspace
basis, each coefficient vector as a hex bitmap of the documented monomial
order; each constant value is checked on all 511 ordinary rows. These
survivors describe only the finite witness sample, not legal invariants,
and cannot admit a replacement. A further 1814 independent feature
differences would be necessary if full joint cubic rejection is the goal;
no new large runs were performed.

The numerical source-level carry transfer from R2 remains rejected. New
code handles degree-1/2/3 monomials, exact affine proof and arbitrary-input
nullspace reconstruction, mutation checks, and replay using the existing
APEDP receipt. All 25 AXIOM-IR focused tests pass with the APEDP companion.
