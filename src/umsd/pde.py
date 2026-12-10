"""Exact differential-polynomial algebra and typed PDE systems for UMSD.

Scope v0.1: polynomial differential expressions with constant rational
coefficients. Independent variables and dependent fields are explicit. Jet
derivatives use multi-indices, so mixed partials commute by construction.
Total derivatives use the exact Leibniz rule.

This is symbolic infrastructure, not a PDE solver, regularity theorem prover,
or raw-observation equation-discovery system.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
from typing import Mapping, Sequence, TypeAlias

Rational: TypeAlias = int | Fraction
JetKey: TypeAlias = tuple[str, tuple[int, ...]]
DifferentialMonomial: TypeAlias = tuple[JetKey, ...]


class PDEInputError(ValueError):
    """Malformed differential polynomial or PDE system."""


def _coerce_rational(value: Rational) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
        raise PDEInputError("coefficients must be exact integers or fractions; floats are not accepted")
    return Fraction(value)


def _normalise_jet_key(key: JetKey, n_independent: int | None = None) -> JetKey:
    if not isinstance(key, tuple) or len(key) != 2:
        raise PDEInputError("a jet key must be (field_name, derivative_multi_index)")
    field, raw_multi = key
    if not isinstance(field, str) or not field.strip():
        raise PDEInputError("jet field names must be non-empty strings")
    if not isinstance(raw_multi, tuple) or not raw_multi:
        raise PDEInputError("a derivative multi-index must be a non-empty tuple")
    if n_independent is not None and len(raw_multi) != n_independent:
        raise PDEInputError("jet derivative dimension does not match the independent variables")
    multi: list[int] = []
    for value in raw_multi:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise PDEInputError("jet derivative orders must be non-negative integers")
        multi.append(value)
    return field, tuple(multi)


def jet(field: str, *derivatives: int) -> JetKey:
    """Create a jet key in the declared independent-variable order."""
    return _normalise_jet_key((field, tuple(derivatives)))


def _canonical_monomial(raw: Sequence[JetKey], n_independent: int | None = None) -> DifferentialMonomial:
    if isinstance(raw, (str, bytes)):
        raise PDEInputError("a differential monomial must be a sequence of jet factors")
    return tuple(sorted(_normalise_jet_key(item, n_independent) for item in raw))


@dataclass(frozen=True)
class DifferentialPolynomial:
    """A polynomial in field jets with exact rational coefficients.

    Each term is (sorted tuple of jet factors, rational coefficient). The
    empty jet tuple denotes a constant. Construct with from_terms/constant/
    variable/derivative rather than assembling the canonical tuple manually.
    """

    terms: tuple[tuple[DifferentialMonomial, Fraction], ...]

    def __post_init__(self) -> None:
        merged: dict[DifferentialMonomial, Fraction] = {}
        for monomial, coefficient in self.terms:
            canonical = _canonical_monomial(monomial)
            value = _coerce_rational(coefficient)
            if value:
                merged[canonical] = merged.get(canonical, Fraction(0)) + value
        canonical_terms = tuple(
            (monomial, coefficient)
            for monomial, coefficient in sorted(merged.items())
            if coefficient
        )
        object.__setattr__(self, "terms", canonical_terms)

    @classmethod
    def from_terms(
        cls, terms: Mapping[Sequence[JetKey], Rational] | None = None
    ) -> "DifferentialPolynomial":
        if terms is None:
            return cls(())
        if not isinstance(terms, Mapping):
            raise PDEInputError("terms must map jet monomials to coefficients")
        rows = [
            (_canonical_monomial(monomial), _coerce_rational(coefficient))
            for monomial, coefficient in terms.items()
        ]
        return cls(tuple(rows))

    @classmethod
    def constant(cls, value: Rational) -> "DifferentialPolynomial":
        coefficient = _coerce_rational(value)
        return cls((((), coefficient),) if coefficient else ())

    @classmethod
    def variable(cls, field: str, n_independent: int) -> "DifferentialPolynomial":
        if isinstance(n_independent, bool) or not isinstance(n_independent, int) or n_independent < 1:
            raise PDEInputError("n_independent must be a positive integer")
        if not isinstance(field, str) or not field.strip():
            raise PDEInputError("field names must be non-empty strings")
        zero = (0,) * n_independent
        row = (((field, zero),), Fraction(1))
        return cls((row,))

    @classmethod
    def derivative(cls, field: str, derivatives: Sequence[int]) -> "DifferentialPolynomial":
        if isinstance(derivatives, (str, bytes)) or not derivatives:
            raise PDEInputError("derivatives must be a non-empty multi-index")
        key = _normalise_jet_key((field, tuple(derivatives)))
        row = ((key,), Fraction(1))
        return cls((row,))

    @property
    def is_zero(self) -> bool:
        return not self.terms

    @property
    def jet_variables(self) -> tuple[JetKey, ...]:
        return tuple(sorted({factor for monomial, _ in self.terms for factor in monomial}))

    def coefficient_map(self) -> dict[DifferentialMonomial, Fraction]:
        return dict(self.terms)

    def _combine(self, other: "DifferentialPolynomial", sign: int) -> "DifferentialPolynomial":
        if not isinstance(other, DifferentialPolynomial):
            return NotImplemented
        values = self.coefficient_map()
        for monomial, coefficient in other.terms:
            values[monomial] = values.get(monomial, Fraction(0)) + sign * coefficient
        return DifferentialPolynomial.from_terms(values)

    def __add__(self, other: "DifferentialPolynomial") -> "DifferentialPolynomial":
        return self._combine(other, 1)

    def __radd__(self, other: object) -> "DifferentialPolynomial":
        if isinstance(other, int) and not isinstance(other, bool) and other == 0:
            return self
        if isinstance(other, (int, Fraction)) and not isinstance(other, bool):
            return self + DifferentialPolynomial.constant(other)
        return NotImplemented

    def __sub__(self, other: "DifferentialPolynomial") -> "DifferentialPolynomial":
        return self._combine(other, -1)

    def __rsub__(self, other: object) -> "DifferentialPolynomial":
        if isinstance(other, (int, Fraction)) and not isinstance(other, bool):
            return DifferentialPolynomial.constant(other) - self
        return NotImplemented

    def __neg__(self) -> "DifferentialPolynomial":
        return self.scale(Fraction(-1))

    def scale(self, value: Rational) -> "DifferentialPolynomial":
        scalar = _coerce_rational(value)
        return DifferentialPolynomial(tuple((m, scalar * c) for m, c in self.terms if scalar * c))

    def __mul__(self, other: object) -> "DifferentialPolynomial":
        if isinstance(other, (int, Fraction)) and not isinstance(other, bool):
            return self.scale(other)
        if not isinstance(other, DifferentialPolynomial):
            return NotImplemented
        result: dict[DifferentialMonomial, Fraction] = {}
        for left_monomial, left_coefficient in self.terms:
            for right_monomial, right_coefficient in other.terms:
                monomial = tuple(sorted(left_monomial + right_monomial))
                result[monomial] = result.get(monomial, Fraction(0)) + left_coefficient * right_coefficient
        return DifferentialPolynomial.from_terms(result)

    def __rmul__(self, other: object) -> "DifferentialPolynomial":
        return self.__mul__(other)

    def __truediv__(self, other: Rational) -> "DifferentialPolynomial":
        denominator = _coerce_rational(other)
        if denominator == 0:
            raise ZeroDivisionError("cannot divide a differential polynomial by zero")
        return self.scale(Fraction(1, 1) / denominator)

    def total_derivative(self, independent_index: int) -> "DifferentialPolynomial":
        """Apply one total derivative using the exact product/Leibniz rule."""
        if isinstance(independent_index, bool) or not isinstance(independent_index, int) or independent_index < 0:
            raise PDEInputError("independent_index must be a non-negative integer")
        result: dict[DifferentialMonomial, Fraction] = {}
        for monomial, coefficient in self.terms:
            for factor_index, (field, multi) in enumerate(monomial):
                if independent_index >= len(multi):
                    raise PDEInputError("derivative index exceeds jet dimension")
                bumped = list(multi)
                bumped[independent_index] += 1
                factors = list(monomial)
                factors[factor_index] = (field, tuple(bumped))
                new_monomial = tuple(sorted(factors))
                result[new_monomial] = result.get(new_monomial, Fraction(0)) + coefficient
        return DifferentialPolynomial.from_terms(result)

    def differentiate(
        self, independent_variable: str, independent_variables: Sequence[str]
    ) -> "DifferentialPolynomial":
        names = tuple(independent_variables)
        if len(set(names)) != len(names):
            raise PDEInputError("independent variable names must be unique")
        if independent_variable not in names:
            raise PDEInputError(f"unknown independent variable {independent_variable!r}")
        return self.total_derivative(names.index(independent_variable))

    def max_derivative_order(self) -> int:
        return max((sum(multi) for monomial, _ in self.terms for _, multi in monomial), default=0)

    def to_payload(self) -> dict:
        return {
            "terms": [
                {
                    "factors": [
                        {"field": field, "derivatives": list(multi)}
                        for field, multi in monomial
                    ],
                    "coefficient": [coefficient.numerator, coefficient.denominator],
                }
                for monomial, coefficient in self.terms
            ]
        }

    @property
    def digest(self) -> str:
        encoded = json.dumps(self.to_payload(), sort_keys=True, separators=(",", ":"))
        return sha256(encoded.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class PDESystem:
    """A typed finite system of differential-polynomial equations equal to zero."""

    independent_variables: tuple[str, ...]
    dependent_fields: tuple[str, ...]
    equations: tuple[DifferentialPolynomial, ...]
    time_variable: str | None = None
    label: str = "unnamed-pde-system"

    def __post_init__(self) -> None:
        if isinstance(self.independent_variables, (str, bytes)):
            raise PDEInputError("independent_variables must be a sequence of names")
        if isinstance(self.dependent_fields, (str, bytes)):
            raise PDEInputError("dependent_fields must be a sequence of names")
        if isinstance(self.equations, DifferentialPolynomial):
            raise PDEInputError("equations must be a sequence, even for a single equation")
        independent = tuple(self.independent_variables)
        dependent = tuple(self.dependent_fields)
        equations = tuple(self.equations)
        if not independent or any(not isinstance(x, str) or not x.strip() for x in independent):
            raise PDEInputError("independent_variables must be non-empty names")
        if len(set(independent)) != len(independent):
            raise PDEInputError("independent variable names must be unique")
        if not dependent or any(not isinstance(x, str) or not x.strip() for x in dependent):
            raise PDEInputError("dependent_fields must be non-empty names")
        if len(set(dependent)) != len(dependent):
            raise PDEInputError("dependent field names must be unique")
        if not equations or any(not isinstance(eq, DifferentialPolynomial) for eq in equations):
            raise PDEInputError("a PDE system requires one or more differential-polynomial equations")
        if self.time_variable is not None and self.time_variable not in independent:
            raise PDEInputError("time_variable must be one of the independent variables")
        allowed_fields = set(dependent)
        for equation_index, equation in enumerate(equations):
            for field, multi in equation.jet_variables:
                if field not in allowed_fields:
                    raise PDEInputError(f"equation {equation_index} refers to undeclared field {field!r}")
                if len(multi) != len(independent):
                    raise PDEInputError(
                        f"equation {equation_index} contains a jet with the wrong derivative dimension"
                    )
        if not isinstance(self.label, str) or not self.label.strip():
            raise PDEInputError("label must be a non-empty string")
        object.__setattr__(self, "independent_variables", independent)
        object.__setattr__(self, "dependent_fields", dependent)
        object.__setattr__(self, "equations", equations)

    def to_payload(self) -> dict:
        return {
            "schema": "umsd.pde-system.v1",
            "independent_variables": list(self.independent_variables),
            "dependent_fields": list(self.dependent_fields),
            "time_variable": self.time_variable,
            "label": self.label,
            "equations": [equation.to_payload() for equation in self.equations],
        }

    @property
    def digest(self) -> str:
        encoded = json.dumps(self.to_payload(), sort_keys=True, separators=(",", ":"))
        return sha256(encoded.encode("utf-8")).hexdigest()

    def derivative(self, equation_index: int, independent_variable: str) -> DifferentialPolynomial:
        if isinstance(equation_index, bool) or not isinstance(equation_index, int):
            raise PDEInputError("equation_index must be an integer")
        if not 0 <= equation_index < len(self.equations):
            raise PDEInputError("equation_index is outside the PDE system")
        return self.equations[equation_index].differentiate(
            independent_variable, self.independent_variables
        )

    def verify_equation_identity(
        self, left: DifferentialPolynomial, right: DifferentialPolynomial
    ) -> bool:
        """Check exact identity after enforcing this system's field/jet schema."""
        if not isinstance(left, DifferentialPolynomial) or not isinstance(right, DifferentialPolynomial):
            raise PDEInputError("equation identity operands must be differential polynomials")
        allowed_fields = set(self.dependent_fields)
        for expression in (left, right):
            for field, multi in expression.jet_variables:
                if field not in allowed_fields:
                    raise PDEInputError(f"identity expression refers to undeclared field {field!r}")
                if len(multi) != len(self.independent_variables):
                    raise PDEInputError("identity expression contains a jet with the wrong derivative dimension")
        return (left - right).is_zero


def scalar_field(name: str, independent_variables: Sequence[str]) -> DifferentialPolynomial:
    return DifferentialPolynomial.variable(name, len(independent_variables))


def partial(
    field: str,
    independent_variables: Sequence[str],
    *variables: str,
) -> DifferentialPolynomial:
    """Return a field derivative, e.g. partial('u', ('t','x'), 'x','x')."""
    names = tuple(independent_variables)
    if not names or len(set(names)) != len(names):
        raise PDEInputError("independent_variables must be non-empty and unique")
    multi = [0] * len(names)
    for variable in variables:
        if variable not in names:
            raise PDEInputError(f"unknown independent variable {variable!r}")
        multi[names.index(variable)] += 1
    return DifferentialPolynomial.derivative(field, multi)


def linear_combination(
    terms: Sequence[tuple[Rational, DifferentialPolynomial]],
) -> DifferentialPolynomial:
    result = DifferentialPolynomial.constant(0)
    for coefficient, expression in terms:
        if not isinstance(expression, DifferentialPolynomial):
            raise PDEInputError("linear combination terms must contain differential polynomials")
        result = result + expression.scale(coefficient)
    return result
