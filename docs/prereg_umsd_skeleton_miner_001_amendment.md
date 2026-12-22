# UMSD-SKEL-MINER-001, amendment 1 (22 December 2026, before the corrected draw and before the Phase 0 run)

## What went wrong

The registered draw code (`scripts/umsd_skeleton/draw_001.py`, SHA-256
`79f2f0aa67e5736a4ae848d0c5dcf1cb778f21f6050f2562ad81938155f2277a`, commit `dc27c3a`) excluded 23 ODEBench entries as
"not polynomial" because their equations write powers as `^`. Python reads `^` as exclusive-or; ODEBench means a
power (its strings follow sympy's convention, where `^` is converted to a power). The registration's text selects the
entries "whose every right-hand side is a polynomial in the state variables", so the code disagreed with the text.
It was found from the draw's own exclusion log (23 exclusions for an unhandled operator, all of them `^`), before any
miner existed.

## What was seen

The first draw was run once and its output kept as `src/fixtures/umsd_skeleton_fixtures_001_superseded.json`
(SHA-256 `bc2d78fa9bddaf533e6c195cd6b62274ef65e4f4a7bd3e1e130e860b96f661c0`). Its ODEBench part was: vector fields
from entries 1, 2, 3 and 8; invariant families from entries 24 and 63, with the catalog's fallback entries CAT-IF-5
and CAT-IF-6 filling the shortfall. Its adapter and catalog parts do not depend on the parser.

## The change

1. The parser reads `^` as a power, exactly as `**` (same checks: a nonnegative integer exponent).
2. Nothing else changes. The draw is rerun once with the corrected code; the corrected file replaces the first as
   `src/fixtures/umsd_skeleton_fixtures_001.json`, and its adapter and catalog records must be identical to the
   first draw's (checked and reported).
3. This rule was fixed before the corrected draw was run: whatever it selects is used.

The superseded file stays in the repository for comparison.

## Outcome of the corrected draw (recorded after it ran)

`src/fixtures/umsd_skeleton_fixtures_001.json`, SHA-256
`6666e997197b281f7089f08d6adfd84482ff766105251aa1e8f2fef23a8177ed`, from the corrected code (SHA-256
`0787b88977c5349c81553394e02beff3e11c2bfcb91ceecda1d6bba7a83453ac`). ODEBench now gives 27 polynomial entries of 63
(34 not polynomial, 2 unreadable); the vector fields come from entries 1, 2, 3 and 5 (entry 5 replaces entry 8); the
invariant families are unchanged (entries 24 and 63, with CAT-IF-5 and CAT-IF-6 as fallbacks). The adapter and catalog
records, the planted triples and every control are byte-identical to the first draw.
