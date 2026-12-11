"""Shared exact-rational resource accounting for proof-producing UMSD gates.

The bit ceiling bounds every rational input and intermediate. The operation
ceiling independently bounds the number of arithmetic operations. Both
limits fail closed through explicit unresolved outcomes at their call sites.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


class RationalBudgetExceeded(RuntimeError):
    """Base class for an exact-rational resource limit being exhausted."""


class CoefficientBitBudgetExceeded(RationalBudgetExceeded):
    """A rational numerator or denominator exceeded the configured bit cap."""


class ArithmeticOperationBudgetExceeded(RationalBudgetExceeded):
    """The configured exact-rational arithmetic operation count was exceeded."""


@dataclass
class ExactRationalBudget:
    """Track exact rational size and arithmetic work for one proof attempt."""

    max_coefficient_bits: int = 16_384
    max_arithmetic_operations: int = 1_000_000
    largest_coefficient_bits: int = 0
    arithmetic_operations: int = 0

    def __post_init__(self) -> None:
        if (
            isinstance(self.max_coefficient_bits, bool)
            or not isinstance(self.max_coefficient_bits, int)
            or self.max_coefficient_bits < 1
        ):
            raise ValueError("max_coefficient_bits must be a positive integer")
        if (
            isinstance(self.max_arithmetic_operations, bool)
            or not isinstance(self.max_arithmetic_operations, int)
            or self.max_arithmetic_operations < 1
        ):
            raise ValueError("max_arithmetic_operations must be a positive integer")

    def check(self, value: int | Fraction) -> Fraction:
        """Normalize and check one exact rational without spending an operation."""
        if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
            raise TypeError("exact rational arithmetic accepts only integers or Fractions")
        rational = Fraction(value)
        bits = max(
            abs(rational.numerator).bit_length(),
            rational.denominator.bit_length(),
        )
        self.largest_coefficient_bits = max(self.largest_coefficient_bits, bits)
        if bits > self.max_coefficient_bits:
            raise CoefficientBitBudgetExceeded(
                f"rational coefficient requires {bits} bits; "
                f"limit is {self.max_coefficient_bits}"
            )
        return rational

    def check_row(
        self,
        row: tuple[tuple[int | Fraction, ...], int | Fraction, bool],
    ) -> None:
        """Check all rational coefficients and the bound in an inequality row.

        The Boolean strictness flag is metadata, not an arithmetic operand.
        """
        coefficients, bound, _strict = row
        for value in coefficients:
            self.check(value)
        self.check(bound)

    def _begin_operation(self) -> None:
        self.arithmetic_operations += 1
        if self.arithmetic_operations > self.max_arithmetic_operations:
            raise ArithmeticOperationBudgetExceeded(
                "exact-rational arithmetic operation budget exceeded"
            )

    def add(self, left: int | Fraction, right: int | Fraction) -> Fraction:
        left_value = self.check(left)
        right_value = self.check(right)
        self._begin_operation()
        return self.check(left_value + right_value)

    def subtract(self, left: int | Fraction, right: int | Fraction) -> Fraction:
        left_value = self.check(left)
        right_value = self.check(right)
        self._begin_operation()
        return self.check(left_value - right_value)

    def multiply(self, left: int | Fraction, right: int | Fraction) -> Fraction:
        left_value = self.check(left)
        right_value = self.check(right)
        self._begin_operation()
        return self.check(left_value * right_value)

    def divide(self, numerator: int | Fraction, denominator: int | Fraction) -> Fraction:
        numerator_value = self.check(numerator)
        denominator_value = self.check(denominator)
        if not denominator_value:
            raise ZeroDivisionError("exact-rational division by zero")
        self._begin_operation()
        return self.check(numerator_value / denominator_value)

    def negate(self, value: int | Fraction) -> Fraction:
        rational = self.check(value)
        self._begin_operation()
        return self.check(-rational)

    def sum(self, values) -> Fraction:
        """Add values left-to-right so every intermediate is accounted for."""
        total = Fraction(0)
        for value in values:
            total = self.add(total, value)
        return total

    def metrics(self) -> dict[str, int]:
        """Return immutable-by-convention resource metrics for result payloads."""
        return {
            "max_coefficient_bits": self.max_coefficient_bits,
            "largest_coefficient_bits": self.largest_coefficient_bits,
            "max_arithmetic_operations": self.max_arithmetic_operations,
            "arithmetic_operations": self.arithmetic_operations,
        }
