# UMSD-SKEL-MINER-001 results: Phase 0 of the skeleton miner (22 December 2026)

**Registration:** `docs/prereg_umsd_skeleton_miner_001.md` and its amendment 1, both committed and pushed before the
fixtures were drawn. **Run:** once, after the T-BS gate, from commit `60526c4` (run script, miner and canonical form as
committed at `e918f60`). **Outputs:** `results/umsd_skeleton_miner_001/` (`run.json`, the hash-chained `store.jsonl`
with 650 lines, `null_systems.json`, the T-BS JUnit report `tbs_junit.xml`, and the differential fuzz report and log).
Every number below is read from those files.

## Result

| # | outcome | passes when | result | verdict |
|---|---|---|---|---|
| O1 | bit-stability, T-BS1 to T-BS10 on every drawn, planted and control system | 100% | every test case passed; the differential fuzz found 0 divergences in 1,002,000 cases | **pass** |
| O2 | planted recovery | 3 of 3 | 3 of 3 | **pass** |
| O3 | kind-shuffled twins passing the semantic envelope | at most 1 of 10 | 0 of 10 | **pass** |
| O4 | degree-shifted pairs sharing a cluster | at most 1 of 10 | 0 of 10 | **pass** |
| O5 | null margin: share of drawn fixtures sharing a canonical form with another, against the same share among the null systems | fixture rate ≥ 2 × null rate and ≥ null rate + 0.05 | fixture rate 2/48 = 0.042; null rate 86/480 = 0.179 | **fail** |

**The null-margin stop rule fired** (the fixture rate is below 1.5 × the null rate, 0.269, and below the null rate +
0.025, 0.204). As registered, the stop ends Phase 0's iteration; this report is written in full regardless. No other
stop rule fired: no drawn fixture was quarantined before canonicalization (0 of 48), and bit-stability was 100%.

Every forecast in the registration's section 8 came true: O1 passes, O2 3 of 3, O3 0 of 10, O4 0 of 10, and O5 fails
and triggers the stop.

**What it means.** The machinery does what the specification asks. The canonical form is bit-stable under
relabelling, scale, process and thread, and an independent implementation reproduces it byte for byte. The planted
cross-field triples are recovered, lifted, and their declared results transfer exactly. The two kinds of control are
rejected. But on the 48 drawn fixtures, exact skeleton identity (up to variable permutation and one global scale) is
*rarer* than among random systems drawn from the fixtures' own coefficients: the fixture rate is a quarter of the null
rate, not twice it. The only coincidence among the drawn fixtures is the cyclic group of order 3, which appears once as
the first group the finite-model search returns at size 3 and once as the catalog's addition modulo 3. That
coincidence was known before the registration (section 3 there), it spans two fields, so it is `LOW_DIVERSITY` with
rank 0, and a group table equal to itself is not a transfer between fields. Phase 0 as registered gives no evidence that
cross-field structural identities occur among these fixtures at a rate above chance.

## O1: bit-stability

| test | cases passed | failed or skipped |
|---|---|---|
| T-BS1, 10 random relabellings with random order and scale | 87 | 0 |
| T-BS2, variables reversed | 87 | 0 |
| T-BS3, `PYTHONHASHSEED` 0, 1 and 12345 in separate processes (one case over all 87 systems) | 1 | 0 |
| T-BS4, the independent Rust implementation on every system (one case over all 87) | 1 | 0 |
| T-BS4, the registered differential fuzz | A 400,000, B 200,000, C 200,000, D 200,000, E 2,000 cases, every one identical in bytes | 0 divergences |
| T-BS5, scale by 2, 3/7, −5; a different positive scale per polyhedron row | 63 | 0 |
| T-BS6, one coupling ratio changed | 47 | 0 |
| T-BS7, equal bodies under different kind bytes | 1 | 0 |
| T-BS8, idempotence | 87 | 0 |
| T-BS9, orbit by adjacent transpositions (87 systems and 4 kinds of random systems) | 91 | 0 |
| T-BS10, 8 threads | 1 | 0 |

The 87 systems are the 48 drawn fixtures, the 9 planted systems, the 10 control bases and their 10 kind-shuffled and
10 degree-shifted twins. The Rust implementation (psalmprax/axiom-gtc, `rust/skeleton_canon`, commit `33052ba`) was
written by an AI agent started fresh and given only `docs/umsd_skeleton_canonical_form_v1.1.md`; it did not read the
Python reference. That is weaker independence than a different human author, as the specification's section 13 says.
Besides the five registered classes, the fuzz ran a hand-written set G of 53 grammar edge inputs first: all 53 agreed
(37 of them refused by both).

**A divergence found before the run.** The same 53-input probe, run once by hand before the fuzz was frozen, found
the two implementations disagreeing on three batch-mode lines, all at the batch interface of section 7 rather than
in the canonical form: the Python reference accepted uppercase hexadecimal (DIV-001), skipped blank lines without
an output line (DIV-002), and stripped whitespace (DIV-003). Each was recorded with the verdict "Rust right" in
`src/fixtures/umsd_skeleton_divergences_v1.json` (commit `d1982e6`) before the reference was repaired (`d69a800`), as
section 11 orders and as the registration's forecast for O1 anticipated. The three inputs are permanent tests.

## O2: planted recovery

| triple | fields | members' gates | cluster | diversity | support | declared results transferred | rank |
|---|---|---|---|---|---|---|---|
| PL-SIR | chemistry, epidemiology, social | all OK | one, lifted | 3 | 3 | 27 checks (S + I + R and two equilibria, carried to every member) | 9 |
| PL-SN | chemistry, neuroscience, physics | all OK | one, lifted | 3 | 3 | 18 checks (equilibria ±1) | 9/2 |
| PL-PH | ecology, electronics, social | all OK | one, lifted | 3 | 3 | none declared; replay only | 27/4 |

Each member was rebuilt exactly from the canonical form and its σ and λ (replay). The planted systems were written
from one form by construction, so this tests the machinery, not discovery; the rank clause of the recovery definition
holds by construction of the Phase 0 score and is not counted as evidence.

## O3 and O4: the controls

All 10 kind-shuffled twins failed the semantic envelope; all 10 control bases passed it and every system gate, so no
twin could join its base's cluster. None of the 10 degree-shifted pairs shares a canonical form; all 20 systems passed
every system gate.

## O5: the null margin

| set | systems | sharing a canonical form with another in the same set | rate |
|---|---|---|---|
| drawn fixtures | 48 | 2 (the order-3 cyclic group: `ADP-OT-GEN-ALG-GROUP-REF-001-3` and `CAT-OT-1`) | 1/24 = 0.042 |
| null systems | 480 (120 each of VF, IF, PH, OT) | 86 | 43/240 = 0.179 |

The pass mark was a fixture rate of at least 0.358 (twice the null) and at least 0.229 (the null plus 0.05).

## Reported without a pass mark

**Per stratum** (main pool: drawn fixtures and planted systems):

| stratum | systems | quarantined | systems with two or more different declared variable dimensions | envelope |
|---|---|---|---|---|
| ADP | 20 | none | 0 | 3 PASS, 17 undeclared |
| ODB | 6 | `ODB-VF-2` `TRIVIAL_NODES` (3 nodes), `ODB-IF-63` `TRIVIAL_SYMMETRY` (symmetry 1) | 0 (ODEBench declares no dimensions) | 6 undeclared |
| CAT | 22 (including the two fallback invariant families) | `CAT-OT-3` `TRIVIAL_SYMMETRY` (symmetry 1: the left-zero semigroup on 3) | 2 | 4 PASS, 18 undeclared |
| PLANTED | 9 | none | 0 | 6 PASS, 3 undeclared |

The original's "heterogeneous kinds in 8 of 12 per kind" is therefore far from met: populations and concentrations
share one kind, ODEBench declares none, tables have none (miner specification, change M14).

**Clusters among the drawn fixtures:** one, `ADP-OT-GEN-ALG-GROUP-REF-001-3` with `CAT-OT-1` (operation tables, fields
"finite-model search" and "number theory", support 2, 9 nodes, `LOW_DIVERSITY`, rank 0). In the main pool the only
other clusters are the three planted triples.

**Declared results transferred:** 45 exact checks, all in the planted clusters. **Digest collisions:** none.

**Redundant polyhedron rows removed:** 4 rows in 3 drawn fixtures: two nonnegativity rows of `ADP-PH-rxn-35504`, one
of `ADP-PH-rxn-35505`, and `CAT-PH-2`'s B ≥ 0 (implied by A ≥ 0 and the two totals). 94 of the 120 null polyhedra lost
at least one row.

**Null model:** 480 systems, 453 passing every system gate (16 `TRIVIAL_SYMMETRY`, 11 `TRIVIAL_NODES`).

**Wall time:** mining all five pools took 0.64 s; the T-BS tests 1.6 s; the differential fuzz 3,124 s (two cores,
the Python side of class E at n = 7 and 8 dominating its last part).

## Exploratory (computed after the run, not registered)

- The null rate by kind: operation tables 38 of 120, invariant families 32 of 120, vector fields 14 of 120,
  polyhedra 2 of 120. Random tables of size 2 and 3 coincide often, and spans drawn from the fixtures' small
  coefficient pools often reduce to the same basis. Among the drawn fixtures only the operation tables share (2 of 12).
- Restricted to systems that pass every system gate, the drawn share is 2 of 45 and the null share 63 of 453.

## Readings and deviations to note

- **Null polyhedra's right-hand sides** were drawn from the multiset of all drawn polyhedron b values, zeros included;
  the registration's wording ("nonzero coefficients") fits the a-coefficients, which were nonzero. Excluding zero
  right-hand sides would change the null polyhedra, but they contribute 2 of the 86 null coincidences.
- **Polyhedron redundancy** uses a symmetric rule (a row is removed only if the rows that no other row implies already
  imply it), so the result does not depend on row order; it is the reading recorded in the miner.
- **The T-BS tests were widened after the registration and before the run** so that they meet O1's "every drawn,
  planted and control system": T-BS3 had left out the 20 twins, T-BS9 ran only on random systems and now also runs on
  every fixture, and T-BS5 gained a different positive scale per polyhedron row (`e918f60`). Nothing was narrowed.
- **Interpreter:** the run used Python 3.13.18 (the compute service's); the tests and the fuzz used Python 3.12.
- No amendment beyond amendment 1 was made.

## What this does not show

- Planted recovery tests the machinery: the triples were written from one form.
- Exact identity up to permutation and one global scale is a strict group (miner specification, section 11): transfers
  that need a change of units on each variable, or an affine change of coordinates, are invisible to it. Phase 0 says
  nothing about those.
- The fuzz classes follow the fixtures' distributions; coverage of the canonical form is not coverage of the miner.

What follows from the stop (a new, separately registered Phase 0 study with a weaker group or another null model, or
moving on to Phases 1 and 2, whose software is built but not studied) is the owner's decision.
