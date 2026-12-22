# UMSD-SKEL-MINER-001: Phase 0 registration, before any registered fixture is drawn (22 December 2026)

**Specifications:** `docs/umsd_skeleton_miner_v0.1.md` (the miner) and `docs/umsd_skeleton_canonical_form_v1.1.md`
(the canonical form and its independent implementation, T-BS4). **Code fixed here:** `scripts/umsd_skeleton/`
(the catalog and the draw); SHA-256 values in `prereg_umsd_skeleton_miner_001.json`. The miner itself is built after
the draw, from the specifications, as the owner's sequencing orders; every threshold it uses is fixed below.

## 1. Question

Does an exact skeleton miner (canonical form under variable permutation and one global scale, gated by dimensions,
non-triviality, provenance and diversity) recover known cross-field identities, reject the controls built to fool it,
form clusters on real fixtures at a rate clearly above chance, and give bit-identical results under relabelling, scale,
process, thread and an independent implementation?

## 2. Fixtures

**Drawn fixtures (48)**, by the rule in `scripts/umsd_skeleton/draw_001.py`, from three strata the owner chose on 22
December 2026 ("can you do all 3"):

| kind | ADP | ODB | CAT |
|---|---|---|---|
| vector fields (VF) | 4 | 4 | 4 |
| invariant families (IF) | 4 | 4 (shortfall filled from the catalog's fallback entries, in order) | 4 |
| polyhedra (PH) | 6 | none (ODEBench has none) | 6 |
| operation tables (OT) | 6 | none | 6 |

- **ADP**: the repository's adapters fitted to noise-free data from systems drawn from each adapter's own model class,
  coefficients rounded by `Fraction.limit_denominator(100)`: 2 generalized Lotka–Volterra systems from
  `population_dynamics` (seeds from 35101), 1 polynomial field from `dynamics_discovery` (from 35201), 1 mass-action
  network from `reaction_network_discovery` (from 35301); the conservation laws (IF, from 35401) and the
  stoichiometric compatibility classes through (1, …, 1) (PH, from 35501) of further networks fitted the same way;
  and the first model that `umsd.finite_models` returns for each candidate control (semigroup, monoid, group,
  nontrivial group, in file order) at size 2, then 3, exact duplicates skipped (OT). A seed whose system leaves the
  bounded region or is not validated by its adapter is skipped and logged; the next seed is used.
- **ODB**: ODEBench's equations file, `odeformer/odebench/strogatz_equations.py` from github.com/sdascoli/odeformer at
  commit `c9193012ad07a97186290b98d8290d1a177f4609` (MIT licence; SHA-256
  `06bbb9dae2886a82f0a1d4b0cd062d063241bcfed56c01ef2a3a01d863bcf8b4`), downloaded with the owner's permission on 22
  December 2026, read by `ast` and literal values only, never run. Entries in id order whose every right-hand side
  is a polynomial in the state variables once the first constant set is substituted (decimals read exactly);
  the first 4 are the VF fixtures; the first 4 of all such entries with a nonzero space of polynomial first integrals
  of degree ≤ 2 (`umsd.invariants`) give the IF fixtures. Field labels come from a fixed keyword list on each entry's
  description (in the draw code).
- **CAT**: `src/fixtures/umsd_skeleton_catalog_v1.json`, written before this registration and fixed by it.

**Planted transfers (3 triples, 9 systems)**, in the catalog, each written from one form by construction in three
fields' vocabularies (sources name where the shape is standard):
- **PL-SIR**: S′ = −(3/10)SI, I′ = (3/10)SI − (1/10)I, R′ = (1/10)I in epidemiology (Kermack–McKendrick), chemistry
  (autocatalysis with decay) and social science (spread of ideas); declared results: the first integral S + I + R
  and the equilibria (1, 0, 0) and (0, 0, 1).
- **PL-SN**: x′ = x² − 1 in physics (overdamped gradient flow), chemistry (cubic autocatalysis with outflow) and
  neuroscience (quadratic integrate-and-fire); declared equilibria ±1.
- **PL-PH**: {x ≥ 0, y ≥ 0, x ≤ 2, x + 2y ≤ 4} in economics, ecology (diet as a linear program) and electronics.

**Controls**: 10 control bases (two-variable vector fields with different declared dimensions) and their
**kind-shuffled twins** (the variables' dimensions swapped, coefficient dimensions kept); 10 **degree-shifted twins**
(the first term of equation 0 with one exponent raised by one) of the 4 CAT vector fields, PL-SIR-1, PL-SN-1 and the
first 4 control bases.

**Null model** (generated at the run, after the miner exists): 10 random systems per drawn fixture, seeded
35900 + 10·(fixture index) + j: same kind, n, number of equations or generators or rows, and terms per equation or
generator; monomials drawn uniformly among those of total degree up to the fixture's own maximum; coefficients drawn
from the multiset of nonzero coefficients of the drawn fixtures of that kind in canonical form (OT: uniform tables).

## 3. What was seen before this registration

- The ODEBench file was downloaded and hashed, and its top-level structure was read (one list `equations` of 63
  entries; their keys). No equation, constant or description was read. A web search result for the ODEFormer paper
  named some of its systems in figure titles (a Lotka–Volterra system "as on Wikipedia", Duffing, Maxwell–Bloch,
  Lorenz, SEIR, binocular rivalry, language death, Landau).
- The draw code was run on development seeds (99001 upward) for the adapters; registered seeds were not run.
- The six ADP operation tables do not depend on a seed, so they were seen in development: the constant semigroups of
  sizes 2 and 3, the first monoids of sizes 2 and 3, and the groups of orders 2 and 3. The group of order 3 is the
  catalog's addition modulo 3 (CAT-OT-1); the catalog had been written before.
- The catalog, planted triples and controls are authored, so seen by construction.

## 4. Primary outcomes

| # | outcome | passes when |
|---|---|---|
| O1 | bit-stability: T-BS1 to T-BS10 (`docs/umsd_skeleton_miner_v0.1.md`, section 9) on every drawn, planted and control system | 100% |
| O2 | planted recovery: each triple's three members pass every system gate and form one cluster with diversity ≥ 3, support ≥ 2, replay and every declared result transfer exact | 3 of 3 |
| O3 | kind-shuffled twins that pass the semantic envelope (and so cluster with their bases) | at most 1 of 10 |
| O4 | degree-shifted pairs whose two members share a cluster | at most 1 of 10 |
| O5 | null margin: share of the 48 drawn fixtures that share a canonical form with another drawn fixture, against the same share among the 480 null systems | fixture rate ≥ 2 × null rate **and** ≥ null rate + 0.05 |

The rank clause of the miner's recovery definition (no cluster with diversity below 3 or failing a gate ranks above a
planted one) holds by construction of the Phase 0 score, which is 0 for those clusters; O2 does not count it as
evidence.

## 5. Stop rules (stop and report; no tuning)

More than 25% of the 48 drawn fixtures quarantined as `PARSE`, `BUDGET_N`, `BUDGET_TIME` or `BUDGET_PH`; any
bit-stability test below 100% at the registered run; or the null margin under 1.5 × the null rate or under the null
rate + 0.025. A stop ends Phase 0's iteration; the run's full report is still written.

## 6. Reported without a pass mark

Per stratum: systems, quarantines by reason, systems with at least two different declared variable dimensions (the
original's "heterogeneous kinds in 8 of 12" is reported, not required: populations and concentrations share one
kind, ODEBench declares no dimensions, tables have none). Every cluster among the drawn fixtures, with diversity,
support and whether it was lifted. Declared results transferred. Digest collisions. Removed redundant polyhedron rows.
Wall time.

## 7. Budgets

n ≤ 8 (above: `BUDGET_N`); 5 s of wall time per canonicalization; at most 200 clusters (`CAP` beyond, lowest rank
first); at most 100,000 elimination row operations per polyhedron redundancy check; the finite-model draw at most
2,000,000 interpretations per run.

## 8. Forecasts

O1 passes once the two implementations agree (a divergence found before the run is resolved as the canonical-form
specification orders, and recorded); O2 3 of 3; O3 0 of 10; O4 0 of 10. O5 is likely to fail and trigger the stop
rule: exact identities are rare across three unrelated sources, and the null model draws its coefficients from the
fixtures' own, so chance coincidences are not negligible.

## 9. Deviations

Any change after this registration goes in a dated amendment (`docs/prereg_umsd_skeleton_miner_001_amendment.md`)
before the affected run. Numbers computed after the run in ways not fixed here are labelled exploratory and kept out
of the primary analysis.

## 10. How the request was followed

On 22 December 2026 the owner asked to "pull update from stage and work on all these" (three specifications and a
T-BS4 specification), approved the plan "Phase 0 skeleton miner run; holdout and definition engines built, not
studied" unchanged, answered "can you do all 3" for the fixture sources, and "Yes, download it" for ODEBench's
equations file.
