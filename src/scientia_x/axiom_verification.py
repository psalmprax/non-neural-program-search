"""Separate exact-rational checker for AXIOM-X quadratic mathematical identities.

This verifies a supplied algebraic equivalence, not the truth of observations.
The verifier is SCIENTIA-X's independent polynomial normaliser; the proposer
must not use its own arithmetic execution as the verification evidence.
"""
from __future__ import annotations

from typing import Any
from .axiom_bridge import PolynomialCandidate
from .core import EvidenceLedger
from .verification import PolynomialCheck, verify_polynomial_equivalence


def check_polynomial_identity(candidate: PolynomialCandidate, reference_expression: Any,
                              *, ledger: EvidenceLedger | None = None) -> PolynomialCheck:
    x=("var","x")
    polynomial=("add",
        ("add",("mul",("const",candidate.a),("mul",x,x)),
                 ("mul",("const",candidate.b),x)),
        ("const",candidate.c))
    result=verify_polynomial_equivalence(polynomial,reference_expression,variables=["x"])
    if ledger is not None:
        ledger.append("axiom_x.independent_polynomial_check",{
            "hypothesis_id":candidate.hypothesis_id,
            "coefficients":[candidate.a,candidate.b,candidate.c],
            "checker_id":result.checker_id,
            "status":result.status,
            "certificate_digest":result.certificate_digest,
            "reference_expression":reference_expression,
            "scope":"rational polynomial identity only; not observational truth",
        })
    return result
