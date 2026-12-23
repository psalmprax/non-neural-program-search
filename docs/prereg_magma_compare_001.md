# MAGMA-COMPARE-001: our model finder against Mace4 and Vampire (registration, 23 December 2026, before the run)

**Question.** Is this project's finite-model finder (`docs/magma_finder.md`) worth developing further, or do the established tools already do its
work? Asked before any redesign.

**Laws.** 80 laws of order 5 (`results/magma_compare_001/laws.json`). They come from the 10,485 unsealed development laws with no model of size 2 or 3,
less the 9,733 that Vampire proves trivial in 1 s and the 400 already used to develop the finder; drawn at random from the 731 left (seed
20261223). Vampire at 8 s proved none of them trivial. Many may have no finite model at all. No tool's success entered the choice. Sealed and open
laws are excluded, and the script refuses them.

**Tools**, each with 45 s on one core and 3 GB, two at a time on two cores, order rotated from law to law; sizes 2 to 40, one nontrivial model asked:

| | version | settings |
|---|---|---|
| ours | this commit | two quick symmetric rounds, then every table to size 8, then the larger symmetric rounds |
| Mace4 | LADR 2026-8A, commit `62ae6ff` of github.com/AlgorithmicTruth/Prover9 | default |
| Vampire | 5.1.2, commit `ace333a` of github.com/vprover/vampire | its finite-model builder (`-sa fmb`), otherwise default |

The order inside our finder was changed after a trial on four development laws, where a short limit was spent on small sizes. The rivals run
untuned; their experts could do better.

**A success** is a nontrivial table that passes plain evaluation in the script.

**Decision.** With U laws solved by us, and R by the better rival:
- **Go on with our finder** if U ≥ R, or if we solve at least 3 laws that neither rival solves.
- **Otherwise use the better rival**, and keep ours only as a second opinion.

**Reported too:** the sizes found, what only one tool solves, exact sign tests, times.

**Forecast.** Vampire solves the most. We solve at least one law that both rivals miss.

**Seen before.** The four trial laws: all three tools solved three; the 11-element one was found by Vampire in 3 s and by us in 0.2 s, and missed
by Mace4 in 20 s.
