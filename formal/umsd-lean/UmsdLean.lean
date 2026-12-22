import Mathlib
import UmsdLean.FixtureGenerated
import UmsdLean.GeneratedCandidates
import UmsdLean.GenReferenceChecks
import UmsdLean.GeneratedFiniteChecks
import UmsdLean.GeneratedPosthocSquareCandidate
import UmsdLean.GeneratedPosthocSquareChecks
import UmsdLean.GeneratedHidden001Candidate
import UmsdLean.GeneratedHidden001FiniteModel
import UmsdLean.GeneratedHidden001GroupCandidate
import UmsdLean.GeneratedHidden001GroupFiniteModel
import UmsdLean.GeneratedHidden001RightInverseProof
import UmsdLean.GeneratedHidden001RightIdentityProof
import UmsdLean.GeneratedHidden001AblateAssociativityCandidate
import UmsdLean.GeneratedHidden001AblateAssociativityCountermodel
import UmsdLean.GeneratedHidden001AblateLeftIdentityCandidate
import UmsdLean.GeneratedHidden001AblateLeftIdentityCountermodel
import UmsdLean.GeneratedHidden001AblateLeftInverseCandidate
import UmsdLean.GeneratedHidden001AblateLeftInverseCountermodel
import UmsdLean.GeneratedDevDefinitionsCandidate
import UmsdLean.GeneratedDevDefinitions
import UmsdLean.GeneratedHoldoutSquareChecks

/-!
# UMSD frozen cross-domain fixture v1: Lean verification kernel.

All numeric theorem inputs below are imported from the generated fixture module,
which CI regenerates from the canonical JSON fixture. An edit to a coefficient,
map, unit scale, bound, semantic declaration, expected status or fixture byte
changes the generated theorem inputs (or makes generation fail).

The proofs verify consequences of the supplied mathematical declarations.
They do not prove the scientific truth of the interpretation or establish
empirical cross-domain transfer.
-/

namespace UMSD

open Generated

/-! ## Typed semantic metadata declarations -/

/-- Typed metadata used to compare the scientific meaning and admissible context of two models. -/
structure SemanticContext where
  /-- Quantity-kind identifiers for the state variables. -/
  kinds : List String
  /-- Seven-component SI base-dimension exponent vectors for the state variables. -/
  dimensions : List (List ℚ)
  /-- Label for the model's time unit. -/
  timeUnit : String
  /-- Exact conversion factor from the model's time unit to SI seconds. -/
  timeScale : ℚ
  /-- Declared assumptions that constrain the model interpretation. -/
  assumptions : List String
  /-- Declared algebraic or physical constraints on the model. -/
  constraints : List String
  /-- Declared external forcing conditions. -/
  forcing : List String
  /-- Declared parameter-context tags. -/
  parameters : List String
  /-- Tags describing admissible states. -/
  admissible : List String
  /-- Tags describing boundary and initial-condition context. -/
  boundaries : List String
  deriving DecidableEq, BEq, Repr

/-- Semantic context extracted from the POS-001 source model. -/
def pos001SourceContext : SemanticContext := {
  kinds := Generated.pos001SourceKinds
  dimensions := Generated.pos001SourceDimensions
  timeUnit := Generated.pos001SourceTimeUnit
  timeScale := Generated.pos001SourceTimeScale
  assumptions := Generated.pos001SourceAssumptions
  constraints := Generated.pos001SourceConstraints
  forcing := Generated.pos001SourceForcing
  parameters := Generated.pos001SourceParameters
  admissible := Generated.pos001SourceAdmissible
  boundaries := Generated.pos001SourceBoundaries
}

/-- Semantic context extracted from the POS-001 target model. -/
def pos001TargetContext : SemanticContext := {
  kinds := Generated.pos001TargetKinds
  dimensions := Generated.pos001TargetDimensions
  timeUnit := Generated.pos001TargetTimeUnit
  timeScale := Generated.pos001TargetTimeScale
  assumptions := Generated.pos001TargetAssumptions
  constraints := Generated.pos001TargetConstraints
  forcing := Generated.pos001TargetForcing
  parameters := Generated.pos001TargetParameters
  admissible := Generated.pos001TargetAdmissible
  boundaries := Generated.pos001TargetBoundaries
}

/-- Semantic context extracted from the POS-002 source model. -/
def pos002SourceContext : SemanticContext := {
  kinds := Generated.pos002SourceKinds
  dimensions := Generated.pos002SourceDimensions
  timeUnit := Generated.pos002SourceTimeUnit
  timeScale := Generated.pos002SourceTimeScale
  assumptions := Generated.pos002SourceAssumptions
  constraints := Generated.pos002SourceConstraints
  forcing := Generated.pos002SourceForcing
  parameters := Generated.pos002SourceParameters
  admissible := Generated.pos002SourceAdmissible
  boundaries := Generated.pos002SourceBoundaries
}

/-- Semantic context extracted from the POS-002 target model. -/
def pos002TargetContext : SemanticContext := {
  kinds := Generated.pos002TargetKinds
  dimensions := Generated.pos002TargetDimensions
  timeUnit := Generated.pos002TargetTimeUnit
  timeScale := Generated.pos002TargetTimeScale
  assumptions := Generated.pos002TargetAssumptions
  constraints := Generated.pos002TargetConstraints
  forcing := Generated.pos002TargetForcing
  parameters := Generated.pos002TargetParameters
  admissible := Generated.pos002TargetAdmissible
  boundaries := Generated.pos002TargetBoundaries
}

theorem pos001_semantic_declarations_match :
    pos001SourceContext = pos001TargetContext := by
  decide

theorem pos002_semantic_declarations_match :
    pos002SourceContext = pos002TargetContext := by
  decide

/-- POS-001 negative-control context with a deliberately altered quantity kind. -/
def negativeKindContext : SemanticContext :=
  { pos001SourceContext with kinds := [Generated.negativeSemanticKindTarget] }

/-- POS-001 negative-control context with a deliberately altered assumption set. -/
def negativeAssumptionContext : SemanticContext :=
  { pos001SourceContext with assumptions := Generated.negativeSemanticContextTargetAssumptions }

theorem neg_sem_kind_001_rejected :
    negativeKindContext ≠ pos001SourceContext := by
  decide

theorem neg_sem_context_001_rejected :
    negativeAssumptionContext ≠ pos001SourceContext := by
  decide

/-! ## POS-001: normalized logistic coordinate map -/

/-- One-dimensional source logistic vector field from the frozen POS-001 fixture. -/
def logisticSource (x : ℚ) : ℚ :=
  Generated.pos001SourceLinear * x + Generated.pos001SourceQuadratic * x ^ 2

/-- One-dimensional target logistic vector field from the frozen POS-001 fixture. -/
def logisticTarget (y : ℚ) : ℚ :=
  Generated.pos001TargetLinear * y + Generated.pos001TargetQuadratic * y ^ 2

/-- Supplied exact rational coordinate map from the POS-001 target coordinate to the source coordinate. -/
def map1 (y : ℚ) : ℚ := Generated.pos001Map * y

theorem pos001_dynamical_identity (y : ℚ) :
    logisticSource (map1 y) = map1 (logisticTarget y) := by
  dsimp [logisticSource, logisticTarget, map1,
    Generated.pos001SourceLinear, Generated.pos001SourceQuadratic,
    Generated.pos001TargetLinear, Generated.pos001TargetQuadratic,
    Generated.pos001Map]
  ring

/-- Closed source-state interval declared by the POS-001 fixture. -/
def sourceDomain1 (x : ℚ) : Prop :=
  Generated.pos001SourceLower ≤ x ∧ x ≤ Generated.pos001SourceUpper

/-- Target-state interval declared by the POS-001 fixture, including its redundant bound. -/
def targetDomain1 (y : ℚ) : Prop :=
  Generated.pos001TargetLower ≤ y ∧
  y ≤ Generated.pos001TargetUpper ∧
  y ≤ Generated.pos001TargetRedundantUpper

theorem pos001_domain_equivalence (y : ℚ) :
    sourceDomain1 (map1 y) ↔ targetDomain1 y := by
  dsimp [sourceDomain1, targetDomain1, map1,
    Generated.pos001SourceLower, Generated.pos001SourceUpper,
    Generated.pos001TargetLower, Generated.pos001TargetUpper,
    Generated.pos001TargetRedundantUpper, Generated.pos001Map]
  constructor
  · rintro ⟨hlo, hhi⟩
    refine ⟨?_, ?_, ?_⟩ <;> nlinarith
  · rintro ⟨hlo, hhi, _hredundant⟩
    constructor <;> nlinarith

/-- POS-001 coordinate map after exact conversion to SI-scaled coordinates. -/
def pos001SiScaledMap : List (List ℚ) :=
  [[Generated.pos001SourceUnitScale * Generated.pos001Map /
    Generated.pos001TargetUnitScale]]

theorem pos001_si_scaled_map :
    pos001SiScaledMap = Generated.pos001ExpectedSiMap := by
  norm_num [pos001SiScaledMap,
    Generated.pos001SourceUnitScale, Generated.pos001Map,
    Generated.pos001TargetUnitScale, Generated.pos001ExpectedSiMap]

/-! ## POS-002: two-state exact scale/permutation conjugacy -/

/-- Supplied two-dimensional rational scale/permutation map for POS-002. -/
def map2 (y : ℚ × ℚ) : ℚ × ℚ :=
  (Generated.pos002Map11 * y.1 + Generated.pos002Map12 * y.2,
   Generated.pos002Map21 * y.1 + Generated.pos002Map22 * y.2)

/-- Exact rational inverse map supplied by the POS-002 fixture. -/
def inverseMap2 (x : ℚ × ℚ) : ℚ × ℚ :=
  (Generated.pos002Inverse11 * x.1 + Generated.pos002Inverse12 * x.2,
   Generated.pos002Inverse21 * x.1 + Generated.pos002Inverse22 * x.2)

/-- Complete source vector field for the POS-002 two-state control. -/
def sourceVector2 (x : ℚ × ℚ) : ℚ × ℚ :=
  (Generated.pos002SourceMatrix11 * x.1 + Generated.pos002SourceMatrix12 * x.2,
   Generated.pos002SourceMatrix21 * x.1 + Generated.pos002SourceMatrix22 * x.2)

/-- Complete target vector field for the POS-002 two-state control. -/
def targetVector2 (y : ℚ × ℚ) : ℚ × ℚ :=
  (Generated.pos002TargetMatrix11 * y.1 + Generated.pos002TargetMatrix12 * y.2,
   Generated.pos002TargetMatrix21 * y.1 + Generated.pos002TargetMatrix22 * y.2)

theorem pos002_dynamical_conjugacy (y : ℚ × ℚ) :
    sourceVector2 (map2 y) = map2 (targetVector2 y) := by
  ext <;> simp [map2, sourceVector2, targetVector2,
    Generated.pos002Map11, Generated.pos002Map12,
    Generated.pos002Map21, Generated.pos002Map22,
    Generated.pos002SourceMatrix11, Generated.pos002SourceMatrix12,
    Generated.pos002SourceMatrix21, Generated.pos002SourceMatrix22,
    Generated.pos002TargetMatrix11, Generated.pos002TargetMatrix12,
    Generated.pos002TargetMatrix21, Generated.pos002TargetMatrix22] <;> ring

theorem pos002_left_inverse (x : ℚ × ℚ) :
    map2 (inverseMap2 x) = x := by
  ext <;> simp [map2, inverseMap2,
    Generated.pos002Map11, Generated.pos002Map12,
    Generated.pos002Map21, Generated.pos002Map22,
    Generated.pos002Inverse11, Generated.pos002Inverse12,
    Generated.pos002Inverse21, Generated.pos002Inverse22] <;> ring

theorem pos002_right_inverse (y : ℚ × ℚ) :
    inverseMap2 (map2 y) = y := by
  ext <;> simp [map2, inverseMap2,
    Generated.pos002Map11, Generated.pos002Map12,
    Generated.pos002Map21, Generated.pos002Map22,
    Generated.pos002Inverse11, Generated.pos002Inverse12,
    Generated.pos002Inverse21, Generated.pos002Inverse22] <;> ring

/-- Rectangular source-state domain declared by the POS-002 fixture. -/
def sourceDomain2 (x : ℚ × ℚ) : Prop :=
  Generated.pos002SourceLower1 ≤ x.1 ∧ x.1 ≤ Generated.pos002SourceUpper1 ∧
  Generated.pos002SourceLower2 ≤ x.2 ∧ x.2 ≤ Generated.pos002SourceUpper2

/-- Rectangular target-state domain declared by the POS-002 fixture. -/
def targetDomain2 (y : ℚ × ℚ) : Prop :=
  Generated.pos002TargetLower1 ≤ y.1 ∧ y.1 ≤ Generated.pos002TargetUpper1 ∧
  Generated.pos002TargetLower2 ≤ y.2 ∧ y.2 ≤ Generated.pos002TargetUpper2

theorem pos002_domain_equivalence (y : ℚ × ℚ) :
    sourceDomain2 (map2 y) ↔ targetDomain2 y := by
  rcases y with ⟨y1, y2⟩
  dsimp [sourceDomain2, targetDomain2, map2,
    Generated.pos002Map11, Generated.pos002Map12,
    Generated.pos002Map21, Generated.pos002Map22,
    Generated.pos002SourceLower1, Generated.pos002SourceUpper1,
    Generated.pos002SourceLower2, Generated.pos002SourceUpper2,
    Generated.pos002TargetLower1, Generated.pos002TargetUpper1,
    Generated.pos002TargetLower2, Generated.pos002TargetUpper2]
  constructor
  · rintro ⟨h1, h2, h3, h4⟩
    refine ⟨?_, ?_, ?_, ?_⟩ <;> nlinarith
  · rintro ⟨h1, h2, h3, h4⟩
    refine ⟨?_, ?_, ?_, ?_⟩ <;> nlinarith

/-- POS-002 coordinate map after exact conversion to SI-scaled coordinates. -/
def pos002SiScaledMap : List (List ℚ) :=
  [
    [Generated.pos002SourceUnitScale1 * Generated.pos002Map11 /
       Generated.pos002TargetUnitScale1,
     Generated.pos002SourceUnitScale1 * Generated.pos002Map12 /
       Generated.pos002TargetUnitScale2],
    [Generated.pos002SourceUnitScale2 * Generated.pos002Map21 /
       Generated.pos002TargetUnitScale1,
     Generated.pos002SourceUnitScale2 * Generated.pos002Map22 /
       Generated.pos002TargetUnitScale2]
  ]

theorem pos002_si_scaled_map :
    pos002SiScaledMap = Generated.pos002ExpectedSiMap := by
  norm_num [pos002SiScaledMap,
    Generated.pos002SourceUnitScale1, Generated.pos002SourceUnitScale2,
    Generated.pos002TargetUnitScale1, Generated.pos002TargetUnitScale2,
    Generated.pos002Map11, Generated.pos002Map12,
    Generated.pos002Map21, Generated.pos002Map22,
    Generated.pos002ExpectedSiMap]

/-! ## Negative controls: exact counterexamples -/

/-- Altered POS-001 target vector field used by the dynamical negative control. -/
def logisticTargetBad (y : ℚ) : ℚ :=
  Generated.pos001NegativeTargetLinear * y +
    Generated.pos001NegativeTargetQuadratic * y ^ 2

theorem neg_dyn_001_counterexample :
    logisticSource (map1 1) ≠ map1 (logisticTargetBad 1) := by
  norm_num [logisticSource, logisticTargetBad, map1,
    Generated.pos001SourceLinear, Generated.pos001SourceQuadratic,
    Generated.pos001NegativeTargetLinear, Generated.pos001NegativeTargetQuadratic,
    Generated.pos001Map]

/-- Deliberately tightened POS-001 target interval used by the domain negative control. -/
def tightenedTargetDomain (y : ℚ) : Prop :=
  Generated.negDomainTargetLower ≤ y ∧ y ≤ Generated.negDomainTargetUpper

theorem neg_domain_001_source_witness :
    sourceDomain1 (map1 1) ∧ ¬ tightenedTargetDomain 1 := by
  norm_num [sourceDomain1, map1, tightenedTargetDomain,
    Generated.pos001SourceLower, Generated.pos001SourceUpper,
    Generated.pos001Map, Generated.negDomainTargetLower,
    Generated.negDomainTargetUpper]

/-! ## Expected-result and provenance assertions -/

theorem fixture_expected_statuses_match :
    Generated.positiveExpectedDynamicsStatus = "EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP" ∧
    Generated.positiveExpectedSemanticStatus = "SEMANTIC_METADATA_COMPATIBLE" ∧
    Generated.positiveExpectedDomainStatus = "POLYHEDRA_EQUIVALENT" ∧
    Generated.positive2ExpectedDynamicsStatus = "EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP" ∧
    Generated.positive2ExpectedSemanticStatus = "SEMANTIC_METADATA_COMPATIBLE" ∧
    Generated.positive2ExpectedDomainStatus = "POLYHEDRA_EQUIVALENT" ∧
    Generated.negativeExpectedDynamicsStatus = "NOT_EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP" ∧
    Generated.negativeExpectedSemanticStatus = "DYNAMICAL_MAP_NOT_VERIFIED" ∧
    Generated.negativeKindExpectedSemanticStatus = "SEMANTIC_METADATA_INCOMPATIBLE" ∧
    Generated.negativeContextExpectedSemanticStatus = "SEMANTIC_METADATA_INCOMPATIBLE" ∧
    Generated.negativeExpectedDomainSemanticStatus = "SEMANTIC_METADATA_COMPATIBLE" ∧
    Generated.negativeExpectedDomainStatus = "POLYHEDRA_NOT_EQUIVALENT" := by
  decide

theorem fixture_has_no_human_review_claim :
    Generated.humanReviewRecorded = false := by
  rfl

theorem fixture_provenance_matches_recorded_status :
    Generated.fixtureId = "UMSD-FROZEN-XDOMAIN-001" ∧
    Generated.fixtureStatus = "SYNTHETIC_CONTROL_REVIEWED_BY_AI_AT_OWNER_REQUEST" ∧
    Generated.humanReviewRecorded = false ∧
    Generated.reviewDelegatedByOwner = true ∧
    Generated.provenanceKind = "synthetic_analytic_construction" ∧
    Generated.sourceDataPresent = false ∧
    Generated.empiricalValidationRecorded = false ∧
    Generated.independentDomainDerivationRecorded = false ∧
    Generated.crossDomainTransferEvidenceRecorded = false := by
  decide

theorem fixture_digest_is_present :
    Generated.fixtureSha256.length = 64 := by
  decide

/-! ## Fail-closed proof-status aggregation -/

/-- Overall result of the three independent proof obligations in this fixture. -/
inductive ProofVerdict where
  /-- All obligations were positively verified. -/
  | verified
  /-- At least one required proof obligation was disproved. -/
  | rejected
  /-- At least one required proof obligation is missing or unresolved. -/
  | abstain
  deriving DecidableEq, Repr

/-- Fail-closed aggregation of dynamics, semantics, and domain verification results; any missing obligation abstains unless another obligation is already disproved. -/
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
