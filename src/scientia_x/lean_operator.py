"""Generate standalone Lean proofs for bounded integer polynomial inverses.

A positive forward difference on the naturals guarantees uniqueness. The
certificate establishes soundness of checked results, without asserting that
every integer has a preimage or that a particular search algorithm terminates.
"""

from math import comb

from .lean_identity import _check


def _horner(coefficients, variable):
    result = f"({coefficients[-1]} : Int)"
    for c in reversed(coefficients[:-1]):
        result = f"(({c} : Int) + {variable} * {result})"
    return result


def render_operator(coefficients) -> str:
    """Coefficients run from the constant through the positive leading term."""
    if (type(coefficients) not in (tuple, list) or not 3 <= len(coefficients) <= 8
            or any(type(c) is not int or abs(c) > 1_000_000 for c in coefficients)
            or coefficients[-1] <= 0):
        raise ValueError("expected bounded degree 2–7 integer polynomial with positive leading term")
    coeff = tuple(coefficients)
    # The i=j term in (n+1)^i is cancelled by n^i.
    delta = [sum(comb(i, j)*coeff[i] for i in range(j+1, len(coeff)))
             for j in range(len(coeff)-1)]
    if delta[0] <= 0 or min(delta[1:]) < 0:
        raise ValueError("unsupported forward difference sign pattern")

    # Lean verifies both the computed difference and each positivity premise.
    nonnegative = "(by decide)"
    for _ in delta[1:-1]:
        nonnegative = f"(Int.add_nonneg (by decide) (Int.mul_nonneg hn {nonnegative}))"
    return f"""import Init
set_option autoImplicit false
set_option maxHeartbeats 600000

def rdte_eval (x : Int) : Int := {_horner(coeff, "x")}

theorem rdte_delta (x : Int) :
    rdte_eval (x + 1) - rdte_eval x = {_horner(delta, "x")} := by
  unfold rdte_eval
  grind

def rdte_op (n : Nat) : Int := rdte_eval n

theorem rdte_step (n : Nat) : rdte_op n < rdte_op (n + 1) := by
  have hn := Int.natCast_nonneg n
  unfold rdte_op
  rw [Int.natCast_add, Int.ofNat_one, ← Int.sub_pos, rdte_delta]
  exact Int.add_pos_of_pos_of_nonneg (by decide) (Int.mul_nonneg hn {nonnegative})

theorem rdte_strict (a b : Nat) (hab : a < b) : rdte_op a < rdte_op b := by
  induction b with
  | zero => omega
  | succ b ih =>
    by_cases h : a = b
    · subst a
      exact rdte_step b
    · exact Int.lt_trans (ih (by omega)) (rdte_step b)

theorem rdte_injective (a b : Nat) (h : rdte_op a = rdte_op b) : a = b := by
  by_cases hab : a < b
  · have := rdte_strict a b hab
    omega
  by_cases hba : b < a
  · have := rdte_strict b a hba
    omega
  omega

def rdte_check (f : Nat → Int) (target : Int) (decoded : Nat) : Bool :=
  decide (f decoded = target)

theorem rdte_sound (f : Nat → Int) (target : Int) (decoded : Nat)
    (accepted : rdte_check f target decoded = true) : f decoded = target :=
  of_decide_eq_true accepted

theorem rdte_checked (target : Int) (decoded : Nat)
    (accepted : rdte_check rdte_op target decoded = true) :
    rdte_op decoded = target ∧ ∀ n : Nat, rdte_op n = target → n = decoded := by
  have h : rdte_op decoded = target := rdte_sound rdte_op target decoded accepted
  exact ⟨h, fun n hn => rdte_injective n decoded (hn.trans h.symm)⟩

#print axioms rdte_checked
"""


def verify_operator(coefficients) -> dict:
    """Verify uniqueness and soundness using the same Lean audit as identities."""
    try:
        source = render_operator(coefficients)
    except ValueError as exc:
        return {"status": "INVALID_INPUT", "detail": str(exc)}
    return _check(source, "rdte_checked")
