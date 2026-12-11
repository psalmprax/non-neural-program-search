# Delegated review of UMSD-FROZEN-XDOMAIN-001 v1

**Date:** 11 December 2026  
**Reviewed:** [PR #35](https://github.com/psalmprax/non-neural-program-search/pull/35), head
`cca0d36207396871de650e4f3f0d21d8d63b1876` (fixture file unchanged since `38709ce`)  
**Reviewer:** Claude (Anthropic AI model), in a session that did not take part in writing the fixtures, their tests or
the UMSD modules they exercise.  
**Why an AI:** the repository owner asked Claude to carry out the pending independent human review in place of a
human. **This is not a human review**, and not a review by an external domain expert. The fixture file records that
(`review.human_review: false`, `review.delegated_by_repository_owner: true`), and its test checks it.  
**Disposition:** accepted as a synthetic regression control set, with one required clarification, applied with this
review: POS-001's source state is occupancy of a fixed finite capacity. No polynomial, map, unit, tag, domain bound
or expected status changed.

## 1. The open question: POS-001's `closed_total_pool` tag

The fixture note and the comments on PR #35 asked the reviewer to decide whether POS-001's source state is the
occupancy of a fixed finite-capacity pool, with vacant capacity part of the total, or a conventional population
model whose carrying capacity is not a conserved pool. If the latter, the semantic tags must differ.

**Decision: the source is occupancy of a fixed finite capacity, and the fixture now says so.**

- **Under the occupancy reading every declaration of POS-001 is true.** Take a fixed number of capacity units, such
  as habitat sites or hosts in a closed population. Each unit is occupied or vacant, and vacant units belong to the
  same fixed total. Occupied units fill vacant ones at a rate proportional to occupied times vacant. In percent of
  capacity this is ẋ = r·x·(1 − x/100): the Levins patch-occupancy model without its extinction term, or
  susceptible-infected spread in a closed population. Occupied plus vacant is conserved, so `closed_total_pool`
  holds. x cannot exceed 100 percent, so the domain 0 ≤ x ≤ 100 holds. The declared quantity kind,
  `normalized_occupancy_fraction`, is right. This is the same structure as the target: A + B → 2B in a closed vessel,
  where A + B is conserved and B converts A.
- **Under the conventional Verhulst reading the tag is false.** There, carrying capacity is the equilibrium of
  density-dependent growth set by resources, not an amount of anything: capacity minus population is not a quantity
  that is conserved, and a population above capacity is an admissible state that declines back (in the fixture's
  units, ẋ = −101/100 at x = 101). Such a model would need an open or resource-limited context tag and the domain
  x ≥ 0. The semantic gate (STRUCT-005) and the state-domain gate (STRUCT-009) should then reject the correspondence,
  while the dynamical gate (STRUCT-003) still passes. NEG-SEM-CONTEXT-001 already isolates that case with tags.
- **The fixture's machine-readable semantics already encoded the occupancy reading** (quantity kind, admissible-state
  tags, domain). Only the prose of the fixture note ("a numerical population level expressed in percentage points of
  carrying capacity") and the positive control's interpretation string described the Verhulst reading. Those are
  corrected, and a limitation is added to POS-001 stating where the tag holds and where it does not.

## 2. The rest of the review protocol (section 5 of the fixture note)

| Item | Finding |
|---|---|
| The two verbal interpretations in POS-001 are fair descriptions of the constructed logistic form | Yes, with the occupancy reading above. |
| POS-002's permutation and scale/unit declarations are consistent | Yes. x₁ = 2y₂, x₂ = 3y₁; F(Ay) = AG(y) = (−2y₂, −6y₁). Unit scales 1/2 and 1/3 against 1 and 1 give the SI-scaled map [[0, 1], [1, 0]]. The boxes 0 ≤ x₁ ≤ 2, 0 ≤ x₂ ≤ 3 and 0 ≤ y₁, y₂ ≤ 1 map exactly. As the earlier AI review noted, these are independent first-order decays, not a coupled exchange. |
| The percentage-to-fraction conversion and time units are correct | Yes. One percent is 1/100; seconds on both sides; the SI-scaled map is (1/100)·100·1 = 1. |
| The closed-pool, zero-forcing and normalized-interval assumptions are stated consistently | Yes, once the occupancy reading is stated. Zero forcing means no inflow or outflow of capacity units, which is what closes the pool. |
| The redundant inequality and the tightened domain mean what they are meant to | Yes. y ≤ 2 follows from y ≤ 1, so the target set is [0, 1]. NEG-DOMAIN-001's [0, 9/10] maps to [0, 90], strictly inside [0, 100]; the witness x = 100 (y = 1) lies in the source domain and outside the tightened target. |
| Each expected result follows from the equations, not from implementation internals | Yes, recomputed independently (section 3). |

## 3. Independent recomputation

`scripts/reviews/check_umsd_frozen_xdomain_v1.py` reads the fixture file and checks it with Python's `Fraction`
alone. It imports no UMSD module, so it shares no code with the implementation under review. Its output on the
fixture file as revised by this review (identical in every polynomial, map, unit and bound to head `cca0d36`):

```text
POS-001 residual F(Ay) - A G(y): zero
POS-001 SI-scaled map: [[1]]
POS-001 source domain [0, 100]; image of the target domain [0, 100]
POS-001 vector field at x = 0 and x = 100: 0 and 0 (the interval is invariant)
POS-001 source field at x = 101: -101/100
NEG-DYN-001 residual: 50 y^2 (nonzero: the supplied map must be rejected)
NEG-SEM-KIND-001 quantity kinds: normalized_occupancy_fraction against normalized_reactant_fraction
NEG-SEM-CONTEXT-001 assumption tags: closed_total_pool against open_total_pool
NEG-DOMAIN-001 source domain [0, 100]; image of the tightened target [0, 90]; witness x = 100 in the source, not in the image
POS-002 residuals: zero, zero
POS-002 SI-scaled map: [[0, 1], [1, 0]]
POS-002 source box [0, 2] x [0, 3]; image of the target box [0, 2] x [0, 3]
```

The pull request's own tests (`src/test_umsd_frozen_cross_domain_fixtures.py`) pass locally, 8 of 8, at
`cca0d36` and after this review's changes.

## 4. What this review changed

- `src/fixtures/umsd_frozen_cross_domain_v1.json`: status `SYNTHETIC_CONTROL_PENDING_HUMAN_REVIEW` becomes
  `SYNTHETIC_CONTROL_REVIEWED_BY_AI_AT_OWNER_REQUEST`; a `review` block names this record, the reviewer and the
  reviewed head, and states that no human reviewed the set; POS-001's interpretation names the occupancy reading; one
  limitation is added to POS-001.
- `src/test_umsd_frozen_cross_domain_fixtures.py`: checks the new status, that the record says no human reviewed the
  set, and that this record exists.
- `docs/umsd_frozen_cross_domain_fixtures_v1.md` and `docs/umsd_research_charter.md`: the same status and reading.
- `scripts/reviews/check_umsd_frozen_xdomain_v1.py`: the recomputation above.

## 5. What this review does not do

- It is not a human review. Anyone who needs one for a paper, a claim or an external audit still needs one.
- It does not turn v1 into empirical or transfer evidence. The gate of UMSD-XFER-001, independently sourced and
  reviewed empirical fixtures, is unchanged.
- It does not supersede the earlier adversarial AI review (PR #37), whose arithmetic it agrees with; that review's
  advice to keep the status pending was given before the owner delegated the decision.
- Recommendation, not a condition: in a v2, add a negative control with the conventional Verhulst reading: the same
  vector field, an open or resource-limited context tag and the domain x ≥ 0. STRUCT-003 should pass; STRUCT-005
  and STRUCT-009 should not.
