"""Exact invariant-family comparison, independent of the chosen basis."""
from fractions import Fraction
import pytest

from umsd.invariant_families import (
    FAMILY_EQUIVALENT, FAMILY_NOT_EQUIVALENT, UNRESOLVED_FAMILY_BUDGET,
    canonicalize_invariant_family, compare_invariant_families,
)
from umsd.structure import StructureInputError


def test_same_subspace_with_different_bases_is_equivalent():
    # Left basis: span{x+y, x-y}; right basis: span{2x, 3y}.
    left = ({(1, 0): 1, (0, 1): 1}, {(1, 0): 1, (0, 1): -1})
    right = ({(1, 0): 2}, {(0, 1): 3})
    result = compare_invariant_families(left, ("A", "B"), right, ("charge", "mass"))
    assert result.status == FAMILY_EQUIVALENT
    assert result.left.rank == result.right.rank == 2
    assert result.variable_mapping == (("A", "charge"), ("B", "mass"))


def test_family_comparison_is_permutation_invariant():
    left = ({(2, 0): 1}, {(0, 2): 1})
    right = ({(0, 2): 7}, {(2, 0): -3})
    result = compare_invariant_families(left, ("x", "y"), right, ("q", "p"))
    assert result.status == FAMILY_EQUIVALENT
    assert result.variable_mapping == (("x", "q"), ("y", "p"))  # deterministic tie-break for symmetric axes


def test_distinct_subspaces_do_not_match():
    left = ({(1, 0): 1},)
    right = ({(0, 1): 1},)
    result = compare_invariant_families(left, ("x", "y"), right, ("a", "b"))
    # Axis permutation is allowed, so these one-dimensional spaces do match.
    assert result.status == FAMILY_EQUIVALENT
    altered = ({(1, 0): 1, (0, 1): 1},)
    result2 = compare_invariant_families(left, ("x", "y"), altered, ("a", "b"))
    assert result2.status == FAMILY_NOT_EQUIVALENT


def test_redundant_generators_and_rescaled_rows_do_not_change_span():
    minimal = ({(1, 0): 1}, {(0, 1): 1})
    redundant = (
        {(1, 0): Fraction(2, 3)},
        {(0, 1): -5},
        {(1, 0): 7, (0, 1): 9},
    )
    a = canonicalize_invariant_family(minimal, ("x", "y"))
    b = canonicalize_invariant_family(redundant, ("u", "v"))
    assert a.digest == b.digest
    assert a.rank == b.rank == 2


def test_budget_exhaustion_is_unresolved():
    family = ({(1, 0, 0, 0, 0, 0, 0, 0, 0): 1},)
    result = canonicalize_invariant_family(family, tuple(f"x{i}" for i in range(9)), max_permutations=100)
    assert result.status == UNRESOLVED_FAMILY_BUDGET
    assert result.digest is None


def test_empty_family_and_float_coefficients_are_rejected():
    with pytest.raises(StructureInputError, match="must not be empty"):
        canonicalize_invariant_family((), ("x",))
    with pytest.raises(StructureInputError, match="exact integers or fractions"):
        canonicalize_invariant_family(({(1,): 0.25},), ("x",))
