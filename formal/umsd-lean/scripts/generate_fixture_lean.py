#!/usr/bin/env python3
"""Generate Lean constants directly from the canonical UMSD v1 fixture.

The generator is intentionally strict: unsupported schema shapes fail closed.
It preserves the exact rational values and emits a SHA-256 digest of the input
bytes so CI can bind the compiled proof module to the exact fixture file.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from fractions import Fraction
from pathlib import Path
from typing import Any


def fail(message: str) -> None:
    raise ValueError(message)


def rational(value: Any, where: str) -> Fraction:
    if (
        not isinstance(value, list)
        or len(value) != 2
        or isinstance(value[0], bool)
        or isinstance(value[1], bool)
        or not isinstance(value[0], int)
        or not isinstance(value[1], int)
        or value[1] <= 0
    ):
        fail(f"{where}: expected [integer numerator, positive integer denominator]")
    return Fraction(value[0], value[1])


def qlit(value: Fraction) -> str:
    if value.denominator == 1:
        return f"({value.numerator} : ℚ)"
    return f"({value.numerator} : ℚ) / {value.denominator}"


def sliteral(value: str) -> str:
    if not isinstance(value, str):
        fail("Lean string field is not a string")
    return json.dumps(value, ensure_ascii=True)


def llist(values: list[str]) -> str:
    return "[" + ", ".join(sliteral(v) for v in values) + "]"


def qlist(values: list[Fraction]) -> str:
    return "[" + ", ".join(qlit(v) for v in values) + "]"


def qmatrix(values: list[list[Fraction]]) -> str:
    return "[" + ", ".join(qlist(row) for row in values) + "]"


def require_dict(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        fail(f"{where}: expected object")
    return value


def require_list(value: Any, where: str) -> list[Any]:
    if not isinstance(value, list):
        fail(f"{where}: expected array")
    return value


def coefficient_terms(model: dict[str, Any], dimension: int, where: str) -> list[dict[tuple[int, ...], Fraction]]:
    variables = require_list(model.get("variables"), f"{where}.variables")
    if len(variables) != dimension or any(not isinstance(v, str) or not v for v in variables) or len(set(variables)) != dimension:
        fail(f"{where}: invalid or duplicate state variable inventory")
    components = require_list(model.get("components"), f"{where}.components")
    if len(components) != dimension:
        fail(f"{where}: expected {dimension} vector-field components")
    # This fixture verifier deliberately supports only degree <= 2 terms.
    component_maps: list[dict[tuple[int, ...], Fraction]] = []
    for i, component in enumerate(components):
        terms = require_list(require_dict(component, f"{where}.components[{i}]").get("terms"),
                             f"{where}.components[{i}].terms")
        monomials: dict[tuple[int, ...], Fraction] = {}
        for j, term_value in enumerate(terms):
            term = require_dict(term_value, f"{where}.components[{i}].terms[{j}]")
            powers = require_list(term.get("powers"), f"{where}.powers")
            if len(powers) != dimension or any(
                isinstance(p, bool) or not isinstance(p, int) or p < 0 for p in powers
            ):
                fail(f"{where}: malformed exponent vector")
            key = tuple(powers)
            if key in monomials:
                fail(f"{where}: duplicate monomial {key}")
            monomials[key] = rational(term.get("coefficient"), f"{where}.coefficient")
        component_maps.append(monomials)
    return component_maps


def scalar_poly_coefficients(model: dict[str, Any], where: str) -> tuple[Fraction, Fraction]:
    variables = require_list(model.get("variables"), f"{where}.variables")
    if len(variables) != 1 or not isinstance(variables[0], str):
        fail(f"{where}: expected one named state variable")
    components = require_list(model.get("components"), f"{where}.components")
    if len(components) != 1:
        fail(f"{where}: POS-001/negative dynamics must be one-dimensional")
    terms = require_list(require_dict(components[0], f"{where}.component").get("terms"),
                         f"{where}.terms")
    found: dict[int, Fraction] = {}
    for i, item in enumerate(terms):
        term = require_dict(item, f"{where}.terms[{i}]")
        powers = require_list(term.get("powers"), f"{where}.powers")
        if (len(powers) != 1 or isinstance(powers[0], bool) or
                not isinstance(powers[0], int) or powers[0] not in (1, 2)):
            fail(f"{where}: only x and x^2 monomials are supported")
        degree = powers[0]
        if degree in found:
            fail(f"{where}: duplicate degree {degree}")
        found[degree] = rational(term.get("coefficient"), f"{where}.coefficient")
    if set(found) != {1, 2}:
        fail(f"{where}: expected exactly degree-1 and degree-2 terms")
    return found[1], found[2]


def linear_matrix(model: dict[str, Any], dimension: int, where: str) -> list[list[Fraction]]:
    component_maps = coefficient_terms(model, dimension, where)
    matrix = [[Fraction(0) for _ in range(dimension)] for _ in range(dimension)]
    for row, terms in enumerate(component_maps):
        for col in range(dimension):
            powers = tuple(1 if j == col else 0 for j in range(dimension))
            matrix[row][col] = terms.get(powers, Fraction(0))
        allowed = {tuple(1 if j == col else 0 for j in range(dimension)) for col in range(dimension)}
        if not set(terms).issubset(allowed):
            fail(f"{where}: only homogeneous linear terms are supported")
    return matrix


def parse_matrix(value: Any, dimension: int, where: str) -> list[list[Fraction]]:
    rows = require_list(value, where)
    if len(rows) != dimension:
        fail(f"{where}: wrong row count")
    matrix: list[list[Fraction]] = []
    for i, row_value in enumerate(rows):
        row = require_list(row_value, f"{where}[{i}]")
        if len(row) != dimension:
            fail(f"{where}: wrong column count")
        matrix.append([rational(v, f"{where}[{i}]") for v in row])
    return matrix


def inverse_2x2(matrix: list[list[Fraction]], where: str) -> list[list[Fraction]]:
    a, b = matrix[0]
    c, d = matrix[1]
    det = a * d - b * c
    if det == 0:
        fail(f"{where}: supplied coordinate map is singular")
    return [[d / det, -b / det], [-c / det, a / det]]


def box_bounds(domain_value: Any, dimension: int, where: str, expected_variables: list[str],
               allow_redundant_upper: bool = False) -> tuple[list[Fraction], list[Fraction], list[list[Fraction]]]:
    domain = require_dict(domain_value, where)
    variables = require_list(domain.get("variables"), f"{where}.variables")
    if variables != expected_variables or len(variables) != dimension:
        fail(f"{where}: state-domain variable order differs from model declaration")
    constraints = require_list(domain.get("constraints"), f"{where}.constraints")
    lows: list[list[Fraction]] = [[] for _ in range(dimension)]
    highs: list[list[Fraction]] = [[] for _ in range(dimension)]
    encoded: list[list[Fraction]] = []
    for i, constraint_value in enumerate(constraints):
        c = require_dict(constraint_value, f"{where}.constraints[{i}]")
        if c.get("relation") != "LE":
            fail(f"{where}: only LE polyhedral constraints are supported")
        coeffs_raw = require_list(c.get("coefficients"), f"{where}.coefficients")
        if len(coeffs_raw) != dimension:
            fail(f"{where}: wrong constraint dimension")
        coeffs = [rational(v, f"{where}.coefficients[{j}]") for j, v in enumerate(coeffs_raw)]
        bound = rational(c.get("bound"), f"{where}.bound")
        nonzero = [j for j, a in enumerate(coeffs) if a != 0]
        if len(nonzero) != 1:
            fail(f"{where}: only axis-aligned box constraints are supported")
        axis = nonzero[0]
        a = coeffs[axis]
        if abs(a) != 1:
            fail(f"{where}: box coefficient must be +1 or -1")
        endpoint = bound / a
        (highs if a > 0 else lows)[axis].append(endpoint)
        encoded.append(coeffs + [bound])
    if any(len(x) != 1 for x in lows):
        fail(f"{where}: each axis must have exactly one lower-bound constraint")
    if any(len(x) < 1 for x in highs):
        fail(f"{where}: each axis must have an upper-bound constraint")
    if not allow_redundant_upper and any(len(x) != 1 for x in highs):
        fail(f"{where}: redundant upper bounds are not permitted here")
    if allow_redundant_upper and any(len(x) > 2 for x in highs):
        fail(f"{where}: at most one redundant upper bound is supported")
    lower = [x[0] for x in lows]
    upper = [min(x) for x in highs]
    if any(lower[i] > upper[i] for i in range(dimension)):
        fail(f"{where}: empty box")
    return lower, upper, encoded


def semantic_data(model: dict[str, Any], where: str) -> dict[str, Any]:
    model_variables = require_list(model.get("variables"), f"{where}.model.variables")
    if (not model_variables or any(not isinstance(v, str) or not v for v in model_variables)
            or len(set(model_variables)) != len(model_variables)):
        fail(f"{where}: invalid model variable inventory")
    sem = require_dict(model.get("semantics"), f"{where}.semantics")
    variables = require_list(sem.get("variables"), f"{where}.semantics.variables")
    if len(variables) != len(model_variables):
        fail(f"{where}: semantic variable count differs from model variable count")
    kinds: list[str] = []
    dimensions: list[list[Fraction]] = []
    unit_labels: list[str] = []
    unit_scales: list[Fraction] = []
    for i, variable_value in enumerate(variables):
        variable = require_dict(variable_value, f"{where}.variables[{i}]")
        if variable.get("name") != model_variables[i]:
            fail(f"{where}: semantic variable order/name differs from model declaration")
        quantity_kind = variable.get("quantity_kind")
        if not isinstance(quantity_kind, str) or not quantity_kind:
            fail(f"{where}.variables[{i}]: quantity_kind must be a non-empty string")
        kinds.append(quantity_kind)
        dim_raw = require_list(variable.get("dimension_exponents"), f"{where}.dimension_exponents")
        if len(dim_raw) != 7:
            fail(f"{where}.variables[{i}]: expected seven SI base-dimension exponents")
        dimensions.append([rational(v, f"{where}.dimension_exponents[{j}]")
                          for j, v in enumerate(dim_raw)])
        unit_label = variable.get("unit_label")
        if not isinstance(unit_label, str) or not unit_label:
            fail(f"{where}.variables[{i}]: unit_label must be a non-empty string")
        unit_labels.append(unit_label)
        unit_scale = rational(variable.get("unit_to_si_scale"), f"{where}.unit_to_si_scale")
        if unit_scale <= 0:
            fail(f"{where}.variables[{i}]: unit_to_si_scale must be positive")
        unit_scales.append(unit_scale)
    tags: dict[str, list[str]] = {}
    for key in ("assumption_tags", "constraint_tags", "forcing_tags", "parameter_tags",
                "admissible_state_tags", "boundary_condition_tags"):
        values = require_list(sem.get(key), f"{where}.{key}")
        if any(not isinstance(x, str) or not x for x in values):
            fail(f"{where}.{key}: expected non-empty strings")
        tags[key] = values
    time_unit_label = sem.get("time_unit_label")
    if not isinstance(time_unit_label, str) or not time_unit_label:
        fail(f"{where}: time_unit_label must be a non-empty string")
    time_scale = rational(sem.get("time_unit_to_si_scale"), f"{where}.time_unit_to_si_scale")
    if time_scale <= 0:
        fail(f"{where}: time_unit_to_si_scale must be positive")
    return {
        "kinds": kinds,
        "dimensions": dimensions,
        "unit_labels": unit_labels,
        "unit_scales": unit_scales,
        "time_unit_label": time_unit_label,
        "time_scale": time_scale,
        "tags": tags,
    }


def emit(name: str, typ: str, value: str) -> str:
    """Emit one documented Lean constant copied from the canonical fixture."""
    documentation = (
        f"/-- Generated fixture field {name}; exact value copied from the "
        "canonical frozen JSON input. -/"
    )
    return f"{documentation}\ndef {name} : {typ} := {value}\n"


def render(data: dict[str, Any], raw: bytes) -> str:
    if data.get("schema_version") != 1 or data.get("fixture_set_id") != "UMSD-FROZEN-XDOMAIN-001":
        fail("unexpected fixture schema or identifier")
    review = require_dict(data.get("review"), "review")
    if review.get("human_review") is not False or review.get("delegated_by_repository_owner") is not True:
        fail("v1 review provenance must remain explicitly AI-delegated, not human-reviewed")
    if data.get("status") != "SYNTHETIC_CONTROL_REVIEWED_BY_AI_AT_OWNER_REQUEST":
        fail("fixture status does not match the recorded AI-only review state")
    provenance = require_dict(data.get("provenance"), "provenance")
    if (
        provenance.get("kind") != "synthetic_analytic_construction"
        or provenance.get("source_data") is not None
        or provenance.get("empirical_validation") is not False
        or provenance.get("independent_domain_derivation") is not False
        or provenance.get("cross_domain_transfer_evidence") is not False
    ):
        fail("fixture provenance must remain explicitly synthetic and non-empirical")
    pos1 = require_dict(data.get("positive_control"), "positive_control")
    pos2 = require_dict(data.get("positive_control_variable_permutation"), "positive_control_variable_permutation")
    if pos1.get("id") != "POS-001" or pos2.get("id") != "POS-002":
        fail("positive-control identifiers do not match v1 contract")
    src1 = require_dict(pos1.get("source"), "POS-001.source")
    tgt1 = require_dict(pos1.get("target"), "POS-001.target")
    src1_lin, src1_quad = scalar_poly_coefficients(src1, "POS-001.source")
    tgt1_lin, tgt1_quad = scalar_poly_coefficients(tgt1, "POS-001.target")
    map1 = parse_matrix(data.get("coordinate_map_source_equals_A_target"), 1, "POS-001.map")[0][0]
    s1_lo, s1_hi, _ = box_bounds(src1.get("state_domain"), 1, "POS-001.source.domain", src1["variables"])
    t1_lo, t1_hi, t1_constraints = box_bounds(
        tgt1.get("state_domain"), 1, "POS-001.target.domain", tgt1["variables"],
        allow_redundant_upper=True
    )
    target1_upper_bounds = sorted(
        [rational(c["bound"], "POS-001.target.domain.bound") /
         rational(c["coefficients"][0], "POS-001.target.domain.coefficient")
         for c in tgt1["state_domain"]["constraints"]
         if rational(c["coefficients"][0], "POS-001.target.domain.coefficient") > 0]
    )
    if len(target1_upper_bounds) != 2:
        fail("POS-001 target must contain one effective and one redundant upper bound")
    sem1s, sem1t = semantic_data(src1, "POS-001.source"), semantic_data(tgt1, "POS-001.target")
    si1 = [[sem1s["unit_scales"][0] * map1 / sem1t["unit_scales"][0]]]
    expected_si1 = parse_matrix(pos1["expected"]["si_scaled_coordinate_matrix"], 1, "POS-001.expected.SI")
    if si1 != expected_si1:
        fail("POS-001 computed SI-scaled map differs from fixture expected matrix")

    src2 = require_dict(pos2.get("source"), "POS-002.source")
    tgt2 = require_dict(pos2.get("target"), "POS-002.target")
    map2 = parse_matrix(pos2.get("coordinate_map_source_equals_A_target"), 2, "POS-002.map")
    inv2 = inverse_2x2(map2, "POS-002.map")
    src2_matrix, tgt2_matrix = linear_matrix(src2, 2, "POS-002.source"), linear_matrix(tgt2, 2, "POS-002.target")
    s2_lo, s2_hi, _ = box_bounds(src2.get("state_domain"), 2, "POS-002.source.domain", src2["variables"])
    t2_lo, t2_hi, _ = box_bounds(tgt2.get("state_domain"), 2, "POS-002.target.domain", tgt2["variables"])
    sem2s, sem2t = semantic_data(src2, "POS-002.source"), semantic_data(tgt2, "POS-002.target")
    si2 = [[sem2s["unit_scales"][i] * map2[i][j] / sem2t["unit_scales"][j]
            for j in range(2)] for i in range(2)]
    expected_si2 = parse_matrix(pos2["expected"]["si_scaled_coordinate_matrix"], 2, "POS-002.expected.SI")
    if si2 != expected_si2:
        fail("POS-002 computed SI-scaled map differs from fixture expected matrix")

    negatives = require_list(data.get("negative_controls"), "negative_controls")
    neg_by_id = {require_dict(n, "negative_control").get("id"): n for n in negatives}
    if len(neg_by_id) != len(negatives):
        fail("duplicate negative-control identifier")
    required_negatives = {"NEG-DYN-001", "NEG-SEM-KIND-001", "NEG-SEM-CONTEXT-001", "NEG-DOMAIN-001"}
    if set(neg_by_id) != required_negatives:
        fail("negative-control inventory differs from v1 contract")
    neg_dyn = neg_by_id["NEG-DYN-001"]
    neg_dyn_lin, neg_dyn_quad = scalar_poly_coefficients(
        {"variables": ["y"], "components": [{"terms": neg_dyn.get("target_component_terms")}]}, "NEG-DYN-001.target"
    )
    neg_kind = neg_by_id["NEG-SEM-KIND-001"]
    neg_context = neg_by_id["NEG-SEM-CONTEXT-001"]
    neg_domain = neg_by_id["NEG-DOMAIN-001"]
    nd_lo, nd_hi, _ = box_bounds(neg_domain.get("target_state_domain"), 1, "NEG-DOMAIN-001.target.domain", ["y"])
    neg_domain_target_upper = nd_hi[0]

    lines = [
        "-- Generated from src/fixtures/umsd_frozen_cross_domain_v1.json.",
        "-- Do not edit by hand; regenerate with scripts/generate_fixture_lean.py.",
        "import Mathlib",
        "",
        "namespace UMSD.Generated",
        emit("fixtureSha256", "String", sliteral(hashlib.sha256(raw).hexdigest())),
        emit("fixtureId", "String", sliteral(data["fixture_set_id"])),
        emit("fixtureStatus", "String", sliteral(data.get("status", ""))),
        emit("humanReviewRecorded", "Bool", "true" if data.get("review", {}).get("human_review") is True else "false"),
        emit("reviewDelegatedByOwner", "Bool", "true" if review.get("delegated_by_repository_owner") is True else "false"),
        emit("provenanceKind", "String", sliteral(provenance.get("kind"))),
        emit("sourceDataPresent", "Bool", "true" if provenance.get("source_data") is not None else "false"),
        emit("empiricalValidationRecorded", "Bool", "true" if provenance.get("empirical_validation") is True else "false"),
        emit("independentDomainDerivationRecorded", "Bool", "true" if provenance.get("independent_domain_derivation") is True else "false"),
        emit("crossDomainTransferEvidenceRecorded", "Bool", "true" if provenance.get("cross_domain_transfer_evidence") is True else "false"),
    ]

    scalar_fields = [
        ("pos001SourceLinear", src1_lin), ("pos001SourceQuadratic", src1_quad),
        ("pos001TargetLinear", tgt1_lin), ("pos001TargetQuadratic", tgt1_quad),
        ("pos001Map", map1), ("pos001SourceLower", s1_lo[0]), ("pos001SourceUpper", s1_hi[0]),
        ("pos001TargetLower", t1_lo[0]), ("pos001TargetUpper", target1_upper_bounds[0]),
        ("pos001TargetRedundantUpper", target1_upper_bounds[1]),
        ("pos001SourceUnitScale", sem1s["unit_scales"][0]),
        ("pos001TargetUnitScale", sem1t["unit_scales"][0]),
        ("pos001TimeScale", sem1s["time_scale"]),
        ("pos001NegativeTargetLinear", neg_dyn_lin), ("pos001NegativeTargetQuadratic", neg_dyn_quad),
        ("negDomainTargetLower", nd_lo[0]), ("negDomainTargetUpper", neg_domain_target_upper),
        ("pos002Map11", map2[0][0]), ("pos002Map12", map2[0][1]),
        ("pos002Map21", map2[1][0]), ("pos002Map22", map2[1][1]),
        ("pos002Inverse11", inv2[0][0]), ("pos002Inverse12", inv2[0][1]),
        ("pos002Inverse21", inv2[1][0]), ("pos002Inverse22", inv2[1][1]),
        ("pos002SourceMatrix11", src2_matrix[0][0]), ("pos002SourceMatrix12", src2_matrix[0][1]),
        ("pos002SourceMatrix21", src2_matrix[1][0]), ("pos002SourceMatrix22", src2_matrix[1][1]),
        ("pos002TargetMatrix11", tgt2_matrix[0][0]), ("pos002TargetMatrix12", tgt2_matrix[0][1]),
        ("pos002TargetMatrix21", tgt2_matrix[1][0]), ("pos002TargetMatrix22", tgt2_matrix[1][1]),
    ]
    for name, value in scalar_fields:
        lines.append(emit(name, "ℚ", qlit(value)))

    matrix_fields = [
        ("pos001ComputedSiMap", si1), ("pos001ExpectedSiMap", expected_si1),
        ("pos002Map", map2), ("pos002InverseMap", inv2),
        ("pos002SourceMatrix", src2_matrix), ("pos002TargetMatrix", tgt2_matrix),
        ("pos002ComputedSiMap", si2), ("pos002ExpectedSiMap", expected_si2),
    ]
    for name, matrix in matrix_fields:
        lines.append(emit(name, "List (List ℚ)", qmatrix(matrix)))

    for i in range(2):
        lines.append(emit(f"pos002SourceLower{i+1}", "ℚ", qlit(s2_lo[i])))
        lines.append(emit(f"pos002SourceUpper{i+1}", "ℚ", qlit(s2_hi[i])))
        lines.append(emit(f"pos002TargetLower{i+1}", "ℚ", qlit(t2_lo[i])))
        lines.append(emit(f"pos002TargetUpper{i+1}", "ℚ", qlit(t2_hi[i])))
        lines.append(emit(f"pos002SourceUnitScale{i+1}", "ℚ", qlit(sem2s["unit_scales"][i])))
        lines.append(emit(f"pos002TargetUnitScale{i+1}", "ℚ", qlit(sem2t["unit_scales"][i])))

    def append_semantics(prefix: str, item: dict[str, Any]) -> None:
        lines.append(emit(prefix + "Kinds", "List String", llist(item["kinds"])))
        dims = "[" + ", ".join(qlist(row) for row in item["dimensions"]) + "]"
        lines.append(emit(prefix + "Dimensions", "List (List ℚ)", dims))
        lines.append(emit(prefix + "TimeUnit", "String", sliteral(item["time_unit_label"])))
        lines.append(emit(prefix + "TimeScale", "ℚ", qlit(item["time_scale"])))
        lines.append(emit(prefix + "Assumptions", "List String", llist(item["tags"]["assumption_tags"])))
        lines.append(emit(prefix + "Constraints", "List String", llist(item["tags"]["constraint_tags"])))
        lines.append(emit(prefix + "Forcing", "List String", llist(item["tags"]["forcing_tags"])))
        lines.append(emit(prefix + "Parameters", "List String", llist(item["tags"]["parameter_tags"])))
        lines.append(emit(prefix + "Admissible", "List String", llist(item["tags"]["admissible_state_tags"])))
        lines.append(emit(prefix + "Boundaries", "List String", llist(item["tags"]["boundary_condition_tags"])))
        lines.append(emit(prefix + "UnitLabels", "List String", llist(item["unit_labels"])))
        lines.append(emit(prefix + "UnitScales", "List ℚ", qlist(item["unit_scales"])))

    append_semantics("pos001Source", sem1s)
    append_semantics("pos001Target", sem1t)
    append_semantics("pos002Source", sem2s)
    append_semantics("pos002Target", sem2t)
    lines.extend([
        emit("negativeSemanticKindTarget", "String", sliteral(neg_kind["target_quantity_kind"])),
        emit("negativeSemanticContextTargetAssumptions", "List String",
             llist(neg_context["target_assumption_tags"])),
        emit("negativeExpectedDomainSemanticStatus", "String",
             sliteral(neg_domain["expected_semantic_status"])),
        emit("negativeExpectedDomainStatus", "String",
             sliteral(neg_domain["expected_polyhedral_status"])),
        emit("positiveExpectedDynamicsStatus", "String", sliteral(pos1["expected"]["dynamical_status"])),
        emit("positiveExpectedSemanticStatus", "String", sliteral(pos1["expected"]["semantic_status"])),
        emit("positiveExpectedDomainStatus", "String", sliteral(pos1["expected"]["polyhedral_status"])),
        emit("positiveExpectedSiMatrix", "List (List ℚ)", qmatrix(expected_si1)),
        emit("positive2ExpectedDynamicsStatus", "String", sliteral(pos2["expected"]["dynamical_status"])),
        emit("positive2ExpectedSemanticStatus", "String", sliteral(pos2["expected"]["semantic_status"])),
        emit("positive2ExpectedDomainStatus", "String", sliteral(pos2["expected"]["polyhedral_status"])),
        emit("negativeExpectedDynamicsStatus", "String", sliteral(neg_dyn["expected_dynamical_status"])),
        emit("negativeExpectedSemanticStatus", "String", sliteral(neg_dyn["expected_semantic_status"])),
        emit("negativeKindExpectedSemanticStatus", "String",
             sliteral(neg_kind["expected_semantic_status"])),
        emit("negativeContextExpectedSemanticStatus", "String",
             sliteral(neg_context["expected_semantic_status"])),
        "end UMSD.Generated",
        "",
    ])
    return "\n".join(lines)


def parse_fixture(raw: bytes) -> dict[str, Any]:
    def reject_constant(value: str) -> None:
        fail(f"non-standard JSON constant {value} is forbidden")
    def reject_float(value: str) -> None:
        fail(f"floating-point JSON number {value} is forbidden")
    def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                fail(f"duplicate JSON object key {key!r} is forbidden")
            result[key] = value
        return result
    data = json.loads(
        raw.decode("utf-8"),
        parse_constant=reject_constant,
        parse_float=reject_float,
        object_pairs_hook=reject_duplicate_keys,
    )
    return require_dict(data, "fixture")


def self_test(data: dict[str, Any], raw: bytes) -> None:
    baseline = render(data, raw)
    changed_inputs = []

    changed = copy.deepcopy(data)
    changed["positive_control"]["source"]["components"][0]["terms"][1]["coefficient"] = [-1, 99]
    changed_inputs.append((changed, "pos001SourceQuadratic"))

    changed = copy.deepcopy(data)
    changed["coordinate_map_source_equals_A_target"] = [[[99, 1]]]
    changed_inputs.append((changed, "pos001Map"))

    changed = copy.deepcopy(data)
    changed["positive_control"]["source"]["state_domain"]["constraints"][1]["bound"] = [101, 1]
    changed_inputs.append((changed, "pos001SourceUpper"))

    changed = copy.deepcopy(data)
    changed["positive_control"]["target"]["semantics"]["variables"][0]["quantity_kind"] = "mutated_kind"
    changed_inputs.append((changed, "pos001TargetKinds"))

    for changed_data, expected_marker in changed_inputs:
        mutated_bytes = json.dumps(changed_data, sort_keys=True, separators=(",", ":")).encode("utf-8")
        try:
            generated = render(changed_data, mutated_bytes)
        except ValueError:
            # Cross-field inconsistencies, such as a changed map with a stale SI matrix,
            # must be rejected before Lean compilation.
            continue
        if generated == baseline:
            fail(f"mutation did not change generated Lean module: {expected_marker}")
        if expected_marker not in generated:
            fail(f"mutation did not reach expected generated field: {expected_marker}")
        if hashlib.sha256(mutated_bytes).hexdigest() not in generated:
            fail("mutated fixture digest was not emitted")

    rejected_inputs = []

    changed = copy.deepcopy(data)
    changed["positive_control"]["source"]["semantics"]["variables"][0]["name"] = "wrong_name"
    rejected_inputs.append((changed, "semantic/model variable name mismatch"))

    changed = copy.deepcopy(data)
    changed["positive_control"]["source"]["components"][0]["terms"][0]["powers"][0] = True
    rejected_inputs.append((changed, "boolean exponent"))

    changed = copy.deepcopy(data)
    changed["positive_control"]["source"]["semantics"]["variables"][0]["unit_to_si_scale"] = [0, 1]
    rejected_inputs.append((changed, "non-positive unit scale"))

    changed = copy.deepcopy(data)
    changed["provenance"]["empirical_validation"] = True
    rejected_inputs.append((changed, "empirical provenance mutation"))

    changed = copy.deepcopy(data)
    changed["review"]["human_review"] = True
    rejected_inputs.append((changed, "human-review provenance mutation"))

    for changed_data, label in rejected_inputs:
        mutated_bytes = json.dumps(changed_data, sort_keys=True, separators=(",", ":")).encode("utf-8")
        try:
            render(changed_data, mutated_bytes)
        except ValueError:
            continue
        fail(f"invalid mutation was accepted: {label}")

    try:
        parse_fixture(b'{"schema_version":1,"schema_version":2}')
    except ValueError:
        pass
    else:
        fail("duplicate JSON object keys were accepted")

    try:
        parse_fixture(b'{"schema_version":1.0}')
    except ValueError:
        pass
    else:
        fail("floating-point JSON values were accepted")

    print("generator self-test: 4 proof-input mutations and 7 invalid-input mutations rejected or detected")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", default="src/fixtures/umsd_frozen_cross_domain_v1.json")
    parser.add_argument("--output", default="formal/umsd-lean/UmsdLean/FixtureGenerated.lean")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    raw = Path(args.fixture).read_bytes()
    data = parse_fixture(raw)
    generated = render(data, raw)
    if args.self_test:
        self_test(data, raw)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(generated, encoding="utf-8")
    print(f"generated {output} from sha256={hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
