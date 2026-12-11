"""Frozen, synthetic cross-domain control fixtures for the UMSD proof gates.

These tests calibrate exact verification and explicit abstention/rejection
boundaries. They are not empirical model validation or transfer experiments.
"""
from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import pytest

from umsd.constraint_preservation import LinearConstraint, LinearConstraintSet
from umsd.farkas_preservation import (
    FARKAS_DOMAIN_PRESERVED,
    verify_farkas_domain_equivalence,
)
from umsd.farkas_search import FARKAS_PROPOSALS_FOUND, search_farkas_domain_equivalence
from umsd.invariants import PolynomialVectorField
from umsd.polyhedral_equivalence import (
    POLYHEDRA_EQUIVALENT,
    POLYHEDRA_NOT_EQUIVALENT,
    verify_polyhedral_equivalence,
)
from umsd.semantic_envelope import (
    DYNAMICAL_MAP_NOT_VERIFIED,
    SEMANTIC_METADATA_COMPATIBLE,
    SEMANTIC_METADATA_INCOMPATIBLE,
    SemanticModelEnvelope,
    SemanticVariable,
    adjudicate_semantic_correspondence,
)
from umsd.system_equivalence import (
    SYSTEM_EQUIVALENT,
    SYSTEM_NOT_EQUIVALENT,
    verify_linear_conjugacy,
)


FIXTURE_PATH = (
    Path(__file__).parent
    / "fixtures"
    / "umsd_frozen_cross_domain_v1.json"
)


def load_fixture_set():
    with FIXTURE_PATH.open("r", encoding="utf-8") as handle:
        fixture_set = json.load(handle)
    assert fixture_set["schema_version"] == 1
    assert fixture_set["fixture_set_id"] == "UMSD-FROZEN-XDOMAIN-001"
    assert fixture_set["status"] == "SYNTHETIC_CONTROL_REVIEWED_BY_AI_AT_OWNER_REQUEST"
    review = fixture_set["review"]
    # The review of 11 December 2026 was done by an AI at the repository owner's request, in place of the independent
    # human review; the record must keep saying so.
    assert review["human_review"] is False
    assert review["delegated_by_repository_owner"] is True
    assert (Path(__file__).resolve().parent.parent / review["record"]).is_file()
    provenance = fixture_set["provenance"]
    assert provenance["kind"] == "synthetic_analytic_construction"
    assert provenance["source_data"] is None
    assert provenance["empirical_validation"] is False
    assert provenance["independent_domain_derivation"] is False
    assert provenance["cross_domain_transfer_evidence"] is False

    control_ids = [
        fixture_set["positive_control"]["id"],
        fixture_set["positive_control_variable_permutation"]["id"],
        *(item["id"] for item in fixture_set["negative_controls"]),
    ]
    assert len(control_ids) == len(set(control_ids))
    assert set(control_ids) == {
        "POS-001",
        "POS-002",
        "NEG-DYN-001",
        "NEG-SEM-KIND-001",
        "NEG-SEM-CONTEXT-001",
        "NEG-DOMAIN-001",
    }
    return fixture_set


def rational(pair):
    assert isinstance(pair, list) and len(pair) == 2
    numerator, denominator = pair
    assert isinstance(numerator, int) and not isinstance(numerator, bool)
    assert isinstance(denominator, int) and not isinstance(denominator, bool)
    assert denominator != 0
    return Fraction(numerator, denominator)


def build_field(model, component_override=None):
    variables = tuple(model["variables"])
    if not variables or any(not isinstance(name, str) or not name for name in variables):
        raise ValueError("model variables must be a non-empty sequence of names")

    raw_components = (
        component_override
        if component_override is not None
        else model["components"]
    )
    if len(raw_components) != len(variables):
        raise ValueError("component count must match the declared variable count")

    components = []
    for component_index, component in enumerate(raw_components):
        polynomial = {}
        for term_index, term in enumerate(component["terms"]):
            raw_powers = term["powers"]
            if (
                not isinstance(raw_powers, (list, tuple))
                or len(raw_powers) != len(variables)
                or any(
                    isinstance(power, bool)
                    or not isinstance(power, int)
                    or power < 0
                    for power in raw_powers
                )
            ):
                raise ValueError(
                    f"component {component_index} term {term_index} has an invalid exponent vector"
                )
            powers = tuple(raw_powers)
            if powers in polynomial:
                raise ValueError(
                    f"component {component_index} contains duplicate monomial {powers}"
                )
            polynomial[powers] = rational(term["coefficient"])
        components.append(polynomial)

    return PolynomialVectorField(
        variables=variables,
        components=tuple(components),
    )


def test_fixture_field_builder_rejects_duplicate_monomials():
    malformed_model = {
        "variables": ["x"],
        "components": [
            {
                "terms": [
                    {"powers": [1], "coefficient": [1, 1]},
                    {"powers": [1], "coefficient": [-1, 2]},
                ]
            }
        ],
    }
    with pytest.raises(ValueError, match="duplicate monomial"):
        build_field(malformed_model)


def test_fixture_field_builder_rejects_invalid_exponent_vectors():
    malformed_model = {
        "variables": ["x"],
        "components": [
            {"terms": [{"powers": [True], "coefficient": [1, 1]}]}
        ],
    }
    with pytest.raises(ValueError, match="invalid exponent vector"):
        build_field(malformed_model)


def build_semantics(model, *, quantity_kind_override=None, assumption_tags_override=None):
    spec = model["semantics"]
    variables = []
    for item in spec["variables"]:
        kind = quantity_kind_override or item["quantity_kind"]
        variables.append(
            SemanticVariable(
                name=item["name"],
                quantity_kind=kind,
                dimension_exponents=tuple(
                    rational(exponent) for exponent in item["dimension_exponents"]
                ),
                unit_label=item["unit_label"],
                unit_to_si_scale=rational(item["unit_to_si_scale"]),
            )
        )
    return SemanticModelEnvelope(
        model_id=model["model_id"],
        domain=model["domain"],
        variables=tuple(variables),
        time_unit_label=spec["time_unit_label"],
        time_unit_to_si_scale=rational(spec["time_unit_to_si_scale"]),
        assumption_tags=tuple(
            assumption_tags_override
            if assumption_tags_override is not None
            else spec["assumption_tags"]
        ),
        constraint_tags=tuple(spec["constraint_tags"]),
        forcing_tags=tuple(spec["forcing_tags"]),
        parameter_tags=tuple(spec["parameter_tags"]),
        admissible_state_tags=tuple(spec["admissible_state_tags"]),
        boundary_condition_tags=tuple(spec["boundary_condition_tags"]),
    )


def build_domain(spec):
    return LinearConstraintSet(
        variables=tuple(spec["variables"]),
        constraints=tuple(
            LinearConstraint(
                coefficients=tuple(rational(value) for value in row["coefficients"]),
                relation=row["relation"],
                bound=rational(row["bound"]),
            )
            for row in spec["constraints"]
        ),
    )


def build_matrix(matrix_spec):
    return tuple(
        tuple(rational(value) for value in row)
        for row in matrix_spec
    )


def build_map(fixture_set):
    return build_matrix(fixture_set["coordinate_map_source_equals_A_target"])


def test_frozen_positive_control_passes_dynamics_semantics_and_exact_domain_gates():
    fixture_set = load_fixture_set()
    positive = fixture_set["positive_control"]
    source = build_field(positive["source"])
    target = build_field(positive["target"])
    matrix = build_map(fixture_set)
    source_semantics = build_semantics(positive["source"])
    target_semantics = build_semantics(positive["target"])
    source_domain = build_domain(positive["source"]["state_domain"])
    target_domain = build_domain(positive["target"]["state_domain"])
    expected = positive["expected"]

    dynamics = verify_linear_conjugacy(source, target, matrix)
    assert dynamics.status == expected["dynamical_status"] == SYSTEM_EQUIVALENT
    assert dynamics.complete

    semantics = adjudicate_semantic_correspondence(
        source,
        target,
        matrix,
        source_semantics,
        target_semantics,
    )
    assert semantics.status == expected["semantic_status"] == SEMANTIC_METADATA_COMPATIBLE
    assert semantics.si_transformation_matrix == ((Fraction(1),),)

    polyhedra = verify_polyhedral_equivalence(
        source,
        target,
        matrix,
        source_domain,
        target_domain,
    )
    assert polyhedra.status == expected["polyhedral_status"] == POLYHEDRA_EQUIVALENT
    assert polyhedra.complete
    assert polyhedra.source_to_target_counterexample is None
    assert polyhedra.target_to_source_counterexample is None

    # A separate proposer must produce a complete proof object that the
    # independently budgeted Farkas verifier accepts.
    farkas = search_farkas_domain_equivalence(
        source,
        target,
        matrix,
        source_domain,
        target_domain,
        common_feasible_point=(Fraction(1, 2),),
        max_candidate_subsets=1_000,
    )
    assert farkas.status == expected["farkas_search_status"] == FARKAS_PROPOSALS_FOUND
    assert farkas.complete
    assert farkas.certificate is not None
    assert farkas.verification is not None
    assert farkas.verification.status == FARKAS_DOMAIN_PRESERVED

    # Re-run the proof checker directly over the returned proof object. This
    # makes the proposer/verifier boundary an explicit regression assertion.
    direct_verification = verify_farkas_domain_equivalence(
        source,
        target,
        matrix,
        source_domain,
        target_domain,
        farkas.certificate,
    )
    assert direct_verification.status == FARKAS_DOMAIN_PRESERVED
    assert direct_verification.complete


def test_frozen_negative_dynamics_control_blocks_semantic_verdict():
    fixture_set = load_fixture_set()
    positive = fixture_set["positive_control"]
    negative = next(
        item for item in fixture_set["negative_controls"]
        if item["kind"] == "dynamical_mismatch"
    )
    source = build_field(positive["source"])
    target = build_field(
        positive["target"],
        component_override=[{"terms": negative["target_component_terms"]}],
    )
    matrix = build_map(fixture_set)

    dynamics = verify_linear_conjugacy(source, target, matrix)
    assert dynamics.status == negative["expected_dynamical_status"] == SYSTEM_NOT_EQUIVALENT

    semantic = adjudicate_semantic_correspondence(
        source,
        target,
        matrix,
        build_semantics(positive["source"]),
        build_semantics(positive["target"]),
    )
    assert semantic.status == negative["expected_semantic_status"] == DYNAMICAL_MAP_NOT_VERIFIED
    assert semantic.mapping_edges == ()
    assert semantic.si_transformation_matrix is None


def test_frozen_quantity_kind_negative_control_is_rejected_after_dynamics_passes():
    fixture_set = load_fixture_set()
    positive = fixture_set["positive_control"]
    negative = next(
        item for item in fixture_set["negative_controls"]
        if item["kind"] == "quantity_kind_mismatch"
    )
    source = build_field(positive["source"])
    target = build_field(positive["target"])

    result = adjudicate_semantic_correspondence(
        source,
        target,
        build_map(fixture_set),
        build_semantics(positive["source"]),
        build_semantics(
            positive["target"],
            quantity_kind_override=negative["target_quantity_kind"],
        ),
    )
    assert result.system_verification.status == SYSTEM_EQUIVALENT
    assert result.status == negative["expected_semantic_status"] == SEMANTIC_METADATA_INCOMPATIBLE
    assert result.quantity_kind_mismatches == (
        ("x", "y", "normalized_occupancy_fraction", "normalized_reactant_fraction"),
    )


def test_frozen_assumption_context_negative_control_is_rejected():
    fixture_set = load_fixture_set()
    positive = fixture_set["positive_control"]
    negative = next(
        item for item in fixture_set["negative_controls"]
        if item["kind"] == "assumption_context_mismatch"
    )
    source = build_field(positive["source"])
    target = build_field(positive["target"])

    result = adjudicate_semantic_correspondence(
        source,
        target,
        build_map(fixture_set),
        build_semantics(positive["source"]),
        build_semantics(
            positive["target"],
            assumption_tags_override=negative["target_assumption_tags"],
        ),
    )
    assert result.system_verification.status == SYSTEM_EQUIVALENT
    assert result.status == negative["expected_semantic_status"] == SEMANTIC_METADATA_INCOMPATIBLE
    assert result.context_mismatches == (
        (
            "assumption_tags",
            ("autonomous", "closed_total_pool", "single_state"),
            ("autonomous", "open_total_pool", "single_state"),
        ),
    )


def test_frozen_state_domain_negative_control_overrides_matching_metadata_tags():
    fixture_set = load_fixture_set()
    positive = fixture_set["positive_control"]
    negative = next(
        item for item in fixture_set["negative_controls"]
        if item["kind"] == "state_domain_mismatch"
    )
    source = build_field(positive["source"])
    target = build_field(positive["target"])
    matrix = build_map(fixture_set)
    source_semantics = build_semantics(positive["source"])
    target_semantics = build_semantics(positive["target"])
    source_domain = build_domain(positive["source"]["state_domain"])
    tightened_target_domain = build_domain(negative["target_state_domain"])

    # Matching opaque metadata tags do not establish set equality.
    semantic = adjudicate_semantic_correspondence(
        source,
        target,
        matrix,
        source_semantics,
        target_semantics,
    )
    assert semantic.status == negative["expected_semantic_status"] == SEMANTIC_METADATA_COMPATIBLE

    domains = verify_polyhedral_equivalence(
        source,
        target,
        matrix,
        source_domain,
        tightened_target_domain,
    )
    assert domains.status == negative["expected_polyhedral_status"] == POLYHEDRA_NOT_EQUIVALENT
    witness = domains.source_to_target_counterexample
    assert witness is not None
    assert witness.direction == negative["expected_counterexample_direction"]
    y = witness.point[0]
    x = matrix[0][0] * y

    # Re-evaluate the original source and target atoms directly. The witness
    # must come from the source image, while violating the tightened target.
    assert Fraction(0) <= x <= Fraction(100)
    assert Fraction(9, 10) < y <= Fraction(1)
    assert witness.source_domain_satisfied
    assert not witness.target_domain_satisfied
    assert domains.complete



def test_frozen_two_state_permutation_control_passes_all_exact_gates():
    fixture_set = load_fixture_set()
    positive = fixture_set["positive_control_variable_permutation"]
    source = build_field(positive["source"])
    target = build_field(positive["target"])
    matrix = build_matrix(positive["coordinate_map_source_equals_A_target"])
    source_semantics = build_semantics(positive["source"])
    target_semantics = build_semantics(positive["target"])
    source_domain = build_domain(positive["source"]["state_domain"])
    target_domain = build_domain(positive["target"]["state_domain"])
    expected = positive["expected"]

    dynamics = verify_linear_conjugacy(source, target, matrix)
    assert dynamics.status == expected["dynamical_status"] == SYSTEM_EQUIVALENT
    assert dynamics.complete

    semantics = adjudicate_semantic_correspondence(
        source,
        target,
        matrix,
        source_semantics,
        target_semantics,
    )
    assert semantics.status == expected["semantic_status"] == SEMANTIC_METADATA_COMPATIBLE
    assert semantics.si_transformation_matrix == (
        (Fraction(0), Fraction(1)),
        (Fraction(1), Fraction(0)),
    )

    polyhedra = verify_polyhedral_equivalence(
        source,
        target,
        matrix,
        source_domain,
        target_domain,
    )
    assert polyhedra.status == expected["polyhedral_status"] == POLYHEDRA_EQUIVALENT
    assert polyhedra.complete
    assert polyhedra.source_to_target_counterexample is None
    assert polyhedra.target_to_source_counterexample is None

    farkas = search_farkas_domain_equivalence(
        source,
        target,
        matrix,
        source_domain,
        target_domain,
        common_feasible_point=(Fraction(1, 2), Fraction(1, 2)),
        max_candidate_subsets=1_000,
    )
    assert farkas.status == expected["farkas_search_status"] == FARKAS_PROPOSALS_FOUND
    assert farkas.complete
    assert farkas.certificate is not None
    assert farkas.verification is not None
    assert farkas.verification.status == FARKAS_DOMAIN_PRESERVED

    direct_verification = verify_farkas_domain_equivalence(
        source,
        target,
        matrix,
        source_domain,
        target_domain,
        farkas.certificate,
    )
    assert direct_verification.status == FARKAS_DOMAIN_PRESERVED
    assert direct_verification.complete
