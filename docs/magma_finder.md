# Finite models beyond size 6 (22 December 2026)

`src/magma_finder.py` and `src/symsearch/` (C) look for finite models of laws of one binary operation, and for countermodels of implications
between them. They answer the two weaknesses that UMSD-HOLDOUT-001 showed: nothing above size 6 was searched, and the Z3 step missed a
countermodel of size 4 because its limit was in seconds.

- **`sat_search`: every table of one size.** Cells and subterms are one-hot, decided by Z3's finite-domain solver, with least-number symmetry
  breaking.
- **`symmetric_search`: every table of one size with an assumed automorphism.** With one n-cycle only n cells are free, not n². Linear models
  over a field of n elements have an automorphism that fixes 0 and moves the rest in one cycle, so they are included. Where a law forces
  rows or columns of a finite model to be permutations, that is used.
- **`find`** goes through sizes without being told one. **All budgets are counts of steps, not seconds**, so an answer does not depend on how
  busy the machine is.
- **`certify`** has plain Lean 4 check a table with its kernel alone. The table is one number, which makes size 40 take half a minute; the older
  certificate failed at 26.

"NONE" is the solver's word (no proof is kept), and "EXHAUSTED" speaks only of tables with that one automorphism.

## Development results (exploratory, not registered)

Laws and outcomes are from the Equational Theories Project; rows are in `results/magma_finder_dev/`.

**40 fresh hard false implications** from the development side (no countermodel up to size 3, 31 premises):

| | old levels 2 and 3 | new `sat_search`, sizes 4 to 8 |
|---|---|---|
| refuted | 36 | 40 |
| time in all, one process each | 586 s | 84 s |
| time on the 36 that both refute | 232 s | 14 s |

The four that only the new search refutes have countermodels of size 5, 8, 8 and 8, each accepted by Lean.

**The misses of UMSD-HOLDOUT-001.** Four of its ten survivors do not involve a sealed law or its mirror image and had no countermodel up to
size 6. The new search refutes all four, at sizes 7, 7, 7 and 9, each accepted by Lean. This is after the fact and changes nothing in that
study's result.

**400 random laws of order 5** with no model of size 2 or 3, structured search alone, sizes to 30, two rounds: models for 18 laws, of
sizes 4 (6 laws), 5 (8), 9 (1), 11 (2) and 17 (1). Most of the others probably have no nontrivial model at all, so 18 of 400 is not a success rate.

## The registered test

The blind test on five known hard models, registered on 22 December 2026: [registration](prereg_magma_finder_001.md), [results](results_magma_finder_001.md). It failed: four of five.
