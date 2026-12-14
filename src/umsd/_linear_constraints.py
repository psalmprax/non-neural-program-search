"""Shared exact linear constraint types for STRUCT-006 and STRUCT-009."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from .invariants import PolynomialVectorField

Rational = int | Fraction
CanonicalConstraint = tuple[str, tuple[Fraction, ...]]


class ConstraintPreservationInputError(ValueError):
    """Malformed exact linear-constraint input."""


def _exact_rational(value: Rational, label: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise ConstraintPreservationInputError(
            f"{label} must contain only exact integers or fractions"
        )
    return Fraction(value)


def _text(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConstraintPreservationInputError(f"{label} must be a non-empty string")
    return value.strip()


@dataclass(frozen=True)
class LinearConstraint:
    """One exact affine relation: coefficients·variables <= bound or = bound.

    Use relation="LE" for a non-strict inequality and relation="EQ" for an
    equality. A greater-than constraint must be multiplied by -1 by the caller.
    """

    coefficients: tuple[Fraction, ...]
    relation: str
    bound: Fraction

    def __post_init__(self) -> None:
        if self.relation not in ("LE", "EQ"):
            raise ConstraintPreservationInputError("relation must be 'LE' or 'EQ'")
        if isinstance(self.coefficients, (str, bytes)):
            raise ConstraintPreservationInputError(
                "coefficients must be a non-empty sequence of exact rationals"
            )
        try:
            raw = tuple(self.coefficients)
        except TypeError as exc:
            raise ConstraintPreservationInputError(
                "coefficients must be a non-empty sequence of exact rationals"
            ) from exc
        if not raw:
            raise ConstraintPreservationInputError(
                "coefficients must contain at least one entry"
            )
        object.__setattr__(
            self,
            "coefficients",
            tuple(_exact_rational(value, "coefficients") for value in raw),
        )
        object.__setattr__(self, "bound", _exact_rational(self.bound, "bound"))


@dataclass(frozen=True)
class LinearConstraintSet:
    """A conjunction of exact linear constraints in a named variable order.

    An empty constraints tuple denotes the unconstrained state space. Variable
    names must be unique. Constraint coefficient vectors use this order.
    """

    variables: tuple[str, ...]
    constraints: tuple[LinearConstraint, ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.variables, (str, bytes)):
            raise ConstraintPreservationInputError(
                "variables must be a non-empty sequence of names"
            )
        try:
            variables = tuple(_text(value, "variable name") for value in self.variables)
        except TypeError as exc:
            raise ConstraintPreservationInputError(
                "variables must be a non-empty sequence of names"
            ) from exc
        if not variables:
            raise ConstraintPreservationInputError("variables must not be empty")
        if len(set(variables)) != len(variables):
            raise ConstraintPreservationInputError("variable names must be unique")
        object.__setattr__(self, "variables", variables)

        if isinstance(self.constraints, (str, bytes)):
            raise ConstraintPreservationInputError(
                "constraints must be a sequence of LinearConstraint values"
            )
        try:
            constraints = tuple(self.constraints)
        except TypeError as exc:
            raise ConstraintPreservationInputError(
                "constraints must be a sequence of LinearConstraint values"
            ) from exc
        if any(not isinstance(item, LinearConstraint) for item in constraints):
            raise ConstraintPreservationInputError(
                "constraints must contain only LinearConstraint values"
            )
        if any(len(item.coefficients) != len(variables) for item in constraints):
            raise ConstraintPreservationInputError(
                "each constraint coefficient vector must match the variable count"
            )
        object.__setattr__(self, "constraints", constraints)

    def validate_for(self, field: PolynomialVectorField, label: str) -> None:
        if not isinstance(field, PolynomialVectorField):
            raise ConstraintPreservationInputError(f"{label} field is invalid")
        if len(self.variables) != field.dimension or set(self.variables) != set(field.variables):
            raise ConstraintPreservationInputError(
                f"{label} constraint variables must match the vector-field variables exactly"
            )


