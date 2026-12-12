# ODE-X structural quotient discovery — public development 004

## Decision from experiment 003

The amortization hypothesis did not pass any of eight predeclared prefix gates. This study changes the representation, not the threshold or fixtures of 003. Stage 3–7 remain gated. No scientific superiority or novelty claim.

## Mathematical research question

Can repeated obstructions reveal a shared coordinate that permits identifiable subsequent models from observations too sparse to identify a dense model? Given x in Z^3, consider a family y_j = p_j(a dot x), with task-specific rational polynomials of degree at most three and an unknown common primitive integer direction a, each coefficient bounded by two. Signs are normalized. The source and target polynomials are different, but the direction may transfer. In a true ridge family, displacements d with a dot d = 0 leave outputs unchanged. Equal outputs alone do not prove invariance: noninjective functions and accidental collisions can yield the same observation. This is a falsifiable inductive proposal, not a proof of symmetry.

The obstruction mechanism constructs candidate null directions from equal-output input pairs. A canonical displacement must recur in at least two distinct source datasets. Two linearly independent supported displacements are required. Their cross product produces a candidate direction; every supported displacement must annihilate it. All source tasks must then have unique exact cubic fits in that coordinate. Contradictions or rank deficiency cause abstention; there is no promotion on budget exhaustion. Source row permutations are deduplicated and the acquisition record is replayed deterministically. This is linear algebra over a supplied ridge-polynomial meta-grammar, related to established ridge function recovery, dimension reduction and invariant learning. It is not unrestricted coordinate or operator invention.

Unlike quadratic term selection, the executable representation is a composition: x -> a dot x -> p(t). A full cubic in three coordinates has 20 coefficients; the inherited coordinate needs only four new coefficients per target. The coordinate itself has acquisition cost. This is conditional identifiability in a restricted model, not uniqueness in the dense language. In fact, a dense cubic can represent the same function; the advantage under investigation is access under a limited observation budget, not expansion of mathematical expressivity.

## Controls

1. Dense exact cubic fitting (20 monomials).
2. Direct per-task bounded ridge search over every canonical primitive direction, with dense fallback.
3. Successful-expression library: solve each source separately by the same ridge search; vote only on uniquely identified directions, require two source votes; verify against all sources.
4. Joint ridge recovery: intersect feasible directions across all source tasks, require a unique direction and exact full-rank projected fits. This is a stronger conventional alternative that can acquire the same representation from partially identified source models.
5. Obstruction inheritance: repeated collision-based nullspace synthesis, followed by exact source checks.

All inherited arms freeze their coordinate before target fitting, use the same fitting procedure and dense fallback, and are charged acquisition, serialization, replay, solving and separate exact prediction verification. The direct ridge arm abstains on multiple feasible directions unless the dense fallback is unique. The joint control deliberately permits conventional recovery of the identical coordinate; an acquisition-cost advantage alone is insufficient to establish a distinct intelligence mechanism. A conventional invariant/nullspace solver given the same collision witnesses is algebraically equivalent to the proposed recovery step and is not an independent novelty baseline.

## Public evaluation

Three constructed families with different directions, fixed seeds and four source tasks each. Each source supplies five observations, four distinct projected coordinates, and a deliberately generated collision, two repeated independent displacement families. This intervention design is informative and source generation cost is excluded; it is not evidence that arbitrary observational data contain such collisions. Each family has eight ridge targets with 4–7 observations, unrelated dense fallback, insufficient data, regime change and broken invariance controls. Three rotated timing rounds, five arms, 540 task records. Repeated rounds are not independent samples. All target evaluation points are disjoint from training. Source data, not task labels or target outputs, feed acquisition. Report per-task outcomes, selected coordinates, source and fixture hashes, acquisition-inclusive CPU and comparisons with coverage matching; do not describe faster abstention as equivalent work.

## Acceptance and stop conditions

This study is a development demonstration only. Require all three planted coordinates recovered from sparse sources, all 24 distinct ridge targets correctly predicted by the obstruction arm, no training mismatches, abstention on insufficient and broken-invariance controls, and detection of the regime change. Compare against successful and joint recovery. If joint recovery produces identical representations and coverage, report the architectural distinction as unresolved; if an arm fails, preserve that negative result. Do not equate any finite evaluation with proof. A truly new capability would require stronger baselines (including optimized ridge and invariant recovery), independently frozen families with non-linear and higher-dimensional quotient maps, source acquisition/intervention costs, resource measurement, formal representation certificates and independent review. No APEDP-X or Lean governance boundary changes.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_quotient.py' -v
python -m scientia_x.axiom_quotient_benchmark
```

## Measured result — 2026-12-12

Implementation commit 520ee88a4dab754d1ddc2d0b6c08ac131dd6589a; AXIOM-X CI #71 https://github.com/psalmprax/non-neural-program-search/actions/runs/48927249583 passed all six new test methods and the full benchmark. Actual log summary:

| Arm | Matches | Ridge matches | Mismatches | Abstentions | Median acquisition CPU ns | Median total CPU ns |
|---|---:|---:|---:|---:|---:|---:|
| Dense | 9 | 0 | 0 | 99 | 1703 | 16787691 |
| Direct ridge | 63 | 54 | 9 | 36 | 1632 | 32325723 |
| Successful library | 9 | 0 | 0 | 99 | 20149484 | 37484370 |
| Joint ridge | 81 | 72 | 9 | 18 | 20640545 | 30506236 |
| Obstruction | 81 | 72 | 9 | 18 | 1783714 | 11756665 |

Each arm has 108 records repeating 36 distinct tasks three times. No training mismatches. ODE-X recovered all three planted directions, as did joint ridge recovery; the successful library recovered none. All 24 distinct ridge targets matched the obstruction and joint arms. The direct ridge arm matched 18/24; dense and successful-library arms matched 0/24. Negative controls remained mismatches or abstentions as intended in the obstruction arm. The matched-outcome paired median CPU ratio of obstruction to joint ridge was 0.383738 (61.6% lower), but the joint implementation scans all directions independently in each source. A progressively pruned joint search and a conventional collision-nullspace method are required before attributing any advantage to an intrinsically different discovery process. The other arms have different outcome coverage, so their CPU ratios do not support equal-work speed claims.

Decision: a representation-access advantage over the implemented independent successful-expression library is demonstrated on these constructed sparse sources. No representational advantage over joint ridge recovery is demonstrated. The architectural novelty gate remains open. Conventional ridge recovery and invariant learning are established; see https://doi.org/10.1137/18M1168571 and https://proceedings.mlr.press/v336/soleymani26a.html for related work (not direct benchmarks). Keep stages 3–7 gated.
