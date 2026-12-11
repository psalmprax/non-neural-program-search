import Mathlib

/-!
# UMSD frozen cross-domain fixture v1: Lean verification kernel

These theorems verify the exact algebraic and set-theoretic obligations encoded
in the synthetic fixture. They do not establish that the caller-supplied
scientific interpretations or metadata are empirically true.
-/

namespace UMSD

/-! ## POS-001: normalized logistic coordinate map -/

def logisticSource (x : ℚ) : ℚ := x - x ^ 2 / 100
def logisticTarget (y : ℚ) : ℚ := y - y ^ 2
def map1 (y : ℚ) : ℚ := 100 * y

theorem pos001_dynamical_identity (y : ℚ) :
    logisticSource (map1 y) = map1 (logisticTarget y) := by
  dsimp [logisticSource, logisticTarget, map1]
  ring

def sourceDomain1 (x : ℚ) : Prop := 0 ≤ x ∧ x ≤ 100
def targetDomain1 (y : ℚ) : Prop := 0 ≤ y ∧ y ≤ 1 ∧ y ≤ 2

theorem pos001_domain_equivalence (y : ℚ) :
    sourceDomain1 (map1 y) ↔ targetDomain1 y := by
  dsimp [sourceDomain1, targetDomain1, map1]
  constructor
  · intro h
    constructor
    · nlinarith [h.1]
    · constructor
      · nlinarith [h.2]
      · nlinarith [h.2]
  · intro h
    constructor
    · nlinarith [h.1]
    · nlinarith [h.2.1]

theorem pos001_si_scaled_map :
    (1 / 100 : ℚ) * 100 * 1 = 1 := by norm_num

/-! ## POS-002: two-state scale-and-permutation conjugacy -/

def map2 (y : ℚ × ℚ) : ℚ × ℚ := (2 * y.2, 3 * y.1)
def sourceVector2 (x : ℚ × ℚ) : ℚ × ℚ := (-x.1, -2 * x.2)
def targetVector2 (y : ℚ × ℚ) : ℚ × ℚ := (-2 * y.1, -y.2)
def inverseMap2 (x : ℚ × ℚ) : ℚ × ℚ := (x.2 / 3, x.1 / 2)

theorem pos002_dynamical_conjugacy (y : ℚ × ℚ) :
    sourceVector2 (map2 y) = map2 (targetVector2 y) := by
  ext <;> simp [map2, sourceVector2, targetVector2] <;> ring

theorem pos002_left_inverse (x : ℚ × ℚ) :
    map2 (inverseMap2 x) = x := by
  ext <;> simp [map2, inverseMap2] <;> ring

theorem pos002_right_inverse (y : ℚ × ℚ) :
    inverseMap2 (map2 y) = y := by
  ext <;> simp [map2, inverseMap2] <;> ring

def sourceDomain2 (x : ℚ × ℚ) : Prop :=
  0 ≤ x.1 ∧ x.1 ≤ 2 ∧ 0 ≤ x.2 ∧ x.2 ≤ 3

def targetDomain2 (y : ℚ × ℚ) : Prop :=
  0 ≤ y.1 ∧ y.1 ≤ 1 ∧ 0 ≤ y.2 ∧ y.2 ≤ 1

theorem pos002_domain_equivalence (y : ℚ × ℚ) :
    sourceDomain2 (map2 y) ↔ targetDomain2 y := by
  rcases y with ⟨y1, y2⟩
  simp only [sourceDomain2, targetDomain2, map2]
  constructor
  · rintro ⟨h1, h2, h3, h4⟩
    constructor <;> [nlinarith; constructor <;> [nlinarith; constructor <;> nlinarith]]
  · rintro ⟨h1, h2, h3, h4⟩
    constructor <;> [nlinarith; constructor <;> [nlinarith; constructor <;> nlinarith]]

/-! ## Negative controls -/

def logisticTargetBad (y : ℚ) : ℚ := y - (3 / 2 : ℚ) * y ^ 2

theorem neg_dyn_001_counterexample :
    logisticSource (map1 1) ≠ map1 (logisticTargetBad 1) := by
  norm_num [logisticSource, logisticTargetBad, map1]

def tightenedTargetDomain (y : ℚ) : Prop := 0 ≤ y ∧ y ≤ (9 / 10 : ℚ)

theorem neg_domain_001_source_witness :
    sourceDomain1 (map1 1) ∧ ¬ tightenedTargetDomain 1 := by
  norm_num [sourceDomain1, map1, tightenedTargetDomain]

/-! ## Semantic declaration checks

These are deliberately checks of declarations, not proofs that the declarations
are scientifically true.
-/

def semanticCompatible
    (sourceKind targetKind : String)
    (sourceAssumptions targetAssumptions : List String) : Bool :=
  (sourceKind == targetKind) && (sourceAssumptions == targetAssumptions)

theorem neg_sem_kind_001_rejected :
    semanticCompatible "normalized_occupancy_fraction"
      "normalized_reactant_fraction" ["closed_total_pool"] ["closed_total_pool"] = false := by
  decide

theorem neg_sem_context_001_rejected :
    semanticCompatible "normalized_occupancy_fraction"
      "normalized_occupancy_fraction" ["closed_total_pool"] ["open_total_pool"] = false := by
  decide

theorem pos001_semantic_declarations_match :
    semanticCompatible "normalized_occupancy_fraction"
      "normalized_occupancy_fraction"
      ["autonomous", "closed_total_pool", "single_state"]
      ["autonomous", "closed_total_pool", "single_state"] = true := by
  decide

/-! ## Fail-closed proof-status aggregation -/

inductive ProofVerdict where
  | verified
  | rejected
  | abstain
  deriving DecidableEq, Repr

def aggregateProofs
    (dynamics semantics domain : Option Bool) : ProofVerdict :=
  match dynamics, semantics, domain with
  | some false, _, _ => .rejected
  | _, some false, _ => .rejected
  | _, _, some false => .rejected
  | some true, some true, some true => .verified
  | _, _, _ => .abstain

theorem fail_closed_missing_domain :
    aggregateProofs (some true) (some true) none = .abstain := by
  rfl

theorem fail_closed_missing_dynamics :
    aggregateProofs none (some true) (some true) = .abstain := by
  rfl

theorem all_proofs_required :
    aggregateProofs (some true) (some true) (some true) = .verified := by
  rfl

theorem any_failed_proof_rejects :
    aggregateProofs (some false) (some true) (some true) = .rejected := by
  rfl

end UMSD
