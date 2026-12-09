"""Independent exact verifier for bounded polynomial-expression equivalence.

The verifier uses rational polynomial normal forms. It accepts only variables,
integer constants, addition, subtraction, multiplication, and division by a
non-zero rational constant. Unsupported expressions fail closed as UNRESOLVED.

Verification receipts are separate evidence events. They never merge
hypotheses, update posteriors, or change a proposer-created equivalence claim's
UNVERIFIED status.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from .core import LedgerIntegrityError
from .lineage import HypothesisLineage

VERIFIER_ID = "scientia-x-exact-rational-polynomial-v1"
VERIFICATION_SCHEMA_VERSION = 1
VERIFICATION_EVENT = "scientia_x.equivalence_verification"

Monomial = tuple[int, ...]
Polynomial = dict[Monomial, Fraction]
_VERIFICATION_STATUSES = frozenset({
    "VERIFIED_EQUIVALENT", "NOT_EQUIVALENT", "UNRESOLVED",
})


class PolynomialVerificationError(ValueError):
    """Malformed identity-check input or invalid linked evidence."""


@dataclass(frozen=True)
class PolynomialCheck:
    status: str
    checker_id: str
    variables: tuple[str, ...]
    left_expression_digest: str
    right_expression_digest: str
    certificate: Mapping[str, Any]
    certificate_digest: str


@dataclass(frozen=True)
class VerificationReceipt:
    claim_id: str
    left_hypothesis_id: str
    right_hypothesis_id: str
    status: str
    checker_id: str
    claim_certificate_digest: str
    left_expression_digest: str
    right_expression_digest: str
    verification_certificate: Mapping[str, Any]
    verification_certificate_digest: str
    receipt_digest: str
    event_hash: str


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    return value


def _freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def _canonical(value: Any) -> str:
    try:
        return json.dumps(
            _plain(value), sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise PolynomialVerificationError(f"value is not finite JSON data: {exc}") from exc


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _clean(poly: Polynomial) -> Polynomial:
    return {monomial: coefficient for monomial, coefficient in poly.items() if coefficient}


def _add(left: Polynomial, right: Polynomial) -> Polynomial:
    result = dict(left)
    for monomial, coefficient in right.items():
        result[monomial] = result.get(monomial, Fraction(0)) + coefficient
    return _clean(result)


def _scale(poly: Polynomial, coefficient: Fraction) -> Polynomial:
    return _clean({monomial: value * coefficient for monomial, value in poly.items()})


def _multiply(left: Polynomial, right: Polynomial) -> Polynomial:
    result: Polynomial = {}
    for left_monomial, left_coefficient in left.items():
        for right_monomial, right_coefficient in right.items():
            monomial = tuple(a + b for a, b in zip(left_monomial, right_monomial))
            result[monomial] = (
                result.get(monomial, Fraction(0))
                + left_coefficient * right_coefficient
            )
    return _clean(result)


class _UnsupportedExpression(Exception):
    pass


def _compile_expression(
    expression: Any,
    variables: tuple[str, ...],
    variable_indices: Mapping[str, int],
) -> Polynomial:
    if not isinstance(expression, (tuple, list)) or not expression:
        raise _UnsupportedExpression("expression node must be a non-empty tuple/list")
    kind = expression[0]
    zero_monomial = (0,) * len(variables)

    if kind == "var":
        if len(expression) != 2 or not isinstance(expression[1], str):
            raise _UnsupportedExpression("malformed variable node")
        name = expression[1]
        if name not in variable_indices:
            raise _UnsupportedExpression(f"unknown variable {name!r}")
        powers = [0] * len(variables)
        powers[variable_indices[name]] = 1
        return {tuple(powers): Fraction(1)}

    if kind == "const":
        if len(expression) != 2:
            raise _UnsupportedExpression("malformed constant node")
        value = expression[1]
        if isinstance(value, bool) or not isinstance(value, int):
            raise _UnsupportedExpression("only exact integer constants are supported")
        return {} if value == 0 else {zero_monomial: Fraction(value)}

    if (
        not isinstance(kind, str)
        or kind not in {"add", "sub", "mul", "div"}
        or len(expression) != 3
    ):
        raise _UnsupportedExpression(f"unsupported or malformed operator {kind!r}")

    left = _compile_expression(expression[1], variables, variable_indices)
    right = _compile_expression(expression[2], variables, variable_indices)
    if kind == "add":
        return _add(left, right)
    if kind == "sub":
        return _add(left, _scale(right, Fraction(-1)))
    if kind == "mul":
        return _multiply(left, right)

    if len(right) != 1 or zero_monomial not in right:
        raise _UnsupportedExpression(
            "division is supported only by a non-zero constant expression"
        )
    denominator = right[zero_monomial]
    if denominator == 0:
        raise _UnsupportedExpression("division by zero constant")
    return _scale(left, Fraction(1, 1) / denominator)


def _polynomial_payload(poly: Polynomial) -> list[dict[str, Any]]:
    result = []
    for monomial, coefficient in sorted(poly.items()):
        result.append({
            "powers": list(monomial),
            "coefficient": [coefficient.numerator, coefficient.denominator],
        })
    return result


def _expression_text(expression: Any) -> str:
    if not isinstance(expression, (tuple, list)) or not expression:
        raise PolynomialVerificationError("malformed expression representation")
    kind = expression[0]
    if kind == "var" and len(expression) == 2:
        if not isinstance(expression[1], str) or not expression[1]:
            raise PolynomialVerificationError("variable names must be non-empty strings")
        return expression[1]
    if kind == "const" and len(expression) == 2:
        value = expression[1]
        if isinstance(value, bool) or not isinstance(value, int):
            raise PolynomialVerificationError("expression constants must be integers")
        return str(value)
    symbols = {"add": "+", "sub": "-", "mul": "*", "div": "/"}
    if not isinstance(kind, str) or kind not in symbols or len(expression) != 3:
        raise PolynomialVerificationError(f"unsupported expression node {kind!r}")
    return (
        f"({_expression_text(expression[1])} {symbols[kind]} "
        f"{_expression_text(expression[2])})"
    )


def verify_polynomial_equivalence(
    left_expression: Any,
    right_expression: Any,
    *,
    variables: Sequence[str],
) -> PolynomialCheck:
    """Compare two ASTs by exact rational polynomial normalisation.

    VERIFIED_EQUIVALENT and NOT_EQUIVALENT are exact results over the
    unconstrained polynomial domain for the supported grammar. UNRESOLVED
    means at least one representation lies outside that grammar.
    """
    if isinstance(variables, (str, bytes)):
        raise PolynomialVerificationError("variables must be a sequence of names, not a string")
    clean_variables = tuple(item.strip() if isinstance(item, str) else item
                            for item in variables)
    if not clean_variables or any(not isinstance(item, str) or not item
                                  for item in clean_variables):
        raise PolynomialVerificationError("variables must be non-empty names")
    if len(set(clean_variables)) != len(clean_variables):
        raise PolynomialVerificationError("variables must be unique")
    variable_indices = {name: index for index, name in enumerate(clean_variables)}
    left_text = _expression_text(left_expression)
    right_text = _expression_text(right_expression)
    left_digest = hashlib.sha256(left_text.encode("utf-8")).hexdigest()
    right_digest = hashlib.sha256(right_text.encode("utf-8")).hexdigest()

    try:
        left_poly = _compile_expression(left_expression, clean_variables, variable_indices)
        right_poly = _compile_expression(right_expression, clean_variables, variable_indices)
        if left_poly == right_poly:
            status = "VERIFIED_EQUIVALENT"
            difference: Polynomial = {}
        else:
            status = "NOT_EQUIVALENT"
            difference = _add(left_poly, _scale(right_poly, Fraction(-1)))
        certificate = {
            "schema_version": VERIFICATION_SCHEMA_VERSION,
            "checker_id": VERIFIER_ID,
            "status": status,
            "domain": "unconstrained rational polynomial functions",
            "variables": list(clean_variables),
            "left_expression_digest": left_digest,
            "right_expression_digest": right_digest,
            "left_normal_form": _polynomial_payload(left_poly),
            "right_normal_form": _polynomial_payload(right_poly),
            "difference_normal_form": _polynomial_payload(difference),
            "method": "exact sparse monomial collection with Fraction coefficients",
        }
    except _UnsupportedExpression as exc:
        status = "UNRESOLVED"
        certificate = {
            "schema_version": VERIFICATION_SCHEMA_VERSION,
            "checker_id": VERIFIER_ID,
            "status": status,
            "domain": "unconstrained rational polynomial functions",
            "variables": list(clean_variables),
            "left_expression_digest": left_digest,
            "right_expression_digest": right_digest,
            "reason": str(exc),
            "method": "fail-closed unsupported-expression detection",
        }

    return PolynomialCheck(
        status=status,
        checker_id=VERIFIER_ID,
        variables=clean_variables,
        left_expression_digest=left_digest,
        right_expression_digest=right_digest,
        certificate=_freeze(certificate),
        certificate_digest=_digest(certificate),
    )


def _hypothesis_representation(hypothesis: Any) -> tuple[Any, str]:
    provenance = hypothesis.provenance
    if (
        provenance.get("source") != "scientia_x.proposer"
        or provenance.get("proposer_api_version") != "scientia-x-proposer-v1"
    ):
        raise PolynomialVerificationError(
            f"hypothesis {hypothesis.hypothesis_id!r} has no bound proposer representation"
        )
    representation = provenance.get("representation")
    expression = provenance.get("expression")
    expression_digest = provenance.get("expression_digest")
    if representation is None or not isinstance(expression, str) or not isinstance(expression_digest, str):
        raise PolynomialVerificationError(
            f"hypothesis {hypothesis.hypothesis_id!r} has no bound proposer representation"
        )
    actual_text = _expression_text(representation)
    actual_digest = hashlib.sha256(actual_text.encode("utf-8")).hexdigest()
    if actual_text != expression or actual_digest != expression_digest:
        raise PolynomialVerificationError(
            f"hypothesis {hypothesis.hypothesis_id!r} representation provenance is inconsistent"
        )
    problem_id = provenance.get("problem_id")
    candidate_id = provenance.get("candidate_id")
    if not isinstance(problem_id, str) or not problem_id:
        raise PolynomialVerificationError("candidate provenance lacks a problem ID")
    expected_id = "hyp-" + hashlib.sha256(
        (problem_id + chr(0) + actual_text).encode("utf-8")
    ).hexdigest()[:20]
    if hypothesis.hypothesis_id != expected_id or candidate_id != expected_id:
        raise PolynomialVerificationError("hypothesis ID is not bound to its candidate representation")
    return representation, actual_digest


def _find_claim(lineage: HypothesisLineage, claim_id: str):
    matches = [
        claim for claim in lineage.equivalence_claims if claim.claim_id == claim_id
    ]
    if len(matches) != 1:
        raise PolynomialVerificationError(f"equivalence claim {claim_id!r} was not found uniquely")
    return matches[0]


def verify_and_record_equivalence_claim(
    lineage: HypothesisLineage,
    claim_id: str,
) -> VerificationReceipt:
    """Verify a stored proposer claim from its hypothesis-bound ASTs and append a receipt.

    This routine records the checker result as a separate ledger event. It
    intentionally leaves the original claim status UNVERIFIED and does not
    alter the hypothesis archive or posterior.
    """
    if not isinstance(lineage, HypothesisLineage):
        raise TypeError("lineage must be a HypothesisLineage")
    claim = _find_claim(lineage, claim_id)
    hypotheses = {item.hypothesis_id: item for item in lineage.archive.hypotheses}
    left = hypotheses[claim.left_hypothesis_id]
    right = hypotheses[claim.right_hypothesis_id]
    left_representation, left_digest = _hypothesis_representation(left)
    right_representation, right_digest = _hypothesis_representation(right)
    variables = left.provenance.get("variables")
    right_variables = right.provenance.get("variables")
    if not isinstance(variables, (tuple, list)) or tuple(variables) != tuple(right_variables or ()):
        raise PolynomialVerificationError("both hypotheses must carry the same ordered variable list")
    check = verify_polynomial_equivalence(
        left_representation, right_representation, variables=variables
    )
    receipt_payload = {
        "schema_version": VERIFICATION_SCHEMA_VERSION,
        "claim_id": claim.claim_id,
        "claim_event_hash": claim.event_hash,
        "claim_certificate_digest": claim.certificate_digest,
        "left_hypothesis_id": claim.left_hypothesis_id,
        "right_hypothesis_id": claim.right_hypothesis_id,
        "left_expression_digest": left_digest,
        "right_expression_digest": right_digest,
        "checker_id": check.checker_id,
        "status": check.status,
        "verification_certificate": _plain(check.certificate),
        "verification_certificate_digest": check.certificate_digest,
    }
    receipt_digest = _digest(receipt_payload)
    event = lineage.ledger.append(
        VERIFICATION_EVENT,
        {**receipt_payload, "receipt_digest": receipt_digest},
        event_id=f"scientia-x:equivalence-verification:{claim.claim_id}:{receipt_digest}",
    )
    return VerificationReceipt(
        claim_id=claim.claim_id,
        left_hypothesis_id=claim.left_hypothesis_id,
        right_hypothesis_id=claim.right_hypothesis_id,
        status=check.status,
        checker_id=check.checker_id,
        claim_certificate_digest=claim.certificate_digest,
        left_expression_digest=left_digest,
        right_expression_digest=right_digest,
        verification_certificate=check.certificate,
        verification_certificate_digest=check.certificate_digest,
        receipt_digest=receipt_digest,
        event_hash=event.event_hash,
    )


def load_equivalence_verification_receipts(
    lineage: HypothesisLineage,
    *,
    claim_id: str | None = None,
) -> tuple[VerificationReceipt, ...]:
    """Replay and validate checker receipts linked to the existing claim events."""
    if not isinstance(lineage, HypothesisLineage):
        raise TypeError("lineage must be a HypothesisLineage")
    known_claims = {claim.claim_id: claim for claim in lineage.equivalence_claims}
    receipts: list[VerificationReceipt] = []
    for event in lineage.ledger.events:
        if event.event_type != VERIFICATION_EVENT:
            continue
        payload = _plain(event.payload)
        recorded_digest = payload.pop("receipt_digest", None)
        if not isinstance(recorded_digest, str) or recorded_digest != _digest(payload):
            raise LedgerIntegrityError(f"verification receipt digest mismatch at event {event.sequence}")
        if payload.get("schema_version") != VERIFICATION_SCHEMA_VERSION:
            raise LedgerIntegrityError("unsupported equivalence verification schema")
        if payload.get("checker_id") != VERIFIER_ID:
            raise LedgerIntegrityError("unrecognised equivalence verifier")
        status = payload.get("status")
        if status not in _VERIFICATION_STATUSES:
            raise LedgerIntegrityError("invalid equivalence verification status")
        certificate = payload.get("verification_certificate")
        if not isinstance(certificate, Mapping):
            raise LedgerIntegrityError("verification certificate is missing")
        if _digest(certificate) != payload.get("verification_certificate_digest"):
            raise LedgerIntegrityError("verification certificate digest mismatch")
        if certificate.get("status") != status or certificate.get("checker_id") != VERIFIER_ID:
            raise LedgerIntegrityError("verification certificate does not match receipt")
        linked_claim = known_claims.get(payload.get("claim_id"))
        if linked_claim is None:
            raise LedgerIntegrityError("verification receipt references an unknown claim")
        for field, expected in (
            ("claim_event_hash", linked_claim.event_hash),
            ("claim_certificate_digest", linked_claim.certificate_digest),
            ("left_hypothesis_id", linked_claim.left_hypothesis_id),
            ("right_hypothesis_id", linked_claim.right_hypothesis_id),
        ):
            if payload.get(field) != expected:
                raise LedgerIntegrityError(f"verification receipt {field} does not match claim")
        if claim_id is not None and payload["claim_id"] != claim_id:
            continue
        receipts.append(VerificationReceipt(
            claim_id=payload["claim_id"],
            left_hypothesis_id=payload["left_hypothesis_id"],
            right_hypothesis_id=payload["right_hypothesis_id"],
            status=status,
            checker_id=payload["checker_id"],
            claim_certificate_digest=payload["claim_certificate_digest"],
            left_expression_digest=payload["left_expression_digest"],
            right_expression_digest=payload["right_expression_digest"],
            verification_certificate=_freeze(certificate),
            verification_certificate_digest=payload["verification_certificate_digest"],
            receipt_digest=recorded_digest,
            event_hash=event.event_hash,
        ))
    return tuple(receipts)
