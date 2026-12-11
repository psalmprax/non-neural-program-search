"""Typed semantic metadata checks layered on exact system conjugacy.

This module checks declared variable dimensions/kinds and model-context tags
after the STRUCT-003 verifier has established a supplied rational linear
coordinate map. It is intentionally not an automatic ontology or unit parser.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

from .invariants import PolynomialVectorField
from .rational_budget import (
    ArithmeticOperationBudgetExceeded,
    CoefficientBitBudgetExceeded,
    ExactRationalBudget,
)
from .system_equivalence import (
    SYSTEM_EQUIVALENT,
    UNRESOLVED_BUDGET as SYSTEM_UNRESOLVED_EXPANSION_BUDGET,
    SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET,
    SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET,
    DEFAULT_MAX_ARITHMETIC_OPERATIONS,
    LinearSystemEquivalenceResult,
    verify_linear_conjugacy,
)

SI_BASE_DIMENSIONS = (
    "length",
    "mass",
    "time",
    "electric_current",
    "temperature",
    "amount_of_substance",
    "luminous_intensity",
)

SEMANTIC_METADATA_COMPATIBLE = "SEMANTIC_METADATA_COMPATIBLE"
SEMANTIC_METADATA_INCOMPATIBLE = "SEMANTIC_METADATA_INCOMPATIBLE"
DYNAMICAL_MAP_NOT_VERIFIED = "DYNAMICAL_MAP_NOT_VERIFIED"
DYNAMICAL_MAP_UNRESOLVED_BUDGET = "DYNAMICAL_MAP_UNRESOLVED_BUDGET"
SEMANTIC_METADATA_UNRESOLVED_BUDGET = "SEMANTIC_METADATA_UNRESOLVED_BUDGET"
SEMANTIC_METADATA_UNRESOLVED_ARITHMETIC_BUDGET = "SEMANTIC_METADATA_UNRESOLVED_ARITHMETIC_BUDGET"

DimensionSignature = tuple[Fraction, ...]


class SemanticEnvelopeInputError(ValueError):
    """Malformed model semantics or invalid exact semantic-check input."""


def _nonempty_text(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SemanticEnvelopeInputError(f"{label} must be a non-empty string")
    return value.strip()


def _normalize_tags(values: Sequence[str], label: str) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)):
        raise SemanticEnvelopeInputError(f"{label} must be a sequence of tag strings")
    try:
        tags = tuple(_nonempty_text(value, label) for value in values)
    except TypeError as exc:
        raise SemanticEnvelopeInputError(f"{label} must be a sequence of tag strings") from exc
    if len(set(tags)) != len(tags):
        raise SemanticEnvelopeInputError(f"{label} must not contain duplicate tags")
    return tuple(sorted(tags))


def _normalize_dimension(values: Sequence[int | Fraction]) -> DimensionSignature:
    if isinstance(values, (str, bytes)):
        raise SemanticEnvelopeInputError("dimension_exponents must be a sequence of seven rationals")
    try:
        raw = tuple(values)
    except TypeError as exc:
        raise SemanticEnvelopeInputError(
            "dimension_exponents must be a sequence of seven rationals"
        ) from exc
    if len(raw) != len(SI_BASE_DIMENSIONS):
        raise SemanticEnvelopeInputError(
            f"dimension_exponents must contain {len(SI_BASE_DIMENSIONS)} SI base exponents"
        )
    normalized = []
    for value in raw:
        if isinstance(value, bool) or not isinstance(value, (int, Fraction)):
            raise SemanticEnvelopeInputError(
                "dimension exponents must be exact integers or fractions"
            )
        normalized.append(Fraction(value))
    return tuple(normalized)


@dataclass(frozen=True)
class SemanticVariable:
    """User-declared meaning and units for one state variable.

    dimension_exponents follow SI_BASE_DIMENSIONS. unit_to_si_scale is the
    positive exact scale converting one numeric unit into the corresponding
    SI-unit magnitude. quantity_kind is a caller-declared identifier (a future controlled vocabulary
    can standardize these tags); UMSD does not infer natural-language meanings.
    """

    name: str
    quantity_kind: str
    dimension_exponents: DimensionSignature
    unit_label: str
    unit_to_si_scale: Fraction = Fraction(1)

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _nonempty_text(self.name, "name"))
        object.__setattr__(
            self, "quantity_kind", _nonempty_text(self.quantity_kind, "quantity_kind")
        )
        object.__setattr__(self, "unit_label", _nonempty_text(self.unit_label, "unit_label"))
        object.__setattr__(
            self, "dimension_exponents", _normalize_dimension(self.dimension_exponents)
        )
        scale = self.unit_to_si_scale
        if isinstance(scale, bool) or not isinstance(scale, (int, Fraction)):
            raise SemanticEnvelopeInputError(
                "unit_to_si_scale must be an exact integer or fraction"
            )
        scale = Fraction(scale)
        if scale <= 0:
            raise SemanticEnvelopeInputError("unit_to_si_scale must be positive")
        object.__setattr__(self, "unit_to_si_scale", scale)


@dataclass(frozen=True)
class SemanticModelEnvelope:
    """Declared semantic boundary for one polynomial dynamical model.

    The independent time coordinate has its own unit label and positive exact
    scale to SI. Since the dynamical verifier does not rescale time, source and
    target time scales must match. Assumption, constraint, forcing, parameter,
    admissible-state and boundary fields are opaque stable identifiers, not
    free-text equivalence claims. Their equality is checked exactly; the
    module does not interpret them. Different domain labels are provenance.
    """

    model_id: str
    domain: str
    variables: tuple[SemanticVariable, ...]
    time_unit_label: str = "s"
    time_unit_to_si_scale: Fraction = Fraction(1)
    assumption_tags: tuple[str, ...] = ()
    constraint_tags: tuple[str, ...] = ()
    forcing_tags: tuple[str, ...] = ()
    parameter_tags: tuple[str, ...] = ()
    admissible_state_tags: tuple[str, ...] = ()
    boundary_condition_tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "model_id", _nonempty_text(self.model_id, "model_id"))
        object.__setattr__(self, "domain", _nonempty_text(self.domain, "domain"))
        object.__setattr__(
            self, "time_unit_label", _nonempty_text(self.time_unit_label, "time_unit_label")
        )
        time_scale = self.time_unit_to_si_scale
        if isinstance(time_scale, bool) or not isinstance(time_scale, (int, Fraction)):
            raise SemanticEnvelopeInputError(
                "time_unit_to_si_scale must be an exact integer or fraction"
            )
        time_scale = Fraction(time_scale)
        if time_scale <= 0:
            raise SemanticEnvelopeInputError("time_unit_to_si_scale must be positive")
        object.__setattr__(self, "time_unit_to_si_scale", time_scale)
        if isinstance(self.variables, (str, bytes)):
            raise SemanticEnvelopeInputError("variables must be a sequence of SemanticVariable values")
        try:
            variables = tuple(self.variables)
        except TypeError as exc:
            raise SemanticEnvelopeInputError(
                "variables must be a sequence of SemanticVariable values"
            ) from exc
        if not variables or any(not isinstance(item, SemanticVariable) for item in variables):
            raise SemanticEnvelopeInputError(
                "variables must contain at least one SemanticVariable"
            )
        names = tuple(item.name for item in variables)
        if len(set(names)) != len(names):
            raise SemanticEnvelopeInputError("semantic variable names must be unique")
        object.__setattr__(self, "variables", variables)
        for field_name in (
            "assumption_tags",
            "constraint_tags",
            "forcing_tags",
            "parameter_tags",
            "admissible_state_tags",
            "boundary_condition_tags",
        ):
            object.__setattr__(
                self, field_name, _normalize_tags(getattr(self, field_name), field_name)
            )

    def validate_for(self, field: PolynomialVectorField) -> None:
        if not isinstance(field, PolynomialVectorField):
            raise SemanticEnvelopeInputError("field must be a PolynomialVectorField")
        declared = {variable.name for variable in self.variables}
        expected = set(field.variables)
        if declared != expected:
            raise SemanticEnvelopeInputError(
                "semantic variable names must match the vector-field variables exactly"
            )


@dataclass(frozen=True)
class SemanticCorrespondenceResult:
    """Combined exact dynamical and conservative semantic-metadata verdict."""

    status: str
    system_verification: LinearSystemEquivalenceResult
    source_model_id: str
    target_model_id: str
    source_domain: str
    target_domain: str
    mapping_edges: tuple[tuple[str, str, Fraction], ...]
    si_transformation_matrix: tuple[tuple[Fraction, ...], ...] | None
    dimension_mismatches: tuple[
        tuple[str, str, DimensionSignature, DimensionSignature], ...
    ]
    quantity_kind_mismatches: tuple[tuple[str, str, str, str], ...]
    context_mismatches: tuple[
        tuple[str, tuple[str, ...], tuple[str, ...]], ...
    ]
    time_unit_mismatch: tuple[str, str, Fraction, Fraction] | None
    complete: bool
    scope: str
    reason: str
    max_coefficient_bits: int = 16_384
    largest_coefficient_bits: int = 0
    max_arithmetic_operations: int = DEFAULT_MAX_ARITHMETIC_OPERATIONS
    arithmetic_operations: int = 0


def adjudicate_semantic_correspondence(
    source: PolynomialVectorField,
    target: PolynomialVectorField,
    transformation_matrix: Sequence[Sequence[int | Fraction]],
    source_semantics: SemanticModelEnvelope,
    target_semantics: SemanticModelEnvelope,
    *,
    max_intermediate_terms: int = 100_000,
    max_coefficient_bits: int = 16_384,
    max_arithmetic_operations: int = DEFAULT_MAX_ARITHMETIC_OPERATIONS,
) -> SemanticCorrespondenceResult:
    """Verify dynamics, then check explicit dimension/kind/context metadata.

    A passing result means only that:
    1. STRUCT-003 exactly verified F(Ay)=A G(y) over Q;
    2. every nonzero A[i,j] connects variables with identical declared
       physical dimensions and quantity_kind tags; and
    3. the opaque assumption, constraint, forcing, parameter, admissible-state
       and boundary tags match.

    It does not prove that the tags are true, that two domain theories are
    physically interchangeable, or that the mathematical model is complete.
    State-variable unit labels may differ; unit_to_si_scale is used to report
    the induced map in SI-scaled coordinates. Because STRUCT-003 does not
    support time rescaling, both models must declare the same positive
    time-unit-to-SI scale. A different time scale is explicitly incompatible.
    This is metadata compatibility, not a physical equivalence certificate.
    """
    if not isinstance(source_semantics, SemanticModelEnvelope) or not isinstance(
        target_semantics, SemanticModelEnvelope
    ):
        raise SemanticEnvelopeInputError(
            "source_semantics and target_semantics must be SemanticModelEnvelope instances"
        )
    source_semantics.validate_for(source)
    target_semantics.validate_for(target)
    if (
        isinstance(max_arithmetic_operations, bool)
        or not isinstance(max_arithmetic_operations, int)
        or max_arithmetic_operations < 1
    ):
        raise SemanticEnvelopeInputError(
            "max_arithmetic_operations must be a positive integer"
        )

    system_result = verify_linear_conjugacy(
        source,
        target,
        transformation_matrix,
        max_intermediate_terms=max_intermediate_terms,
        max_coefficient_bits=max_coefficient_bits,
        max_arithmetic_operations=max_arithmetic_operations,
    )
    scope = (
        "exact polynomial vector-field conjugacy plus declared SI-dimension, "
        "quantity-kind and opaque model-context compatibility; not full physical equivalence"
    )
    if system_result.status != SYSTEM_EQUIVALENT:
        unresolved = system_result.status in (
            SYSTEM_UNRESOLVED_EXPANSION_BUDGET,
            SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET,
            SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET,
        )
        return SemanticCorrespondenceResult(
            status=(
                DYNAMICAL_MAP_UNRESOLVED_BUDGET
                if unresolved
                else DYNAMICAL_MAP_NOT_VERIFIED
            ),
            system_verification=system_result,
            source_model_id=source_semantics.model_id,
            target_model_id=target_semantics.model_id,
            source_domain=source_semantics.domain,
            target_domain=target_semantics.domain,
            mapping_edges=(),
            si_transformation_matrix=None,
            dimension_mismatches=(),
            quantity_kind_mismatches=(),
            context_mismatches=(),
            time_unit_mismatch=None,
            complete=system_result.complete,
            scope=scope,
            reason=(
                "semantic compatibility was not adjudicated because the exact dynamical "
                f"map was not verified or resolved: {system_result.status}"
            ),
            max_coefficient_bits=max_coefficient_bits,
            largest_coefficient_bits=system_result.largest_coefficient_bits,
            max_arithmetic_operations=max_arithmetic_operations,
            arithmetic_operations=system_result.arithmetic_operations,
        )

    source_by_name = {item.name: item for item in source_semantics.variables}
    target_by_name = {item.name: item for item in target_semantics.variables}
    source_order = tuple(source_by_name[name] for name in source.variables)
    target_order = tuple(target_by_name[name] for name in target.variables)

    try:
        semantic_budget = ExactRationalBudget(
            max_coefficient_bits=max_coefficient_bits,
            max_arithmetic_operations=max_arithmetic_operations,
        )
    except ValueError as exc:
        raise SemanticEnvelopeInputError(str(exc)) from exc

    largest_coefficient_bits = system_result.largest_coefficient_bits

    def check_coefficient(value: Fraction | int) -> Fraction:
        rational = semantic_budget.check(value)
        nonlocal largest_coefficient_bits
        largest_coefficient_bits = max(
            largest_coefficient_bits,
            semantic_budget.largest_coefficient_bits,
        )
        return rational

    edges: list[tuple[str, str, Fraction]] = []
    dimension_mismatches = []
    kind_mismatches = []
    si_matrix: list[tuple[Fraction, ...]] = []

    try:
        for row_index, source_variable in enumerate(source_order):
            si_row = []
            for column_index, target_variable in enumerate(target_order):
                coefficient = system_result.transformation_matrix[row_index][column_index]
                check_coefficient(source_variable.unit_to_si_scale)
                check_coefficient(target_variable.unit_to_si_scale)
                check_coefficient(coefficient)
                scaled_product = semantic_budget.multiply(
                    source_variable.unit_to_si_scale,
                    coefficient,
                )
                si_coefficient = semantic_budget.divide(
                    scaled_product,
                    target_variable.unit_to_si_scale,
                )
                si_row.append(check_coefficient(si_coefficient))
                if not coefficient:
                    continue
                edges.append((source_variable.name, target_variable.name, coefficient))
                if source_variable.dimension_exponents != target_variable.dimension_exponents:
                    dimension_mismatches.append(
                        (
                            source_variable.name,
                            target_variable.name,
                            source_variable.dimension_exponents,
                            target_variable.dimension_exponents,
                        )
                    )
                if source_variable.quantity_kind != target_variable.quantity_kind:
                    kind_mismatches.append(
                        (
                            source_variable.name,
                            target_variable.name,
                            source_variable.quantity_kind,
                            target_variable.quantity_kind,
                        )
                    )
            si_matrix.append(tuple(si_row))
    except CoefficientBitBudgetExceeded:
        return SemanticCorrespondenceResult(
            status=SEMANTIC_METADATA_UNRESOLVED_BUDGET,
            system_verification=system_result,
            source_model_id=source_semantics.model_id,
            target_model_id=target_semantics.model_id,
            source_domain=source_semantics.domain,
            target_domain=target_semantics.domain,
            mapping_edges=(),
            si_transformation_matrix=None,
            dimension_mismatches=(),
            quantity_kind_mismatches=(),
            context_mismatches=(),
            time_unit_mismatch=None,
            complete=False,
            scope=scope,
            reason=(
                "the SI-scaled semantic coordinate matrix exceeded "
                "max_coefficient_bits; no semantic metadata verdict was produced"
            ),
            max_coefficient_bits=max_coefficient_bits,
            largest_coefficient_bits=max(
                largest_coefficient_bits,
                semantic_budget.largest_coefficient_bits,
            ),
            max_arithmetic_operations=max_arithmetic_operations,
            arithmetic_operations=semantic_budget.arithmetic_operations,
        )
    except ArithmeticOperationBudgetExceeded:
        return SemanticCorrespondenceResult(
            status=SEMANTIC_METADATA_UNRESOLVED_ARITHMETIC_BUDGET,
            system_verification=system_result,
            source_model_id=source_semantics.model_id,
            target_model_id=target_semantics.model_id,
            source_domain=source_semantics.domain,
            target_domain=target_semantics.domain,
            mapping_edges=(),
            si_transformation_matrix=None,
            dimension_mismatches=(),
            quantity_kind_mismatches=(),
            context_mismatches=(),
            time_unit_mismatch=None,
            complete=False,
            scope=scope,
            reason=(
                "SI-scaled semantic coordinate computation exceeded "
                "max_arithmetic_operations; no metadata verdict was produced"
            ),
            max_coefficient_bits=max_coefficient_bits,
            largest_coefficient_bits=max(
                largest_coefficient_bits,
                semantic_budget.largest_coefficient_bits,
            ),
            max_arithmetic_operations=max_arithmetic_operations,
            arithmetic_operations=semantic_budget.arithmetic_operations,
        )

    context_mismatches = []
    for field_name in (
        "assumption_tags",
        "constraint_tags",
        "forcing_tags",
        "parameter_tags",
        "admissible_state_tags",
        "boundary_condition_tags",
    ):
        source_tags = getattr(source_semantics, field_name)
        target_tags = getattr(target_semantics, field_name)
        if source_tags != target_tags:
            context_mismatches.append((field_name, source_tags, target_tags))

    time_unit_mismatch = None
    if source_semantics.time_unit_to_si_scale != target_semantics.time_unit_to_si_scale:
        time_unit_mismatch = (
            source_semantics.time_unit_label,
            target_semantics.time_unit_label,
            source_semantics.time_unit_to_si_scale,
            target_semantics.time_unit_to_si_scale,
        )

    incompatible = bool(
        dimension_mismatches or kind_mismatches or context_mismatches or time_unit_mismatch
    )
    return SemanticCorrespondenceResult(
        status=(
            SEMANTIC_METADATA_INCOMPATIBLE
            if incompatible
            else SEMANTIC_METADATA_COMPATIBLE
        ),
        system_verification=system_result,
        source_model_id=source_semantics.model_id,
        target_model_id=target_semantics.model_id,
        source_domain=source_semantics.domain,
        target_domain=target_semantics.domain,
        mapping_edges=tuple(edges),
        si_transformation_matrix=(
            None if dimension_mismatches else tuple(si_matrix)
        ),
        dimension_mismatches=tuple(dimension_mismatches),
        quantity_kind_mismatches=tuple(kind_mismatches),
        context_mismatches=tuple(context_mismatches),
        time_unit_mismatch=time_unit_mismatch,
        complete=True,
        scope=scope,
        reason=(
            "exact dynamical map passed and all declared semantic metadata checks matched"
            if not incompatible
            else "the exact dynamical map passed, but one or more declared semantic metadata checks failed"
        ),
        max_coefficient_bits=max_coefficient_bits,
        largest_coefficient_bits=largest_coefficient_bits,
        max_arithmetic_operations=max_arithmetic_operations,
        arithmetic_operations=semantic_budget.arithmetic_operations,
    )
