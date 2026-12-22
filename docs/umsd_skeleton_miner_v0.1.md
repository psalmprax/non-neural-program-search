# UMSD skeleton miner, version 0.1 (Phase 0)

**Status:** specification, written before the Phase 0 registration and before any fixture is drawn (22 December
2026).
**Corrects:** the owner's "Spec 1 — Exact structural-skeleton miner" and "Part A — Phase 0 preregistration and
bit-stability plan" (pasted 22 December 2026). Section 10 lists every change against them.
**Canonical form:** `docs/umsd_skeleton_canonical_form_v1.1.md`. **Registration:**
`docs/prereg_umsd_skeleton_miner_001.md`.

## 1. Purpose

Make "two systems from different fields have the same structure" a mechanical, checkable statement. A **skeleton** is
a system brought to its canonical form under the group the repository already verifies (renaming and permuting
variables, and one global scale); two systems collapse to one skeleton exactly when that group maps one onto the
other. The miner groups systems by skeleton, keeps the groups that span fields and are not trivial, and checks that
what is known about one member carries over to the others.

It certifies structural identity only. It does not claim that two fields are physically interchangeable, and a
cluster of systems that were written from one source by construction is not a discovery.

## 2. Objects

- **System record**: kind (VF, PI, IF, PH, OT), n, the system in the input grammar of the canonical-form
  specification, a **domain label** (the adapter or field it came from), a **source** (the citation, file or seeded
  generator it was taken from), variable names, and where the source gives them, SI dimensions of the variables
  and of every coefficient, and declared results (polynomial first integrals, equilibria).
- **Skeleton**: canonical bytes and their SHA-256. Immutable. Full canonical bytes are kept beside every digest, so a
  digest collision is detected, not silent.
- **Cluster**: one skeleton and its members, with diversity, independent support, and the rank score of section 7.
- **Lift**: the skeleton as an abstract system on x0 … x(n−1), each member's map to it (σ and λ from `explain`), the
  replay check and the result transfers of section 6.

## 3. The gates, in order

Every failure goes to quarantine with a reason code (section 8); nothing is deleted.

1. **Parse and budget.** Invalid input: `PARSE`. n > 8: `BUDGET_N` (pruning above 8 is not covered by the T-BS4
   check). More than 5 s of wall time to canonicalize: `BUDGET_TIME`.
2. **Polyhedra are made irredundant first**: a row implied by the others (exact Fourier–Motzkin check, as
   `src/umsd/polyhedral_equivalence.py` uses) is removed and logged; more than 100,000 elimination row operations
   for one system: `BUDGET_PH`.
3. **Semantic envelope (dimensions).** Where a source declares dimensions for every variable and coefficient, each
   polynomial must be homogeneous: in a vector field, every term of equation i has the dimension of xᵢ divided by
   time; in an invariant or a polyhedron row, all terms (and b) have one dimension. A failure is `ENVELOPE`. Systems
   whose sources declare no dimensions pass as `UNDECLARED` (recorded). The canonicalizer itself ignores dimensions,
   so systems from different fields can share a skeleton; the envelope is what rejects a system whose variables'
   kinds were shuffled into an inhomogeneous one.
4. **Non-triviality**, per system:
   - **nodes** < 4: `TRIVIAL_NODES`. Nodes are: VF n variables + n equations + nonzero terms; PI n + terms; IF n +
     terms of the reduced basis + rows of the basis; PH n + rows; OT n² table cells.
   - **symmetry** > 0.5: `TRIVIAL_SYMMETRY`. Symmetry is the share of the n(n−1)/2 transpositions of variables (of
     carrier elements for OT) that map the canonical system to itself; 0 when n = 1.
5. **Clustering** by canonical bytes. A cluster needs at least 2 members.
6. **Independent support** ≥ 2: the members cite at least two different sources; otherwise `SINGLE_SOURCE` (one
   system copied into several places is not a transfer).
7. **Diversity** ≥ 3 distinct domain labels to be lifted; a cluster with fewer is kept as `LOW_DIVERSITY`, not
   lifted, rank score 0.
8. **Lift, replay and transfer** (section 6): a failure is `REPLAY_FAIL` or `TRANSFER_FAIL`, and the whole cluster
   is rejected, never weakened.
9. **Tautology check**: a lifted skeleton whose canonical body is empty (the zero system, the empty span, no
   constraints) is rejected as `EMPTY`.

## 4. Canonicalization, per kind

As `docs/umsd_skeleton_canonical_form_v1.1.md` defines, with five namespaces (kind bytes 1–5). Vector fields and
single invariants use permutation and one nonzero rational scale; invariant families use permutation and the
reduced row echelon basis of their span (`src/umsd/invariant_families.py`'s `_rref` is the exact elimination used);
polyhedra use permutation, row order and a positive scale per row; operation tables use carrier relabelling.

## 5. Diversity and support

Diversity counts distinct domain labels, not members: four hundred finance systems are diversity 1. Support counts
distinct sources.

## 6. Lift, replay and result transfer

For a cluster with diversity ≥ 3:

- **Replay**: rebuild every member exactly from the canonical system with its σ and λ, and compare with the
  member's own input. Any difference is `REPLAY_FAIL` (it would mean the canonicalizer and `explain` disagree).
- **Result transfer**: every declared result of any member is carried to every other member through the maps and
  checked exactly there: a polynomial first integral I of a vector field F must satisfy ∇I·F = 0 identically (a
  global time scale does not change this), and an equilibrium x* must satisfy F(x*) = 0. A result that fails in any
  member is `TRANSFER_FAIL` and the cluster is rejected. Members with no declared result are replayed only.
- Lifts are stated as canonical systems with exact maps. Restating them in the candidate schema v1.1 waits for a
  dynamical-systems signature, which that schema (one-sorted universal algebra) does not have.

## 7. Rank score

For a lifted cluster: **diversity × support × min(1, nodes / 8)**; 0 for every other cluster. Ties are broken by the
canonical bytes, ascending. Phase 0 has no implication lattice, so the out-degree and in-degree terms of the original
ranking are left to Phase 2, where definitions earn out-degree.

## 8. Quarantine and the store

The store is append-only JSON Lines; each line carries the SHA-256 of the previous line, so any edit breaks the
chain, and a checker walks it. Lines record: each system's ingest (record digest, canonical bytes, digest, σ, λ,
orbit size, nodes, symmetry), each gate decision with its reason code, each cluster and lift, each collision. Reason
codes: `PARSE`, `BUDGET_N`, `BUDGET_TIME`, `BUDGET_PH`, `ENVELOPE`, `TRIVIAL_NODES`, `TRIVIAL_SYMMETRY`,
`SINGLE_SOURCE`, `LOW_DIVERSITY`, `REPLAY_FAIL`, `TRANSFER_FAIL`, `EMPTY`, `CAP` (beyond the 200-cluster cap, lowest
rank first), `COLLISION`.

## 9. Bit-stability tests (permanent CI gates)

The first six block a run.

| ID | Test | Passes when |
|---|---|---|
| T-BS1 | 10 random relabellings of every fixture, each with a random term or row order and a random nonzero scale (positive for PH) | one identical canonical form per fixture |
| T-BS2 | variable order reversed | identical form |
| T-BS3 | separate processes with `PYTHONHASHSEED` 0, 1 and 12345 | identical forms |
| T-BS4 | the independent Rust implementation (axiom-gtc, pinned commit) on every fixture, and the differential set of the canonical-form specification | identical bytes |
| T-BS5 | scale by 2, 3/7 and −5 (VF, PI); by 2 and 3/7 per row (PH) | identical form; for PH, −5 must change it |
| T-BS6 | pairs differing only in one coupling ratio | different forms |
| T-BS7 | equal bodies under different kind bytes | different forms and digests |
| T-BS8 | canonicalize twice | equal to once |
| T-BS9 | n ≤ 4: the orbit generated by adjacent transpositions | the returned form is its smallest |
| T-BS10 | 8 threads on the same fixtures at once | identical forms |

## 10. What changed from the originals

| # | The original said | Version 0.1 says | Why |
|---|---|---|---|
| M1 | Fixtures "drawn from adapter outputs that already exist" | Three strata: the adapters run on seeded systems of their own model classes; ODEBench's published systems; a catalog written by rule before the draw (the owner chose all three on 22 December) | The dynamics, population and reaction-network adapters keep no stored models; they fit floating-point models to data. |
| M2 | Three planted transfers, two of them pairs; "recovered" needs diversity ≥ 3 | Every planted transfer is a triple across three domain labels | A pair has diversity 2 and could never be recovered. |
| M3 | Planted: the polynomial-ring and integer-ring height inequality (Mason–Stothers/ABC) | Replaced by a third system triple; Mason–Stothers/ABC is out of scope | It is an inequality between degrees, radicals and integers: no Phase 0 kind represents it, and neither does the candidate schema v1.1 (equality logic over one sort), so it cannot move to Phase 2's corpus either. |
| M4 | Kind-shuffled pairs must not cluster (≤ 10%) | They are rejected by the semantic envelope's homogeneity check before clustering | A canonicalizer that ignores kinds merges them by design; one that respects kinds could never merge a transfer across fields. |
| M5 | "Reject skeletons whose canonical form is invariant under more than half its automorphism group" | Symmetry = the share of transpositions that are automorphisms; reject above 0.5 | Every form is invariant under its own automorphism group, so the original rule is always true. |
| M6 | "Fewer than 4 nodes" | Nodes defined per kind (section 3) | Undefined in the original. |
| M7 | "Reject any cluster where a single member's structure reproduces every other member under a renaming with no residual" | Reject a cluster whose members all cite one source | Under exact canonicalization every member of every cluster reproduces the others, so the original rule rejects every cluster. |
| M8 | "Top decile by rank score" | No cluster with diversity below 3 or failing a gate ranks above a planted transfer | With a few dozen clusters at most, the top decile holds one to four clusters and cannot hold all three planted ones. |
| M9 | Rank: weighted out-degree over in-degree plus one, times support | Diversity × support × min(1, nodes / 8) | Phase 0 has no implication lattice to give out-degree. |
| M10 | Polyhedra normalized "under positive scaling and facet reordering only" | Also variable permutation; redundant rows removed first | Without permutation, relabelling a polytope's variables changes its form and T-BS1 fails. |
| M11 | Null model "matched to degree and arity"; margin 2× | Coefficients drawn from the fixtures' own normalized coefficients; the margin must also be absolute (registration) | With arbitrary rational coefficients the null cluster rate is about zero and any ratio passes. |
| M12 | Lift "restated as a bounded proposition in the existing signature language" | Canonical system with exact maps; replay and result transfer as checks | The schema v1.1 has no dynamical-systems signature. |
| M13 | Pruning above n = 8 | Quarantined as `BUDGET_N` | Pruning is not covered by T-BS4. |
| M14 | Heterogeneous physical kinds required in at least 8 of 12 systems per kind | Reported per stratum; a stratum that cannot supply them is a registered deviation | Populations and concentrations share one kind; ODEBench declares no dimensions; tables have none. |

## 11. Limits

- Exact identity up to permutation and one global scale is strict: two logistic models with different carrying
  capacities are different skeletons (T-BS6 requires it). Transfers that need a change of units on each variable are
  out of reach of this group.
- Planted transfers are written from known cross-field coincidences, by construction; recovering them tests the
  machinery, not discovery.
- An AI author wrote both the reference and the specification; the independent implementation is by a fresh AI agent
  (`docs/umsd_skeleton_canonical_form_v1.1.md`, section 13).
