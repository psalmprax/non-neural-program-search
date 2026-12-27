# AXIOM-IR R2 — falsification of fixed affine chart markers

Scope: actual published Liston DQI 889-wire artifact, not our 900-wire internal
decoder and not an official competition run. Preserve the R1 conditional
24-wire marker as a restricted construction; do not lower or admit it for
actual legal carry inputs.

## Actual legal reachability, independently generated and checked

APEDP's independent direct artifact value-prefix experiment uses the exact
binary SHA256 `3c03fa53dd86be8e2ea3caa5d37597d371bc49426605a57a6ae8d31adc3c2ef3`,
prefix exclusive event 15,160,278, immediately before the first gauge CSWAP.
The source-bound chart is wire 874, with low carry physical 840..851 and high
852..863. APEDP derives 70 syndrome words from explicit nonzero errors at
distinct positions in GF(4096), primitive 2, polynomial modulus 0x1053.
SCIENTIA-X independently reproduces that syndrome formula and checks source
member digest, prefix coordinate, field, legal errors, original zero predicate
and repeated panel equality. The original source archive is read and hashed
only; no generator code executes.

First panel (64 cases, three runtime/MBUC seeds): 40 ordinary nonzero-low
cases; the high-half affine rank is 12 and full 24-bit carry affine rank is
24. Restricting this panel to 16 ordinary weight-34/35 cases preserves high
rank 12; full rank 15 reflects limited sample size.

Fresh held-out high-weight panel (64 cases at weights 34/35, three identical
value-prefix panels and independent native replay by APEDP):

- 64 ordinary nonzero-low carry rows, no zero carry in this panel.
- 40 violate the previously proposed high-MSB-zero marker premise.
- High-half affine rank **12** and combined low/high affine rank **24**.
- A 25-point affine basis (base point and 24 independent differences)
  certifies full combined rank.
- Independent APEDP full original-decoder control on the same error/MBUC
  panel passes all 64 value and phase checks. This is a bounded local
  validation, not a competition confidence score.

## Exact stronger obstruction

For a fixed nonzero binary linear parity L, if L(v) is constant on all
ordinary legal carries then L(v XOR v0)=0 for every observed v. The resulting
span is all 24 coordinates on the fresh high-weight panel. Its orthogonal
complement is zero, contradicting nonzero L. Complementing the parity adds a
constant but leaves differences unchanged.

Consequently, the observed **successful** legal support alone rules out
every nonzero fixed affine parity of the full carry, including any fixed
reserved high bit selected by an arbitrary invertible linear rebasing of
the 24-bit carry. It is not just the original MSB; independent exhaustive
enumeration tests all 4095 nonzero parity masks on the high half (each
polarity rejected). The 24-coordinate rank argument covers all 2^24-1
nonzero masks without enumeration. This is exact falsification based on a
finite witness subset, not statistical acceptance or a claim that the
entire carry domain is reachable.

Nonlinear/context-dependent marker choices, a different consumer
representation, or additional preserved constraints are not excluded by
this result. Rare genuine low-zero/high-nonzero inputs are not ruled out
by these ordinary cases; skipping the chart flag is not established safe.

## Negative source transfer experiment

The separate unhoisted word reference re-derives the confluent geometry,
GF tower arithmetic, single-first e-form, explicit carry reset at node 2,
and first-slot tail fallback threshold 19. A second independently
propagated formal-derivative Wronskian checks e² after each single/double
query. No external code is imported or copied as executable code.

This reconstruction **does not** numerically match the optimized actual
binary carry: first panel 40 model domain failures, 24 mismatches; fresh
high-weight panel 64 mismatches. Treat the direct value-prefix artifact
measurements as authoritative for this empirical scope. Source transfer
might require optimized geometry/hoist/aligned transformations or distinct
source variants. No inferred model reachability or phase equivalence is
admitted. Preserve the failed comparison rather than attributing it to a
specific unverified mechanism.

## Replay and regression

Run `scripts/omega_ir_carry_affine_study.py` with APEDP's hash-bound actual
value-prefix receipt, the licensed public generator archive, and a result
path. The bundled result lists all error cases and observed carry rows,
independent row indices, pivot rows, rank and exhaustive high-mask screen.
The unit tests include exact full/deficient rank panels, serialization
round-trip, mutated rank certificate rejection, field/RS checks, and
re-derivation of the actual high-weight certificate, with old R1 tests
preserved. Neither 888 external nor 889 internal full width is proved.

## Generalized degree-2 feature obstruction

A second exact finite certificate extends the rank argument to squarefree
Boolean monomials of degree 1 and 2. The 12-bit high half has 12 + 66 = 78
nonconstant monomials; the full 24-bit pair has 24 + 276 = 300. If a
quadratic polynomial is constant on observed rows, every coefficient vector
lies in the nullspace of lifted differences. The implementation records a
basis of that nullspace and checks each polynomial on all sample rows.

Across both independent actual prefix panels:
- 104 ordinary nonzero-low legal-word rows, high lifted rank 78/78.
- Restricting to weight >=17 retains 88 rows, also rank 78/78.
- Restricting to weight 34/35 retains 80 rows, rank 76/78: two independent
  quadratic high-half invariants still survive this narrower panel. The
  64-row fresh high-weight panel passed full baseline verification, but the
  16 supplemental high-weight rows have only prefix evidence. We therefore
  do not infer rejection of all fixed quadratic high markers on verified
  high-weight successful inputs alone yet.
- Full 24-bit quadratic lifted rank remains 96/300 across all 104 rows, so
  full carry degree-2 variants are not excluded.

This rules out fixed nonconstant quadratic high-half polynomials as an
invariant over *all tested legal prefix input rows*, while correctly retaining
the high-weight and full-carry limitations. It does not imply impossibility
of nonlinear/context-dependent encodings. The exact combined receipts include
row identities, independent affine basis indices, and surviving polynomial
basis. Four more regressions (23 AXIOM-IR tests total with APEDP companion)
passed.
