"""Tests for the typed semantic envelope layered on exact system conjugacy."""
from fractions import Fraction

import pytest

from umsd.invariants import PolynomialVectorField
from umsd.semantic_envelope import (
    DYNAMICAL_MAP_NOT_VERIFIED,
    DYNAMICAL_MAP_UNRESOLVED_BUDGET,
    SEMANTIC_METADATA_COMPATIBLE,
    SEMANTIC_METADATA_INCOMPATIBLE,
    SEMANTIC_METADATA_UNRESOLVED_ARITHMETIC_BUDGET,
    SemanticModelEnvelope,
    SemanticEnvelopeInputError,
    SemanticVariable,
    adjudicate_semantic_correspondence,
)

ZERO = (0, 0, 0, 0, 0, 0, 0)
LENGTH = (1, 0, 0, 0, 0, 0, 0)
TIME = (0, 0, 1, 0, 0, 0, 0)
VELOCITY = (1, 0, -1, 0, 0, 0, 0)
ENERGY = (2, 1, -2, 0, 0, 0, 0)


def one_dimensional_decay(variable, rate=2):
    return PolynomialVectorField(
        variables=(variable,),
        components=({(1,): -rate},),
    )


def semantics(
    model_id,
    domain,
    variable,
    kind="position",
    dimensions=LENGTH,
    unit="m",
    unit_scale=Fraction(1),
    assumptions=("autonomous", "closed"),
    constraints=("unconstrained",),
    forcing=("zero_forcing",),
    parameters=(),
    admissible_states=(),
    boundary=("no_boundary",),
    time_unit="s",
    time_scale=Fraction(1),
):
    return SemanticModelEnvelope(
        model_id=model_id,
        domain=domain,
        variables=(
            SemanticVariable(
                name=variable,
                quantity_kind=kind,
                dimension_exponents=dimensions,
                unit_label=unit,
                unit_to_si_scale=unit_scale,
            ),
        ),
        time_unit_label=time_unit,
        time_unit_to_si_scale=time_scale,
        assumption_tags=assumptions,
        constraint_tags=constraints,
        forcing_tags=forcing,
        parameter_tags=parameters,
        admissible_state_tags=admissible_states,
        boundary_condition_tags=boundary,
    )


def test_different_domains_and_units_can_pass_declared_metadata_checks():
    source = one_dimensional_decay("x")
    target = one_dimensional_decay("y")
    source_meta = semantics("source-position", "mechanics", "x", unit="m")
    target_meta = semantics(
        "target-position",
        "robotics",
        "y",
        unit="cm",
        unit_scale=Fraction(1, 100),
    )
    # x metres = 0.01 * y centimetres is the same physical coordinate.
    result = adjudicate_semantic_correspondence(
        source, target, ((Fraction(1, 100),),), source_meta, target_meta
    )
    assert result.status == SEMANTIC_METADATA_COMPATIBLE
    assert result.source_domain == "mechanics"
    assert result.target_domain == "robotics"
    assert result.mapping_edges == (("x", "y", Fraction(1, 100)),)
    assert result.si_transformation_matrix == ((Fraction(1),),)
    assert result.complete


def test_dimension_mismatch_is_reported_even_when_dynamics_match_exactly():
    source = one_dimensional_decay("x")
    target = one_dimensional_decay("t")
    result = adjudicate_semantic_correspondence(
        source,
        target,
        ((1,),),
        semantics("position", "mechanics", "x", dimensions=LENGTH),
        semantics("time", "kinetics", "t", kind="time", dimensions=TIME, unit="s"),
    )
    assert result.status == SEMANTIC_METADATA_INCOMPATIBLE
    assert result.dimension_mismatches == (("x", "t", LENGTH, TIME),)
    assert result.si_transformation_matrix is None


def test_same_dimensions_but_different_quantity_kinds_are_flagged():
    source = one_dimensional_decay("x")
    target = one_dimensional_decay("e")
    result = adjudicate_semantic_correspondence(
        source,
        target,
        ((1,),),
        semantics("energy", "mechanics", "x", kind="energy", dimensions=ENERGY),
        semantics("torque", "physics", "e", kind="torque", dimensions=ENERGY),
    )
    assert result.status == SEMANTIC_METADATA_INCOMPATIBLE
    assert result.quantity_kind_mismatches == (("x", "e", "energy", "torque"),)
    assert result.dimension_mismatches == ()


def test_context_tags_must_match_exactly():
    source = one_dimensional_decay("x")
    target = one_dimensional_decay("y")
    result = adjudicate_semantic_correspondence(
        source,
        target,
        ((1,),),
        semantics("closed", "domain-a", "x", assumptions=("closed_system",)),
        semantics("open", "domain-b", "y", assumptions=("open_system",)),
    )
    assert result.status == SEMANTIC_METADATA_INCOMPATIBLE
    assert result.context_mismatches == (
        ("assumption_tags", ("closed_system",), ("open_system",)),
    )


def test_nonverified_dynamical_map_blocks_semantic_compatibility_verdict():
    source = one_dimensional_decay("x", rate=2)
    target = one_dimensional_decay("y", rate=3)
    result = adjudicate_semantic_correspondence(
        source,
        target,
        ((1,),),
        semantics("source", "a", "x"),
        semantics("target", "b", "y"),
    )
    assert result.status == DYNAMICAL_MAP_NOT_VERIFIED
    assert result.mapping_edges == ()
    assert result.si_transformation_matrix is None


def test_semantic_variable_order_may_differ_but_names_must_match():
    source = PolynomialVectorField(
        variables=("x", "v"),
        components=({(1, 0): -1}, {(0, 1): -1}),
    )
    target = PolynomialVectorField(
        variables=("q", "p"),
        components=({(1, 0): -1}, {(0, 1): -1}),
    )
    source_meta = SemanticModelEnvelope(
        "src",
        "mechanics",
        (
            SemanticVariable("v", "velocity", VELOCITY, "m/s"),
            SemanticVariable("x", "position", LENGTH, "m"),
        ),
        assumption_tags=("autonomous",),
    )
    target_meta = SemanticModelEnvelope(
        "dst",
        "robotics",
        (
            SemanticVariable("q", "position", LENGTH, "cm", Fraction(1, 100)),
            SemanticVariable("p", "velocity", VELOCITY, "m/s"),
        ),
        assumption_tags=("autonomous",),
    )
    result = adjudicate_semantic_correspondence(
        source,
        target,
        ((1, 0), (0, 1)),
        source_meta,
        target_meta,
    )
    assert result.status == SEMANTIC_METADATA_COMPATIBLE
    assert result.mapping_edges == (("x", "q", Fraction(1)), ("v", "p", Fraction(1)))
    assert result.si_transformation_matrix == ((Fraction(100), Fraction(0)), (Fraction(0), Fraction(1)))


def test_invalid_dimension_signature_and_unit_scale_are_rejected():
    with pytest.raises(SemanticEnvelopeInputError, match="SI base exponents"):
        SemanticVariable("x", "position", (1, 0), "m")
    with pytest.raises(SemanticEnvelopeInputError, match="must be positive"):
        SemanticVariable("x", "position", LENGTH, "m", Fraction(-1))
    with pytest.raises(SemanticEnvelopeInputError, match="exact integer or fraction"):
        SemanticVariable("x", "position", LENGTH, "m", 0.01)


def test_duplicate_semantic_names_or_context_tags_are_rejected():
    variable = SemanticVariable("x", "position", LENGTH, "m")
    with pytest.raises(SemanticEnvelopeInputError, match="unique"):
        SemanticModelEnvelope("m", "mechanics", (variable, variable))
    with pytest.raises(SemanticEnvelopeInputError, match="duplicate tags"):
        SemanticModelEnvelope("m", "mechanics", (variable,), assumption_tags=("closed", "closed"))


def test_semantic_variables_must_cover_the_vector_field_exactly():
    field = one_dimensional_decay("x")
    wrong = semantics("wrong", "mechanics", "other")
    with pytest.raises(SemanticEnvelopeInputError, match="must match"):
        adjudicate_semantic_correspondence(field, field, ((1,),), wrong, wrong)


def test_parameter_and_admissible_state_tags_are_part_of_the_context_gate():
    source = one_dimensional_decay("x")
    target = one_dimensional_decay("y")
    source_meta = semantics(
        "source",
        "domain-a",
        "x",
        parameters=("rate_family:positive",),
        admissible_states=("position_nonnegative",),
    )
    target_meta = semantics(
        "target",
        "domain-b",
        "y",
        parameters=("rate_family:positive",),
        admissible_states=("all_real_positions",),
    )
    result = adjudicate_semantic_correspondence(
        source, target, ((1,),), source_meta, target_meta
    )
    assert result.status == SEMANTIC_METADATA_INCOMPATIBLE
    assert result.context_mismatches == (
        ("admissible_state_tags", ("position_nonnegative",), ("all_real_positions",)),
    )


def test_different_time_unit_scales_are_rejected_without_time_rescaling_support():
    source = one_dimensional_decay("x")
    target = one_dimensional_decay("y")
    result = adjudicate_semantic_correspondence(
        source,
        target,
        ((1,),),
        semantics("source", "mechanics", "x", time_unit="s", time_scale=Fraction(1)),
        semantics("target", "robotics", "y", time_unit="min", time_scale=Fraction(60)),
    )
    assert result.status == SEMANTIC_METADATA_INCOMPATIBLE
    assert result.time_unit_mismatch == ("s", "min", Fraction(1), Fraction(60))


def test_different_time_unit_labels_with_same_si_scale_are_allowed():
    source = one_dimensional_decay("x")
    target = one_dimensional_decay("y")
    result = adjudicate_semantic_correspondence(
        source,
        target,
        ((1,),),
        semantics("source", "mechanics", "x", time_unit="second", time_scale=Fraction(1)),
        semantics("target", "robotics", "y", time_unit="s", time_scale=Fraction(1)),
    )
    assert result.status == SEMANTIC_METADATA_COMPATIBLE
    assert result.time_unit_mismatch is None


def test_invalid_time_unit_scale_is_rejected():
    with pytest.raises(SemanticEnvelopeInputError, match="time_unit_to_si_scale must be positive"):
        SemanticModelEnvelope(
            "bad-time",
            "mechanics",
            (SemanticVariable("x", "position", LENGTH, "m"),),
            time_unit_to_si_scale=Fraction(0),
        )



def test_semantic_adjudicator_passes_dynamics_coefficient_budget_through():
    source = one_dimensional_decay("x", rate=2**64)
    target = one_dimensional_decay("y", rate=2**64)
    source_meta = semantics("source", "mechanics", "x")
    target_meta = semantics("target", "robotics", "y")
    result = adjudicate_semantic_correspondence(
        source,
        target,
        ((1,),),
        source_meta,
        target_meta,
        max_coefficient_bits=64,
    )
    assert result.status == DYNAMICAL_MAP_UNRESOLVED_BUDGET
    assert not result.complete
    assert result.system_verification.status == (
        "UNRESOLVED_COEFFICIENT_BUDGET"
    )
    assert result.system_verification.largest_coefficient_bits == 65



def test_semantic_si_coordinate_matrix_obeys_rational_bit_budget():
    source = one_dimensional_decay("x")
    target = one_dimensional_decay("y")
    source_meta = semantics(
        "source",
        "mechanics",
        "x",
        unit_scale=2**64,
    )
    target_meta = semantics("target", "robotics", "y")
    result = adjudicate_semantic_correspondence(
        source,
        target,
        ((1,),),
        source_meta,
        target_meta,
        max_coefficient_bits=64,
    )
    assert result.status == "SEMANTIC_METADATA_UNRESOLVED_BUDGET"
    assert result.system_verification.status == (
        "EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP"
    )
    assert not result.complete
    assert result.si_transformation_matrix is None
    assert result.max_coefficient_bits == 64
    assert result.largest_coefficient_bits == 65



def test_semantic_si_scaling_has_its_own_arithmetic_operation_budget():
    source = PolynomialVectorField(variables=("x",), components=({},))
    target = PolynomialVectorField(variables=("y",), components=({},))
    result = adjudicate_semantic_correspondence(
        source,
        target,
        ((1,),),
        semantics("source", "mechanics", "x"),
        semantics("target", "robotics", "y"),
        max_arithmetic_operations=1,
    )

    # STRUCT-003 completes its one matrix-rank operation. The semantic phase
    # then exceeds its own one-operation budget during SI scale conversion.
    assert result.status == SEMANTIC_METADATA_UNRESOLVED_ARITHMETIC_BUDGET
    assert not result.complete
    assert result.si_transformation_matrix is None
    assert result.max_arithmetic_operations == 1
    assert result.arithmetic_operations == 2


def test_semantic_success_reports_its_separate_si_arithmetic_count():
    source = PolynomialVectorField(variables=("x",), components=({},))
    target = PolynomialVectorField(variables=("y",), components=({},))
    result = adjudicate_semantic_correspondence(
        source,
        target,
        ((1,),),
        semantics("source", "mechanics", "x"),
        semantics("target", "robotics", "y"),
        max_arithmetic_operations=10,
    )
    assert result.status == SEMANTIC_METADATA_COMPATIBLE
    assert result.max_arithmetic_operations == 10
    assert result.arithmetic_operations == 2
