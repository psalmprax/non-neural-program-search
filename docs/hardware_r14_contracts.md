# R14 bounded hardware discovery contracts

## Directed placement costs

For injective placement `m`, an ordered interaction `(a, b, weight)` uses
`weight * int(costs[m[a]][m[b]])`. Repeated interactions retain multiplicity.
The bounded seeded search evaluates a move or exchange using every affected
input interaction exactly once, in its original orientation. In particular,
the interaction between exchanged sites must not be dropped: reversing a
directed physical pair may change its cost. Symmetric distance matrices are
the special case where that shared edge contributes zero delta. Every admitted
strict improvement is recomputed using the full objective. No global optimum
or hardware calibration is implied by the finite search.

## Shared-XOR and total temporary budgets

`compile_rows(width, rows, max_temporaries=512, *, max_total_temporaries=None)`
compiles the GF(2) map into the same straight-line program ABI (`width`, `ops`,
`outputs`, `naive`). The legacy `max_temporaries` is a reuse-search budget, not
a global register limit; `max_temporaries=0` still allows per-output parity
folds. The optional `max_total_temporaries` caps every generated XOR register,
excluding input registers. A zero cap can still express zero and direct
input aliases. If the bounded strategy cannot emit an exact program within the
cap it raises `ValueError`, before emitting the final folds if their count
would exceed the cap. This refusal is not an impossibility certificate; the
compiler is not exhaustive. Omitting the cap preserves the legacy API.

## Verification

The independent Core workflow job installs the pinned Bitwuzla, cvc5 and
Glucose interfaces and Stim. It runs the hardware layout and parity-tree
tests, rank/extraction tests, GF(2) compiler tests, independent arithmetic
verification, bounded minimality and recursive B64 evidence replay. Directed
cost controls compare the entire seed-driven search trajectory to a separate
full-objective evaluator. The geometry check uses distances 3, 5, 7 and 9,
verifies rank/distance and constructs both native detector bases. Optional
external DRAT proof-checker tests still require a separately supplied
`DRAT_TRIM` executable; their absence is not a proof-checking result.

The historical strict 432-task witness-replay gate remains separate in the
Core workflow; the deterministic tie fix does not broaden score equality to
near-equal feature vectors. None of these bounded software checks measures a
real physical device or establishes fault tolerance for arbitrary circuits.
