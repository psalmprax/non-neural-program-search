import UmsdLean.GeneratedCandidates
import UmsdLean.FieldDependencyAudit

/-!
UMSD-GEN-001 first mathematical verifier controls.

The examples below establish explicit models for selected hand-authored
reference packages and derive recorded consequences from their structure
fields. These are known-reference verification controls, not discoveries.
-/

universe u

namespace UMSDGenVerification


/-! ## Positive model: the additive monoid of natural numbers -/

/-- Explicit model of the additive monoid of natural numbers for the known-reference control. -/
def natAddMonoid : UMSDGen.Candidate_GEN_ALG_MONOID_REF_001_a8dc55df37.CandidateStructure Nat where
  carrier_nonempty := ⟨0⟩
  sym_mul_29df0906e1 := Nat.add
  sym_one_7692c3ad35 := 0
  law_AX_ASSOC_39c32cb63f := by
    intro x y z
    exact add_assoc x y z
  law_AX_LEFT_UNIT_b623173513 := by
    intro x
    exact zero_add x
  law_AX_RIGHT_UNIT_43804a49e8 := by
    intro x
    exact add_zero x

theorem nat_add_monoid_reference_is_inhabited :
    Nonempty (UMSDGen.Candidate_GEN_ALG_MONOID_REF_001_a8dc55df37.CandidateStructure Nat) :=
  ⟨natAddMonoid⟩

/-- Derives uniqueness using the candidate's right-identity field only. -/
theorem monoid_two_sided_identity_unique_from_fields
    {α : Type u} (M : UMSDGen.Candidate_GEN_ALG_MONOID_REF_001_a8dc55df37.CandidateStructure α) :
    UMSDGen.Candidate_GEN_ALG_MONOID_REF_001_a8dc55df37.predicted_CONJ_UNIT_UNIQUE_572a543afb M := by
  intro e h
  have h_left :
      M.sym_mul_29df0906e1 e M.sym_one_7692c3ad35 =
        M.sym_one_7692c3ad35 :=
    h.1 M.sym_one_7692c3ad35
  have h_right :
      M.sym_mul_29df0906e1 e M.sym_one_7692c3ad35 = e :=
    M.law_AX_RIGHT_UNIT_43804a49e8 e
  calc
    e = M.sym_mul_29df0906e1 e M.sym_one_7692c3ad35 := h_right.symm
    _ = M.sym_one_7692c3ad35 := h_left

theorem nat_add_monoid_reference_consequence :
    UMSDGen.Candidate_GEN_ALG_MONOID_REF_001_a8dc55df37.predicted_CONJ_UNIT_UNIQUE_572a543afb natAddMonoid :=
  monoid_two_sided_identity_unique_from_fields natAddMonoid

/-! ## Positive model: the additive group of integers -/

/-- Explicit model of the additive group of integers for the known-reference control. -/
def intAddGroup : UMSDGen.Candidate_GEN_ALG_GROUP_REF_001_4868e42ce7.CandidateStructure Int where
  carrier_nonempty := ⟨0⟩
  sym_mul_29df0906e1 := Int.add
  sym_one_7692c3ad35 := 0
  sym_inv_89270a5034 := Int.neg
  law_AX_ASSOC_39c32cb63f := by
    intro x y z
    exact add_assoc x y z
  law_AX_LEFT_UNIT_b623173513 := by
    intro x
    exact zero_add x
  law_AX_RIGHT_UNIT_43804a49e8 := by
    intro x
    exact add_zero x
  law_AX_LEFT_INVERSE_4585b62ffa := by
    intro x
    exact neg_add_cancel x
  law_AX_RIGHT_INVERSE_a60e5fcb75 := by
    intro x
    exact add_neg_cancel x

theorem int_add_group_reference_is_inhabited :
    Nonempty (UMSDGen.Candidate_GEN_ALG_GROUP_REF_001_4868e42ce7.CandidateStructure Int) :=
  ⟨intAddGroup⟩

/-- Left cancellation follows from associativity, left identity and left inverse. -/
theorem group_left_cancel_from_fields
    {α : Type u} (G : UMSDGen.Candidate_GEN_ALG_GROUP_REF_001_4868e42ce7.CandidateStructure α) (a b c : α)
    (h : G.sym_mul_29df0906e1 a b = G.sym_mul_29df0906e1 a c) :
    b = c := by
  have inverse_cancel (x y : α) :
      G.sym_mul_29df0906e1
          (G.sym_mul_29df0906e1 (G.sym_inv_89270a5034 x) x) y = y := by
    calc
      G.sym_mul_29df0906e1
          (G.sym_mul_29df0906e1 (G.sym_inv_89270a5034 x) x) y
          = G.sym_mul_29df0906e1 G.sym_one_7692c3ad35 y := by
              rw [G.law_AX_LEFT_INVERSE_4585b62ffa x]
      _ = y := G.law_AX_LEFT_UNIT_b623173513 y
  calc
    b = G.sym_mul_29df0906e1
          (G.sym_mul_29df0906e1 (G.sym_inv_89270a5034 a) a) b :=
          (inverse_cancel a b).symm
    _ = G.sym_mul_29df0906e1 (G.sym_inv_89270a5034 a)
          (G.sym_mul_29df0906e1 a b) :=
          G.law_AX_ASSOC_39c32cb63f (G.sym_inv_89270a5034 a) a b
    _ = G.sym_mul_29df0906e1 (G.sym_inv_89270a5034 a)
          (G.sym_mul_29df0906e1 a c) := by rw [h]
    _ = G.sym_mul_29df0906e1
          (G.sym_mul_29df0906e1 (G.sym_inv_89270a5034 a) a) c :=
          (G.law_AX_ASSOC_39c32cb63f (G.sym_inv_89270a5034 a) a c).symm
    _ = c := inverse_cancel a c

theorem int_add_group_reference_consequence :
    UMSDGen.Candidate_GEN_ALG_GROUP_REF_001_4868e42ce7.predicted_CONJ_LEFT_CANCEL_9bf28b644b intAddGroup := by
  intro a b c h
  exact group_left_cancel_from_fields intAddGroup a b c h

/-! ## Negative model: an associative operation with no right identity -/

/-- Associative shifted-addition model used to refute existence of a right identity. -/
def shiftedNatSemigroup : UMSDGen.Candidate_GEN_ALG_SEMIGROUP_REF_001_978b7aac60.CandidateStructure Nat where
  carrier_nonempty := ⟨0⟩
  sym_mul_29df0906e1 := fun x y => x + y + 1
  law_AX_ASSOC_39c32cb63f := by
    intro x y z
    omega

theorem shifted_semigroup_has_no_right_identity :
    ¬ ∃ e : Nat, ∀ x : Nat,
      shiftedNatSemigroup.sym_mul_29df0906e1 x e = x := by
  rintro ⟨e, h⟩
  have h_zero := h 0
  dsimp [shiftedNatSemigroup] at h_zero
  omega

/-!
The next helper chain deliberately delegates the group cancellation proof
through two local theorem declarations. The transitive audit below must walk
both helper bodies to find the candidate fields in the root proof's dependency
closure; a one-level or direct-only scan must not pass this assertion.
-/

theorem group_left_cancel_through_helper_one
    {α : Type u} (G : UMSDGen.Candidate_GEN_ALG_GROUP_REF_001_4868e42ce7.CandidateStructure α)
    (a b c : α)
    (h : G.sym_mul_29df0906e1 a b = G.sym_mul_29df0906e1 a c) :
    b = c := by
  exact group_left_cancel_from_fields G a b c h

theorem group_left_cancel_through_helper_two
    {α : Type u} (G : UMSDGen.Candidate_GEN_ALG_GROUP_REF_001_4868e42ce7.CandidateStructure α)
    (a b c : α)
    (h : G.sym_mul_29df0906e1 a b = G.sym_mul_29df0906e1 a c) :
    b = c := by
  exact group_left_cancel_through_helper_one G a b c h

/-! 
The transitive audit expands both local helper theorems and must recover the
same three candidate fields used by the underlying generic proof.
-/

#umsd_assert_candidate_fields_transitive
  UMSDGenVerification.group_left_cancel_through_helper_two =>
  [law_AX_ASSOC_39c32cb63f, law_AX_LEFT_UNIT_b623173513, law_AX_LEFT_INVERSE_4585b62ffa]

/-!
The following direct field audits read the elaborated proof values and check
the candidate axiom projections they reference. They do not prove logical
independence.
-/

/-!
The following #print axioms commands report global Lean axioms. This is
separate from the candidate-field audit above.
-/
/-! ## Machine-checked direct candidate-field dependency assertions -/

#umsd_assert_candidate_fields UMSDGenVerification.monoid_two_sided_identity_unique_from_fields =>
  [law_AX_RIGHT_UNIT_43804a49e8]

#umsd_assert_candidate_fields UMSDGenVerification.group_left_cancel_from_fields =>
  [law_AX_ASSOC_39c32cb63f, law_AX_LEFT_UNIT_b623173513, law_AX_LEFT_INVERSE_4585b62ffa]

#print axioms nat_add_monoid_reference_is_inhabited
#print axioms monoid_two_sided_identity_unique_from_fields
#print axioms nat_add_monoid_reference_consequence
#print axioms int_add_group_reference_is_inhabited
#print axioms group_left_cancel_from_fields
#print axioms int_add_group_reference_consequence
#print axioms shifted_semigroup_has_no_right_identity

end UMSDGenVerification
