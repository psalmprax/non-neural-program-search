"""Independent exact polynomial verifier and receipt integration tests."""
import json

import pytest

from scientia_x import (
    DiscoveryProblem,
    EvidenceLedger,
    ExhaustiveExpressionProposer,
    HypothesisArchive,
    HypothesisLineage,
    verify_and_record_equivalence_claim,
    verify_polynomial_equivalence,
    load_equivalence_verification_receipts,
)


def test_exact_polynomial_normalisation_proves_algebraic_identity():
    x = ("var", "x")
    y = ("var", "y")
    left = ("sub", ("mul", x, x), ("mul", y, y))
    right = ("mul", ("add", x, y), ("sub", x, y))
    result = verify_polynomial_equivalence(left, right, variables=("x", "y"))
    assert result.status == "VERIFIED_EQUIVALENT"
    assert result.checker_id == "scientia-x-exact-rational-polynomial-v1"
    assert result.certificate["left_normal_form"] == result.certificate["right_normal_form"]
    assert result.certificate_digest


def test_exact_polynomial_normalisation_supports_rational_constant_division():
    x = ("var", "x")
    half_x_plus_half_x = (
        "add",
        ("div", x, ("const", 2)),
        ("div", x, ("const", 2)),
    )
    result = verify_polynomial_equivalence(
        half_x_plus_half_x, x, variables=("x",)
    )
    assert result.status == "VERIFIED_EQUIVALENT"


def test_exact_polynomial_checker_proves_non_identity_without_false_equivalence():
    x = ("var", "x")
    y = ("var", "y")
    result = verify_polynomial_equivalence(
        ("add", x, y), ("sub", x, y), variables=("x", "y")
    )
    assert result.status == "NOT_EQUIVALENT"
    assert result.certificate["difference_normal_form"]


def test_unsupported_variable_denominator_fails_closed_as_unresolved():
    x = ("var", "x")
    y = ("var", "y")
    result = verify_polynomial_equivalence(
        ("div", x, y), x, variables=("x", "y")
    )
    assert result.status == "UNRESOLVED"
    assert "division" in result.certificate["reason"]


def test_polynomial_verifier_rejects_malformed_variable_universe():
    with pytest.raises(ValueError, match="unique"):
        verify_polynomial_equivalence(
            ("var", "x"), ("var", "x"), variables=("x", "x")
        )
    with pytest.raises(ValueError, match="sequence"):
        verify_polynomial_equivalence(
            ("var", "x"), ("var", "x"), variables="x"
        )


def _identity_claim_archive(path):
    problem = DiscoveryProblem(
        "identity-problem",
        ("x",),
        ({"x": 1.0}, {"x": 2.0}, {"x": 3.0}),
        (2.0, 4.0, 6.0),
        target_name="response",
        metadata={"domain": "synthetic-polynomial"},
    )
    batch = ExhaustiveExpressionProposer(
        max_nodes=3, constants=(2,), operators=("add", "mul")
    ).propose(problem, budget=40, seed=13)
    double_x = next(item for item in batch.candidates if item.expression == "(x + x)")
    two_times_x = next(item for item in batch.candidates if item.expression == "(2 * x)")
    hypotheses = (
        double_x.to_hypothesis(prior=0.5),
        two_times_x.to_hypothesis(prior=0.5),
    )
    ledger = EvidenceLedger(path)
    archive = HypothesisArchive(hypotheses, ledger=ledger)
    lineage = HypothesisLineage(archive)
    claim = lineage.record_equivalence_claim(
        hypotheses[0].hypothesis_id,
        hypotheses[1].hypothesis_id,
        "proposer-polynomial-identity",
        {"proposer_assertion": "x+x equals 2*x"},
        claim_id="identity-claim",
    )
    return hypotheses, ledger, archive, lineage, claim


def test_verification_receipt_is_persisted_without_promoting_claim_or_posterior(tmp_path):
    path = tmp_path / "polynomial-verification.sqlite3"
    hypotheses, ledger, archive, lineage, claim = _identity_claim_archive(path)
    prior = dict(archive.posterior)
    receipt = verify_and_record_equivalence_claim(lineage, claim.claim_id)

    assert receipt.status == "VERIFIED_EQUIVALENT"
    assert receipt.left_hypothesis_id == claim.left_hypothesis_id
    assert receipt.right_hypothesis_id == claim.right_hypothesis_id
    assert dict(archive.posterior) == pytest.approx(prior)
    assert next(item for item in lineage.equivalence_claims
                if item.claim_id == claim.claim_id).status == "UNVERIFIED"
    assert load_equivalence_verification_receipts(
        lineage, claim_id=claim.claim_id
    ) == (receipt,)
    assert ledger.events[-1].event_type == "scientia_x.equivalence_verification"
    ledger.close()

    reopened = EvidenceLedger(path)
    restored = HypothesisLineage(HypothesisArchive(hypotheses, ledger=reopened))
    replayed = load_equivalence_verification_receipts(
        restored, claim_id=claim.claim_id
    )
    assert len(replayed) == 1
    assert replayed[0].receipt_digest == receipt.receipt_digest
    assert restored.equivalence_claims[0].status == "UNVERIFIED"
    reopened.close()


def test_verification_receipt_does_not_trust_proposer_certificate_contents(tmp_path):
    path = tmp_path / "proposer-claim-is-not-proof.sqlite3"
    hypotheses, ledger, archive, lineage, claim = _identity_claim_archive(path)
    # The proposer certificate is only an assertion. The checker recomputes
    # from both hypothesis-bound ASTs and writes its own independent certificate.
    assert claim.certificate["proposer_assertion"] == "x+x equals 2*x"
    receipt = verify_and_record_equivalence_claim(lineage, claim.claim_id)
    certificate = receipt.verification_certificate
    assert certificate["method"] == "exact sparse monomial collection with Fraction coefficients"
    assert certificate["left_normal_form"] == certificate["right_normal_form"]
    ledger.close()


def test_verification_refuses_hypotheses_without_bound_representations(tmp_path):
    from scientia_x import Hypothesis, PolynomialVerificationError

    hypotheses = [
        Hypothesis("A", "A", 0.5, {"source": "manual"}),
        Hypothesis("B", "B", 0.5, {"source": "manual"}),
    ]
    ledger = EvidenceLedger(tmp_path / "missing-representation.sqlite3")
    archive = HypothesisArchive(hypotheses, ledger=ledger)
    lineage = HypothesisLineage(archive)
    claim = lineage.record_equivalence_claim(
        "A", "B", "proposer-assertion", {"claim": "equivalent"},
        claim_id="no-representation",
    )
    with pytest.raises(PolynomialVerificationError, match="no bound proposer representation"):
        verify_and_record_equivalence_claim(lineage, claim.claim_id)
    assert archive.ledger.events[-1].event_type == HypothesisLineage.EQUIVALENCE_EVENT
    ledger.close()
