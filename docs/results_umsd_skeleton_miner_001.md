# UMSD-SKEL-MINER-001 results: Phase 0 of the skeleton miner (22 December 2026)

**Registration:** `docs/prereg_umsd_skeleton_miner_001.md` (commit `dc27c3a`), committed and pushed before any
fixture was drawn, and its amendment 1 (`36ec523`), committed and pushed after a first draw exposed a parser fault
and before the corrected draw (see "Readings and deviations"). **Run:** once, after the T-BS gate, with the run
script, miner and canonical form as committed at `e918f60` (unchanged at `60526c4`, where it ran). **Outputs:**
`results/umsd_skeleton_miner_001/` (`run.json`, the hash-chained `store.jsonl` with 650 lines, `null_systems.json`,
the T-BS JUnit report `tbs_junit.xml`, and the differential fuzz report and log). Every number in the results
sections is read from those files; the exploratory section's numbers come from cells run after the registered run.
An independent review (a fresh AI agent, checking each claim against the files) preceded this version; its findings
are folded in below.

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
and triggers the stop. O2 to O4 depend only on authored systems, and a development run of the script on those
systems had shown the same three results before the registered run (see "Readings and deviations").

**What it means.** The canonical form is bit-stable under relabelling, scale, process and thread, and an independent
implementation reproduces it byte for byte. The miner's gates reject both kinds of control. The planted triples are
recovered and lifted, but their members were byte-identical inputs, so O2 exercised the gates and the lift pipeline
rather than invariance (which T-BS1, T-BS2 and T-BS5 test on every system, and an exploratory re-check below tests on
relabelled planted members). On the 48 drawn fixtures, exact skeleton identity (up to variable permutation and one
global scale) is *rarer* than among random systems drawn from the fixtures' own coefficients: the fixture rate is
0.23 times the null rate, not twice it. The only coincidence among the drawn fixtures is the cyclic group of order 3:
the finite-model search returns it as its first group of size 3, and the catalog holds it as addition modulo 3. It was
known before the registration (section 3 there), it spans two fields, so it is `LOW_DIVERSITY` with rank 0, and a
group table equal to itself is not a transfer between fields. Phase 0 as registered gives no evidence that cross-field
structural identities occur among these fixtures at a rate above chance.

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

The 87 systems are the 48 drawn fixtures, the 9 planted systems, the 10 control bases, their 10 kind-shuffled twins,
and 10 degree-shifted twins (of the four catalog vector fields, PL-SIR-1, PL-SN-1 and four control bases). The Rust
implementation (psalmprax/axiom-gtc, `rust/skeleton_canon`, commit `33052ba`) was written by an AI agent started fresh
and given only `docs/umsd_skeleton_canonical_form_v1.1.md`; that it did not read the Python reference rests on its
declaration. It is weaker independence than a different human author, as the specification's section 13 says.
Besides the five registered classes, the fuzz ran a hand-written set G of 53 grammar edge inputs first: all 53 agreed
(37 refused by both). Each line was compared whole; two refusals agreed whatever their free-text reasons, and a caught
Rust panic would have counted as a divergence.

**T-BS9's oracle, as run, was weaker than section 9 asks.** It generated the permutations by adjacent transpositions
but computed each body with the reference's own permutation code, so it could not catch a fault in how the reference
applies a permutation. After the review it was changed to relabel the input's text itself, as section 9 specifies; the
strengthened test passes on all 87 systems and the random systems (91 cases), and it catches a planted fault in the
reference's permutation of equations (31 failing cases).

**Divergences found before the run.** A probe of 53 grammar edge inputs, run once by hand before the fuzz was frozen,
found the two implementations disagreeing on uppercase hexadecimal (DIV-001). Prompted by the readings that the Rust
author's README states for blank lines and stray carriage returns, a follow-up check of the reference's batch command
found two more, both at the batch interface of section 7 rather than in the canonical form: the reference skipped
blank lines without an output line (DIV-002) and stripped whitespace (DIV-003). All three were recorded with the
verdict "Rust right" in `src/fixtures/umsd_skeleton_divergences_v1.json` (commit `d1982e6`) before the reference was
repaired (`d69a800`), as section 11 orders, and copied into the Rust crate's `DIVERGENCES.md` afterwards. Section 9's
oracles do not cover the batch encoding, so each verdict rests on section 7's text. The three inputs are permanent
tests.

## O2: planted recovery

| triple | fields | members' gates | cluster | diversity | support | declared-result checks | rank |
|---|---|---|---|---|---|---|---|
| PL-SIR | chemistry, epidemiology, social | all OK | one, lifted | 3 | 3 | 27: 18 carried to another member, 9 of a member's own results | 9 |
| PL-SN | chemistry, neuroscience, physics | all OK | one, lifted | 3 | 3 | 18: 12 to another member, 6 own | 9/2 |
| PL-PH | ecology, electronics, social | all OK | one, lifted | 3 | 3 | none declared | 27/4 |

The three members of each triple are byte-identical inputs: one body, with only their fields, sources and variable
names differing. Their clustering therefore follows from determinism, and replay and result transfer ran through
identity maps. Replay as the registered run did it checked one direction only: that each member's σ and λ carry it to
the canonical body. For polyhedra that check cannot fail. The specification's replay (rebuilding each member's own
input from the canonical form) was not what ran (see "Readings and deviations"). The planted systems were written by
construction, so O2 tests the machinery, not discovery; the rank clause of the recovery definition holds by
construction of the Phase 0 score and is not counted as evidence. The economics member of PL-PH (PL-PH-1) carries the
catalog's field label "social"; the triple's diversity is 3 either way.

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

**Declared results transferred:** 45 exact checks, all in the planted clusters: 30 carried a result to another member,
15 checked a member's own results. **Digest collisions:** none.

**Redundant polyhedron rows removed:** 4 rows in 3 drawn fixtures: two nonnegativity rows of `ADP-PH-rxn-35504`, one
of `ADP-PH-rxn-35505`, and `CAT-PH-2`'s B ≥ 0 (implied by A ≥ 0 and the two totals). 94 of the 120 null polyhedra lost
at least one row.

**Null model:** 480 systems, 453 passing every system gate (16 `TRIVIAL_SYMMETRY`, 11 `TRIVIAL_NODES`).

**Wall time:** the run took 0.64 s, of which mining the five pools took 0.57 s; the T-BS tests 1.6 s; the differential
fuzz 3,124 s, of which class E's 2,000 cases took the last 1,122 s (fuzz log).

## Exploratory (computed after the run, not registered)

- **The null rate by kind:** operation tables 38 of 120, invariant families 32 of 120, vector fields 14 of 120,
  polyhedra 2 of 120. The coinciding tables are all of size 2 (38 of the 40 size-2 tables; none of the 70 of size 3 or
  the 10 of size 4). Spans drawn from the fixtures' small coefficient pools often reduce to the same basis. Among the
  drawn fixtures only the operation tables share (2 of 12).
- **Restricted to systems that pass every system gate,** the drawn share is 2 of 45 and the null share 63 of 453.
- **Replay in both directions.** After the review the miner also rebuilds each member's input from the canonical form
  and compares it with the member (term order free; a span's basis free; row order and positive row scale free).
  Re-mining the registered main pool with it gives the same four clusters and statuses (the three triples lifted, the
  order-3 group pair `LOW_DIVERSITY`); counting only checks carried to another member, the triples transfer 18, 12 and
  0 results.
- **Planted members relabelled.** With PL-SIR-2 scaled by −2/7, PL-SIR-3 relabelled by the permutation that swaps its
  first and third variables and scaled by 2, PL-SN-2 and PL-SN-3 scaled, and PL-PH-2 and PL-PH-3 with their variables
  swapped and rows scaled, each relabelled together with its declared dimensions and results, all three triples are
  again recovered and lifted, transferring results through the non-identity maps (18, 12, 0). In a first attempt the
  dimension declarations of PL-SIR-3 were left unrelabelled; the envelope then refused it (`ENVELOPE`), which is what
  the envelope is for.

## Readings and deviations to note

- **The first draw.** The registration was pushed, then the draw ran; its exclusion log showed ODEBench powers written
  as `^` read as exclusive-or. Before amendment 1 was committed, a summary of that first draw's fixtures had printed the
  eight adapter vector-field and invariant-family bodies; amendment 1's "What was seen" names only the ODEBench part.
  The adapter records are byte-identical between the two draws, and the amendment changed only the ODEBench parser. In
  the corrected draw, ODEBench entry 5 replaced entry 8 among the vector fields. The first draw is kept as
  `src/fixtures/umsd_skeleton_fixtures_001_superseded.json`.
- **A development run of the script came first.** Before the registered run, `run_001.py` (the same code, by SHA-256)
  was tested once on development fixtures made only of the authored parts: the catalog's 22 records, the planted systems
  and the controls, byte-identical to the registered ones. It showed O2 3 of 3, O3 0 of 10, O4 0 of 10, and on the
  catalog alone a fixture sharing rate of 0 of 22 against 23 of 220 null systems. So O2 to O4 were known before the
  registered run. No code changed between the two runs.
- **Replay direction.** The registered run's replay checked that each member maps to the canonical body (for
  polyhedra a check that cannot fail); the specification's section 6 asks for the member to be rebuilt from the
  canonical form and compared with its own input. The miner now does both (exploratory section); the registered
  outcomes are unchanged by it.
- **O5's wording differs between the registration files:** the Markdown says "share a canonical form", which is what
  ran; the JSON says "fixture cluster rate". Under the cluster reading the null rate is 63 of 480 (0.131; pass marks
  0.263 and 0.181, stop marks 0.197 and 0.156) and the fixture rate 2 of 48: O5 still fails and the stop still fires.
- **The null model matches each fixture's canonical form,** not the fixture as given: terms per generator of an
  invariant family after reduction to its echelon basis, and polyhedron rows after redundant rows are removed
  (`ADP-PH-rxn-35504` 10 → 8, `ADP-PH-rxn-35505` 10 → 9, `CAT-PH-2` 7 → 6). Null polyhedra's right-hand sides were drawn
  from the multiset of all drawn polyhedron b values, zeros included; the registration's "nonzero coefficients" fits
  the a-coefficients, which were nonzero. Null polyhedra contribute 2 of the 86 null coincidences.
- **Polyhedron redundancy** uses a symmetric rule, so the result does not depend on row order: a row is essential if
  the other rows together do not imply it, and a non-essential row is removed only if the essential rows together
  imply it.
- **The T-BS tests were widened after the registration and before the run** so that they meet O1's "every drawn,
  planted and control system": T-BS3 had left out the 20 twins, T-BS9 ran only on random systems and then also ran on
  every fixture, and T-BS5 gained a different positive scale per polyhedron row (`e918f60`). Nothing was narrowed.
  T-BS9's oracle was strengthened after the run (O1 section).
- **Interpreter:** the run used Python 3.13.18, as `run.json` records.
- No amendment beyond amendment 1 was made.

## What this does not show

- Planted recovery tests the machinery: the triples were written from one body.
- Exact identity up to permutation and one global scale is a strict group (miner specification, section 11): transfers
  that need a change of units on each variable, or an affine change of coordinates, are invisible to it. Phase 0 says
  nothing about those.
- **The fuzz classes approximate the fixtures for vector fields but under-cover invariant families and polyhedra:**
  class A draws families of degree at most 2 with at most 4 terms per generator, against a degree-4 family
  (`CAT-IF-4`) and a 10-term generator (`ODB-IF-63`) among the fixtures, and polyhedra of at most 6 rows with small
  entries, against 10-row polytopes and a coefficient of 100. The harness's docstring says class A matches the
  fixtures' sizes; for these two kinds it does not. The 87 real systems were compared directly by T-BS4's fixture test.
- **Other limits of the fuzz:** inputs are encoded with the reference's own `encode` (a fixed header and the body, so
  the generator is not wholly part of neither implementation); the reference's standard-input loop, where DIV-002
  lived, is not fuzzed; 653 of the first 5,000 class-D inputs are textually unchanged from their class-A base; and the
  cap of n = 5 for invariant families gives that size double weight.
- Coverage of the canonical form is not coverage of the miner.

What follows from the stop (a new, separately registered Phase 0 study with a weaker group or another null model, or
moving on to Phases 1 and 2, whose software is built but not studied) is the owner's decision.
