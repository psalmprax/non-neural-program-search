"""Exact bounded discovery of polynomial first integrals for rational vector fields.

This is the first UMSD research primitive. It searches for polynomial invariants
I(x) of a declared autonomous polynomial vector field F(x), satisfying

    L_F I = sum_i (dI/dx_i) F_i = 0

as an exact polynomial identity over Q. Candidate coefficients are solved by
exact Gaussian elimination over fractions.Fraction; no floating-point fit is
used. The search is complete only inside the explicitly declared degree and
resource bounds. A negative result is never a claim that no invariant exists
outside that bounded polynomial ansatz.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import combinations_with_replacement
import json
from math import comb
from types import MappingProxyType
from typing import Mapping, Sequence, TypeAlias

Monomial: TypeAlias = tuple[int, ...]
Rational: TypeAlias = int | Fraction
Polynomial: TypeAlias = Mapping[Monomial, Rational]

FOUND = "FOUND"
NO_INVARIANT_IN_BOUNDED_ANSATZ = "NO_INVARIANT_IN_BOUNDED_ANSATZ"
UNRESOLVED_BUDGET = "UNRESOLVED_BUDGET"


class UMSDInputError(ValueError):
    """Malformed or inexact input to a UMSD mathematical primitive."""


@dataclass(frozen=True)
class PolynomialVectorField:
    """An autonomous polynomial vector field with exact rational coefficients.

    components[i] is the polynomial for d(variables[i])/dt. A polynomial
    maps exponent tuples to integer or Fraction coefficients. For example,
    {(1, 0): -2, (0, 1): Fraction(1, 3)} means
    -2*x0 + x1/3.

    Floating-point coefficients are deliberately rejected: exact identity
    discovery must not silently turn an approximate fit into a proof.
    """

    variables: tuple[str, ...]
    components: tuple[Polynomial, ...]

    def __post_init__(self) -> None:
        if isinstance(self.variables, (str, bytes)):
            raise UMSDInputError("variables must be a sequence of names, not a string")
        variables = tuple(self.variables)
        if not variables or any(not isinstance(name, str) or not name.strip() for name in variables):
            raise UMSDInputError("variables must be non-empty names")
        if len(set(variables)) != len(variables):
            raise UMSDInputError("variable names must be unique")
        components = tuple(self.components)
        if len(components) != len(variables):
            raise UMSDInputError("one polynomial component is required per state variable")
        clean_components: list[Mapping[Monomial, Fraction]] = []
        for component_index, polynomial in enumerate(components):
            if not isinstance(polynomial, Mapping):
                raise UMSDInputError(
                    f"component {component_index} must be a monomial-to-coefficient mapping"
                )
            clean: dict[Monomial, Fraction] = {}
            for raw_monomial, raw_coefficient in polynomial.items():
                if not isinstance(raw_monomial, tuple) or len(raw_monomial) != len(variables):
                    raise UMSDInputError(
                        "each monomial must be a tuple with one exponent per variable"
                    )
                powers: list[int] = []
                for power in raw_monomial:
                    if isinstance(power, bool) or not isinstance(power, int) or power < 0:
                        raise UMSDInputError("monomial exponents must be non-negative integers")
                    powers.append(power)
                if isinstance(raw_coefficient, bool) or not isinstance(
                    raw_coefficient, (int, Fraction)
                ):
                    raise UMSDInputError(
                        "coefficients must be exact integers or fractions; floats are not accepted"
                    )
                coefficient = Fraction(raw_coefficient)
                if coefficient:
                    monomial = tuple(powers)
                    clean[monomial] = clean.get(monomial, Fraction(0)) + coefficient
            clean_components.append(
                MappingProxyType({m: c for m, c in clean.items() if c})
            )
        object.__setattr__(self, "variables", variables)
        object.__setattr__(self, "components", tuple(clean_components))

    @property
    def dimension(self) -> int:
        return len(self.variables)

    @property
    def maximum_degree(self) -> int:
        return max((sum(m) for p in self.components for m in p), default=0)


@dataclass(frozen=True)
class PolynomialInvariant:
    """A non-constant polynomial first integral, normalized over Q."""

    terms: tuple[tuple[Monomial, Fraction], ...]
    digest: str

    def as_dict(self) -> dict[Monomial, Fraction]:
        return dict(self.terms)

    def to_payload(self) -> dict:
        return {
            "terms": [
                {
                    "powers": list(monomial),
                    "coefficient": [coefficient.numerator, coefficient.denominator],
                }
                for monomial, coefficient in self.terms
            ],
            "digest": self.digest,
        }

    def to_expression(self, variables: Sequence[str]) -> str:
        if isinstance(variables, (str, bytes)) or not variables:
            raise UMSDInputError("variables must be a non-empty sequence of names")
        if any(len(monomial) != len(variables) for monomial, _ in self.terms):
            raise UMSDInputError("expression variable count does not match invariant dimension")
        pieces: list[str] = []
        for monomial, coefficient in self.terms:
            factors = []
            for name, power in zip(variables, monomial):
                if power == 1:
                    factors.append(name)
                elif power > 1:
                    factors.append(f"{name}^{power}")
            variable_part = "*".join(factors) if factors else "1"
            if coefficient.denominator == 1:
                coeff_text = str(coefficient.numerator)
            else:
                coeff_text = f"({coefficient.numerator}/{coefficient.denominator})"
            pieces.append(f"{coeff_text}*{variable_part}")
        return " + ".join(pieces) if pieces else "0"


@dataclass(frozen=True)
class InvariantDiscoveryResult:
    status: str
    candidates: tuple[PolynomialInvariant, ...]
    max_degree: int
    monomial_count: int
    equation_count: int
    complete: bool
    scope: str
    reason: str

    def to_payload(self) -> dict:
        return {
            "status": self.status,
            "candidates": [candidate.to_payload() for candidate in self.candidates],
            "max_degree": self.max_degree,
            "monomial_count": self.monomial_count,
            "equation_count": self.equation_count,
            "complete": self.complete,
            "scope": self.scope,
            "reason": self.reason,
        }


def _monomial_count(dimension: int, max_degree: int) -> int:
    # Number of non-constant monomials in n variables of total degree <= d.
    return comb(dimension + max_degree, max_degree) - 1


def _monomial_basis(dimension: int, max_degree: int) -> tuple[Monomial, ...]:
    # Combinations-with-replacement enumerate exponent vectors directly. A
    # Cartesian product would visit (degree + 1)**dimension tuples just to
    # retain a much smaller simplex of valid monomials.
    basis = []
    for degree in range(1, max_degree + 1):
        for selected in combinations_with_replacement(range(dimension), degree):
            powers = [0] * dimension
            for index in selected:
                powers[index] += 1
            basis.append(tuple(powers))
    return tuple(basis)


def _add_term(
    target: dict[Monomial, Fraction],
    monomial: Monomial,
    coefficient: Fraction,
) -> None:
    if coefficient:
        updated = target.get(monomial, Fraction(0)) + coefficient
        if updated:
            target[monomial] = updated
        else:
            target.pop(monomial, None)


def _lie_derivative_of_monomial(
    monomial: Monomial,
    field: PolynomialVectorField,
) -> dict[Monomial, Fraction]:
    """Compute L_F(x^alpha) exactly for one basis monomial."""
    result: dict[Monomial, Fraction] = {}
    for variable_index, exponent in enumerate(monomial):
        if exponent == 0:
            continue
        reduced = list(monomial)
        reduced[variable_index] -= 1
        reduced_monomial = tuple(reduced)
        for field_monomial, field_coefficient in field.components[variable_index].items():
            output_monomial = tuple(a + b for a, b in zip(reduced_monomial, field_monomial))
            _add_term(result, output_monomial, Fraction(exponent) * field_coefficient)
    return result


def _rref_nullspace(matrix: list[list[Fraction]], n_columns: int) -> list[list[Fraction]]:
    """Return a deterministic rational basis for the nullspace of a matrix."""
    if not matrix:
        return [
            [Fraction(int(i == j)) for i in range(n_columns)]
            for j in range(n_columns)
        ]
    a = [row[:] for row in matrix]
    pivot_columns: list[int] = []
    pivot_row = 0
    n_rows = len(a)
    for column in range(n_columns):
        selected = next((r for r in range(pivot_row, n_rows) if a[r][column]), None)
        if selected is None:
            continue
        a[pivot_row], a[selected] = a[selected], a[pivot_row]
        pivot = a[pivot_row][column]
        a[pivot_row] = [value / pivot for value in a[pivot_row]]
        for row_index in range(n_rows):
            if row_index == pivot_row:
                continue
            factor = a[row_index][column]
            if factor:
                a[row_index] = [
                    value - factor * pivot_value
                    for value, pivot_value in zip(a[row_index], a[pivot_row])
                ]
        pivot_columns.append(column)
        pivot_row += 1
        if pivot_row == n_rows:
            break
    pivot_set = set(pivot_columns)
    free_columns = [column for column in range(n_columns) if column not in pivot_set]
    basis: list[list[Fraction]] = []
    for free_column in free_columns:
        vector = [Fraction(0) for _ in range(n_columns)]
        vector[free_column] = Fraction(1)
        for row_index, pivot_column in enumerate(pivot_columns):
            vector[pivot_column] = -a[row_index][free_column]
        first = next(value for value in vector if value)
        vector = [value / first for value in vector]
        basis.append(vector)
    return basis


def _candidate_from_vector(
    basis: tuple[Monomial, ...],
    vector: Sequence[Fraction],
) -> PolynomialInvariant:
    terms = tuple(
        (monomial, coefficient)
        for monomial, coefficient in zip(basis, vector)
        if coefficient
    )
    canonical = [
        {
            "powers": list(monomial),
            "numerator": coefficient.numerator,
            "denominator": coefficient.denominator,
        }
        for monomial, coefficient in terms
    ]
    digest = sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return PolynomialInvariant(terms=terms, digest=digest)


def verify_polynomial_invariant(
    field: PolynomialVectorField,
    invariant: PolynomialInvariant | Mapping[Monomial, Rational],
) -> bool:
    """Independently verify L_F I == 0 by direct exact differentiation.

    This checker does not use the discovery matrix or its nullspace routine.
    It recomputes every partial derivative and multiplies it by the matching
    vector-field component, collecting exact rational coefficients.
    """
    if isinstance(invariant, PolynomialInvariant):
        polynomial = invariant.as_dict()
    elif isinstance(invariant, Mapping):
        polynomial = {}
        for monomial, coefficient in invariant.items():
            if not isinstance(monomial, tuple) or len(monomial) != field.dimension:
                return False
            if any(
                isinstance(power, bool) or not isinstance(power, int) or power < 0
                for power in monomial
            ):
                return False
            if isinstance(coefficient, bool) or not isinstance(coefficient, (int, Fraction)):
                return False
            value = Fraction(coefficient)
            if value:
                polynomial[monomial] = value
    else:
        return False

    derivative: dict[Monomial, Fraction] = {}
    for state_index, component in enumerate(field.components):
        for invariant_monomial, invariant_coefficient in polynomial.items():
            exponent = invariant_monomial[state_index]
            if exponent == 0:
                continue
            reduced = list(invariant_monomial)
            reduced[state_index] -= 1
            reduced_tuple = tuple(reduced)
            partial_coefficient = invariant_coefficient * exponent
            for field_monomial, field_coefficient in component.items():
                product_monomial = tuple(a + b for a, b in zip(reduced_tuple, field_monomial))
                contribution = partial_coefficient * field_coefficient
                updated = derivative.get(product_monomial, Fraction(0)) + contribution
                if updated:
                    derivative[product_monomial] = updated
                else:
                    derivative.pop(product_monomial, None)
    return not derivative


def discover_polynomial_invariants(
    field: PolynomialVectorField,
    *,
    max_degree: int = 2,
    max_monomials: int = 256,
    max_equations: int = 4096,
) -> InvariantDiscoveryResult:
    """Find a basis of non-constant polynomial first integrals up to max_degree.

    The unknown coefficients of I are linear because the vector field is fixed.
    The identity L_F I = 0 therefore becomes a homogeneous rational linear
    system. All arithmetic and rank decisions are exact.

    NO_INVARIANT_IN_BOUNDED_ANSATZ means no non-constant polynomial invariant
    was found among the monomials of total degree 1..max_degree. It does not
    rule out higher-degree, rational, logarithmic, non-polynomial, time-dependent,
    non-autonomous, or approximate invariants.
    """
    for value, name, minimum in (
        (max_degree, "max_degree", 1),
        (max_monomials, "max_monomials", 1),
        (max_equations, "max_equations", 1),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise UMSDInputError(f"{name} must be an integer >= {minimum}")

    expected_monomials = _monomial_count(field.dimension, max_degree)
    scope = f"autonomous rational polynomial invariants of total degree 1..{max_degree}"
    if expected_monomials > max_monomials:
        return InvariantDiscoveryResult(
            status=UNRESOLVED_BUDGET,
            candidates=(),
            max_degree=max_degree,
            monomial_count=expected_monomials,
            equation_count=0,
            complete=False,
            scope=scope,
            reason=(
                f"basis requires {expected_monomials} monomials, "
                f"exceeding max_monomials={max_monomials}"
            ),
        )

    basis = _monomial_basis(field.dimension, max_degree)
    lie_columns = []
    row_set: set[Monomial] = set()
    for monomial in basis:
        column = _lie_derivative_of_monomial(monomial, field)
        lie_columns.append(column)
        row_set.update(column)
        if len(row_set) > max_equations:
            return InvariantDiscoveryResult(
                status=UNRESOLVED_BUDGET,
                candidates=(),
                max_degree=max_degree,
                monomial_count=len(basis),
                equation_count=len(row_set),
                complete=False,
                scope=scope,
                reason=f"Lie-derivative system exceeds max_equations={max_equations}",
            )
    row_monomials = sorted(row_set)

    row_index = {monomial: index for index, monomial in enumerate(row_monomials)}
    matrix = [[Fraction(0) for _ in basis] for _ in row_monomials]
    for column_index, column in enumerate(lie_columns):
        for monomial, coefficient in column.items():
            matrix[row_index[monomial]][column_index] = coefficient

    nullspace = _rref_nullspace(matrix, len(basis))
    candidates = tuple(_candidate_from_vector(basis, vector) for vector in nullspace)
    if not all(verify_polynomial_invariant(field, candidate) for candidate in candidates):
        raise ArithmeticError(
            "discovered candidate failed independent exact invariant verification"
        )

    return InvariantDiscoveryResult(
        status=FOUND if candidates else NO_INVARIANT_IN_BOUNDED_ANSATZ,
        candidates=candidates,
        max_degree=max_degree,
        monomial_count=len(basis),
        equation_count=len(row_monomials),
        complete=True,
        scope=scope,
        reason=(
            f"found {len(candidates)} basis invariant(s) in the declared finite polynomial ansatz"
            if candidates else
            "the exact nullspace is trivial in the declared finite polynomial ansatz; "
            "no broader absence claim is made"
        ),
    )
