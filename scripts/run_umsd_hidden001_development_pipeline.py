#!/usr/bin/env python3
"""Run public HIDDEN-001 development controls using training evidence only.

This pipeline contains two explicitly labelled integration controls:
(1) associativity-to-candidate-to-finite-model plumbing; and
(2) a four-law known group reference package, with right inverse retained as
    a predicted consequence and derived in Lean from the candidate fields.

Neither control is a blind experiment, a discovery claim, a novelty claim, or
an equivalence proof against a reference library structure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from umsd.finite_models import search_finite_models
from umsd.generative_schema import validate_candidate_document
from umsd.lean_finite_model_certificate import generate_finite_model_certificate
from umsd.lean_import import (
    _candidate_namespace,
    _safe_name,
    render_lean_module,
)
from umsd.multisymbol_candidate_package import assemble_candidate_document
from umsd.multisymbol_observations import load_training_input
from umsd.multisymbol_proposers import (
    FINGERPRINT,
    PAIRWISE,
    _canonical_equation,
    run_training_proposers,
)

FUNCTION_IDS = {"f0", "f1"}
CONSTANT_IDS = {"c0"}


def _reference_equations() -> dict[str, tuple[tuple[Any, ...], tuple[Any, ...]]]:
    """The usual reference group equations as typed neutral-signature terms."""
    x = ("variable", "x")
    y = ("variable", "y")
    z = ("variable", "z")
    one = ("constant", "c0")

    def mul(left: tuple[Any, ...], right: tuple[Any, ...]) -> tuple[Any, ...]:
        return ("apply", "f0", (left, right))

    def inv(value: tuple[Any, ...]) -> tuple[Any, ...]:
        return ("apply", "f1", (value,))

    return {
        "associativity": (mul(mul(x, y), z), mul(x, mul(y, z))),
        "left_identity": (mul(one, x), x),
        "right_identity": (mul(x, one), x),
        "left_inverse": (mul(inv(x), x), one),
        "right_inverse": (mul(x, inv(x)), one),
    }


def _canonical_reference_formulas() -> dict[str, dict[str, Any]]:
    formulas: dict[str, dict[str, Any]] = {}
    for name, (left, right) in _reference_equations().items():
        _key, formula, _canonical_left, _canonical_right, _variables = (
            _canonical_equation(left, right, FUNCTION_IDS, CONSTANT_IDS)
        )
        formulas[name] = formula
    return formulas


def _find_reference_proposals(
    proposer_result: dict[str, Any],
) -> tuple[dict[str, dict[str, dict[str, Any]]], dict[str, str]]:
    expected = _canonical_reference_formulas()
    found: dict[str, dict[str, dict[str, Any]]] = {}
    selected_ids: dict[str, str] = {}
    for proposer_run in proposer_result["proposers"]:
        proposer_name = proposer_run["proposer"]
        found[proposer_name] = {}
        for law_name, formula in expected.items():
            matches = [
                item for item in proposer_run["proposals"]
                if item["formula"] == formula
            ]
            if len(matches) != 1:
                raise RuntimeError(
                    f"{proposer_name} produced {len(matches)} exact normalized "
                    f"candidates for reference law {law_name}"
                )
            found[proposer_name][law_name] = matches[0]
    for law_name in expected:
        ids = {
            found[proposer][law_name]["proposal_id"]
            for proposer in (PAIRWISE, FINGERPRINT)
        }
        if len(ids) != 1:
            raise RuntimeError(
                f"pairwise and fingerprint paths disagree on normalized "
                f"proposal ID for {law_name}: {sorted(ids)}"
            )
        selected_ids[law_name] = next(iter(ids))
    return found, selected_ids


def _write_json(path: Path, value: Any) -> bytes:
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return raw


def _candidate_corpus(candidate: dict[str, Any], corpus_id: str) -> dict[str, Any]:
    validate_candidate_document(candidate)
    return {
        "corpus_id": corpus_id,
        "schema_id": "UMSD-GEN-CANDIDATE",
        "schema_version": "1.1.0",
        "candidates": [candidate],
    }


def _term_shape(term: tuple[Any, ...]) -> tuple[Any, ...]:
    """Forget variable names while preserving term constructors and symbols."""
    if term[0] == "variable":
        return ("variable",)
    if term[0] == "constant":
        return ("constant", term[1])
    return ("apply", term[1], tuple(_term_shape(item) for item in term[2]))


def _variables_in_term(term: tuple[Any, ...]) -> tuple[str, ...]:
    """Return unique variable names in preorder, preserving first occurrence."""
    if term[0] == "variable":
        return (term[1],)
    if term[0] == "constant":
        return ()
    result: list[str] = []
    for argument in term[2]:
        for name in _variables_in_term(argument):
            if name not in result:
                result.append(name)
    return tuple(result)


def _render_right_inverse_derivation(candidate: dict[str, Any]) -> str:
    """Emit a generic proof using only associativity, left identity, left inverse.

    The proof derives mul(x, inv(x)) = one. Right identity is retained in the
    four-law candidate package as a reference axiom, but is not needed by this
    derivation. The candidate's predicted-consequence orientation is handled
    explicitly below.
    """
    validate_candidate_document(candidate)
    namespace = _candidate_namespace(candidate)
    symbols = {
        item["id"]: _safe_name(item["id"], "sym_")
        for item in candidate["signature"]["symbols"]
    }
    expected_formulas = _canonical_reference_formulas()
    required_laws = ("associativity", "left_identity", "left_inverse")
    selected_axioms: dict[str, dict[str, Any]] = {}
    for law_name in required_laws:
        matches = [
            item for item in candidate["axioms"]
            if item["formula"] == expected_formulas[law_name]
        ]
        if len(matches) != 1:
            raise RuntimeError(
                f"group candidate has {len(matches)} axiom fields for {law_name}"
            )
        selected_axioms[law_name] = matches[0]
    axioms = {
        law_name: _safe_name(item["id"], "law_")
        for law_name, item in selected_axioms.items()
    }

    # Recover whether the selected, canonical equation field is oriented in
    # the standard direction or reversed; Lean helper lemmas normalize it.
    expected = _reference_equations()
    direction: dict[str, bool] = {}
    for law_name in ("associativity", "left_identity", "left_inverse"):
        left, right = expected[law_name]
        _key, _formula, canonical_left, canonical_right, _vars = _canonical_equation(
            left, right, FUNCTION_IDS, CONSTANT_IDS
        )
        direction[law_name] = (
            _term_shape(canonical_left) == _term_shape(left)
            and _term_shape(canonical_right) == _term_shape(right)
        )

    assoc_field = axioms["associativity"]
    left_unit_field = axioms["left_identity"]
    left_inverse_field = axioms["left_inverse"]
    assoc_left, assoc_right = expected["associativity"]
    (
        _assoc_key,
        _assoc_formula,
        canonical_assoc_left,
        _canonical_assoc_right,
        canonical_assoc_variables,
    ) = _canonical_equation(
        assoc_left, assoc_right, FUNCTION_IDS, CONSTANT_IDS
    )
    occurrence_order = _variables_in_term(canonical_assoc_left)
    if set(occurrence_order) != set(canonical_assoc_variables) or len(occurrence_order) != 3:
        raise RuntimeError("canonical associativity candidate has an unexpected variable layout")
    role_values = dict(zip(occurrence_order, ("a", "b", "c")))
    assoc_arguments = " ".join(
        role_values[name] for name in canonical_assoc_variables
    )
    mul_field = symbols["f0"]
    inverse_field = symbols["f1"]
    one_field = symbols["c0"]
    assoc_call = f"G.{assoc_field}"
    left_unit_call = f"G.{left_unit_field}"
    left_inverse_call = f"G.{left_inverse_field}"

    assoc_body = (
        f"exact {assoc_call} {assoc_arguments}"
        if direction["associativity"]
        else f"exact ({assoc_call} {assoc_arguments}).symm"
    )
    left_unit_body = (
        f"exact {left_unit_call} a"
        if direction["left_identity"]
        else f"exact ({left_unit_call} a).symm"
    )
    left_inverse_body = (
        f"exact {left_inverse_call} a"
        if direction["left_inverse"]
        else f"exact ({left_inverse_call} a).symm"
    )

    consequence = next(
        item for item in candidate["predicted_consequences"]
        if item["id"] == "CONJ-RIGHT-INVERSE"
    )
    consequence_id = consequence["id"]
    consequence_name = _safe_name(consequence_id, "predicted_")
    right_inverse_left, right_inverse_right = expected["right_inverse"]
    _key, _formula, canonical_left, canonical_right, _vars = _canonical_equation(
        right_inverse_left,
        right_inverse_right,
        FUNCTION_IDS,
        CONSTANT_IDS,
    )
    consequence_standard_orientation = (
        _term_shape(canonical_left) == _term_shape(right_inverse_left)
        and _term_shape(canonical_right) == _term_shape(right_inverse_right)
    )
    final_term = (
        "h_right_inverse x"
        if consequence_standard_orientation
        else "(h_right_inverse x).symm"
    )

    return f"""import UmsdLean.GeneratedHidden001GroupCandidate

universe u

namespace UMSDGenHidden001Derived

/--
Derive the right-inverse equation from the explicit group candidate fields.
The proof uses associativity, left identity, and left inverse. The right
identity field is retained in the reference package but is not needed here.
-/
theorem right_inverse_from_group_fields
    {{α : Type u}}
    (G : UMSDGen.{namespace}.CandidateStructure α) :
    UMSDGen.{namespace}.{consequence_name} G := by
  have h_assoc (a b c : α) :
      G.{mul_field} (G.{mul_field} a b) c =
        G.{mul_field} a (G.{mul_field} b c) := by
    {assoc_body}
  have h_left_unit (a : α) :
      G.{mul_field} G.{one_field} a = a := by
    {left_unit_body}
  have h_left_inverse (a : α) :
      G.{mul_field} (G.{inverse_field} a) a = G.{one_field} := by
    {left_inverse_body}
  have h_right_inverse (x : α) :
      G.{mul_field} x (G.{inverse_field} x) = G.{one_field} := by
    calc
      G.{mul_field} x (G.{inverse_field} x)
          = G.{mul_field} G.{one_field}
              (G.{mul_field} x (G.{inverse_field} x)) :=
                (h_left_unit _).symm
      _ = G.{mul_field}
              (G.{mul_field}
                (G.{inverse_field} (G.{inverse_field} x))
                (G.{inverse_field} x))
              (G.{mul_field} x (G.{inverse_field} x)) := by
                rw [h_left_inverse (G.{inverse_field} x)]
      _ = G.{mul_field}
              (G.{inverse_field} (G.{inverse_field} x))
              (G.{mul_field}
                (G.{inverse_field} x)
                (G.{mul_field} x (G.{inverse_field} x))) :=
                h_assoc _ _ _
      _ = G.{mul_field}
              (G.{inverse_field} (G.{inverse_field} x))
              (G.{mul_field}
                (G.{mul_field} (G.{inverse_field} x) x)
                (G.{inverse_field} x)) := by
                  rw [(h_assoc (G.{inverse_field} x) x (G.{inverse_field} x)).symm]
      _ = G.{mul_field}
              (G.{inverse_field} (G.{inverse_field} x))
              (G.{mul_field} G.{one_field} (G.{inverse_field} x)) := by
                rw [h_left_inverse x]
      _ = G.{mul_field}
              (G.{inverse_field} (G.{inverse_field} x))
              (G.{inverse_field} x) := by
                rw [h_left_unit]
      _ = G.{one_field} := h_left_inverse (G.{inverse_field} x)
  intro x
  exact {final_term}

#print axioms right_inverse_from_group_fields

end UMSDGenHidden001Derived
"""



def _render_right_identity_derivation(candidate: dict[str, Any]) -> str:
    """Emit a Lean proof of right identity from associativity, left identity and left inverse."""
    validate_candidate_document(candidate)
    namespace = _candidate_namespace(candidate)
    symbols = {
        item["id"]: _safe_name(item["id"], "sym_")
        for item in candidate["signature"]["symbols"]
    }
    formulas = _canonical_reference_formulas()
    required_laws = ("associativity", "left_identity", "left_inverse")
    selected_axioms: dict[str, dict[str, Any]] = {}
    for law_name in required_laws:
        matches = [
            item for item in candidate["axioms"]
            if item["formula"] == formulas[law_name]
        ]
        if len(matches) != 1:
            raise RuntimeError(
                f"three-law candidate has {len(matches)} axiom fields for {law_name}"
            )
        selected_axioms[law_name] = matches[0]
    fields = {
        law_name: _safe_name(item["id"], "law_")
        for law_name, item in selected_axioms.items()
    }

    expected = _reference_equations()
    directions: dict[str, bool] = {}
    for law_name in required_laws:
        left, right = expected[law_name]
        _key, _formula, canonical_left, canonical_right, _variables = _canonical_equation(
            left, right, FUNCTION_IDS, CONSTANT_IDS
        )
        directions[law_name] = (
            _term_shape(canonical_left) == _term_shape(left)
            and _term_shape(canonical_right) == _term_shape(right)
        )

    assoc_left, assoc_right = expected["associativity"]
    (
        _assoc_key, _assoc_formula, canonical_assoc_left,
        _canonical_assoc_right, canonical_assoc_variables,
    ) = _canonical_equation(
        assoc_left, assoc_right, FUNCTION_IDS, CONSTANT_IDS
    )
    occurrence_order = _variables_in_term(canonical_assoc_left)
    if set(occurrence_order) != set(canonical_assoc_variables) or len(occurrence_order) != 3:
        raise RuntimeError("canonical associativity candidate has an unexpected variable layout")
    role_values = dict(zip(occurrence_order, ("a", "b", "c")))
    assoc_arguments = " ".join(
        role_values[name] for name in canonical_assoc_variables
    )

    assoc_body = (
        f"exact G.{fields['associativity']} {assoc_arguments}"
        if directions["associativity"]
        else f"exact (G.{fields['associativity']} {assoc_arguments}).symm"
    )
    left_unit_body = (
        f"exact G.{fields['left_identity']} a"
        if directions["left_identity"]
        else f"exact (G.{fields['left_identity']} a).symm"
    )
    left_inverse_body = (
        f"exact G.{fields['left_inverse']} a"
        if directions["left_inverse"]
        else f"exact (G.{fields['left_inverse']} a).symm"
    )

    consequence = next(
        item for item in candidate["predicted_consequences"]
        if item["id"] == "CONJ-RIGHT-IDENTITY"
    )
    consequence_name = _safe_name(consequence["id"], "predicted_")
    right_left, right_right = expected["right_identity"]
    _key, _formula, canonical_left, canonical_right, _vars = _canonical_equation(
        right_left, right_right, FUNCTION_IDS, CONSTANT_IDS
    )
    standard_orientation = (
        _term_shape(canonical_left) == _term_shape(right_left)
        and _term_shape(canonical_right) == _term_shape(right_right)
    )
    final_term = (
        "h_right_identity x"
        if standard_orientation else "(h_right_identity x).symm"
    )

    mul_field = symbols["f0"]
    inverse_field = symbols["f1"]
    one_field = symbols["c0"]
    return f"""import UmsdLean.GeneratedHidden001GroupCandidate

universe u

namespace UMSDGenHidden001Derived

/--
Derive the right-identity equation from associativity, left identity, and
left inverse for every element. No right-identity field is assumed.
-/
theorem right_identity_from_group_fields
    {{α : Type u}}
    (G : UMSDGen.{namespace}.CandidateStructure α) :
    UMSDGen.{namespace}.{consequence_name} G := by
  have h_assoc (a b c : α) :
      G.{mul_field} (G.{mul_field} a b) c =
        G.{mul_field} a (G.{mul_field} b c) := by
    {assoc_body}
  have h_left_unit (a : α) :
      G.{mul_field} G.{one_field} a = a := by
    {left_unit_body}
  have h_left_inverse (a : α) :
      G.{mul_field} (G.{inverse_field} a) a = G.{one_field} := by
    {left_inverse_body}
  have h_right_identity (x : α) :
      G.{mul_field} x G.{one_field} = x := by
    have h_x :
        x = G.{mul_field}
          (G.{inverse_field} (G.{inverse_field} x)) G.{one_field} := by
      calc
        x = G.{mul_field} G.{one_field} x := (h_left_unit x).symm
        _ = G.{mul_field}
              (G.{mul_field}
                (G.{inverse_field} (G.{inverse_field} x))
                (G.{inverse_field} x)) x := by
                  rw [h_left_inverse (G.{inverse_field} x)]
        _ = G.{mul_field}
              (G.{inverse_field} (G.{inverse_field} x))
              (G.{mul_field} (G.{inverse_field} x) x) :=
                h_assoc _ _ _
        _ = G.{mul_field}
              (G.{inverse_field} (G.{inverse_field} x)) G.{one_field} := by
                rw [h_left_inverse x]
    calc
      G.{mul_field} x G.{one_field}
          = G.{mul_field}
              (G.{mul_field}
                (G.{inverse_field} (G.{inverse_field} x)) G.{one_field})
              G.{one_field} :=
                congrArg (fun value => G.{mul_field} value G.{one_field}) h_x
      _ = G.{mul_field}
            (G.{inverse_field} (G.{inverse_field} x))
            (G.{mul_field} G.{one_field} G.{one_field}) :=
              h_assoc _ _ _
      _ = G.{mul_field}
            (G.{inverse_field} (G.{inverse_field} x)) G.{one_field} := by
              rw [h_left_unit G.{one_field}]
      _ = x := h_x.symm
  intro x
  exact {final_term}

#print axioms right_identity_from_group_fields

end UMSDGenHidden001Derived
"""

def run(training_path: Path, output_dir: Path) -> dict[str, Any]:
    training, training_digest = load_training_input(training_path)
    proposal_result = run_training_proposers(
        training,
        source_sha256=training_digest,
        variables=("x", "y", "z"),
        max_depth=2,
        max_terms=1_000,
        max_combinations=100_000,
        max_pair_checks=250_000,
        max_assignment_checks=60_000_000,
        max_term_function_evaluations=2_000_000,
        max_proposals=20_000,
    )

    found_by_proposer, proposal_ids = _find_reference_proposals(proposal_result)

    # Control A: explicit selection of a familiar one-equation identity.
    associativity_id = proposal_ids["associativity"]
    assoc_candidate = assemble_candidate_document(
        training,
        proposal_result,
        selected_proposal_ids=[associativity_id],
        source_sha256=training_digest,
        candidate_id="HIDDEN001-ASSOCIATIVITY-INTEGRATION-001",
        definition_name="Explicitly selected one-equation development control",
        source_license_status="synthetic_repository_fixture_no_external_data",
        source_references=["HIDDEN-001-development-integration-control"],
        max_recheck_assignment_checks=1_000_000,
    )
    assoc_corpus = _candidate_corpus(
        assoc_candidate, "UMSD-GEN-HIDDEN-001-ASSOCIATIVITY-DEVELOPMENT-CORPUS"
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    assoc_corpus_path = output_dir / "GeneratedHidden001Candidate.json"
    assoc_corpus_bytes = _write_json(assoc_corpus_path, assoc_corpus)
    assoc_corpus_digest = hashlib.sha256(assoc_corpus_bytes).hexdigest()

    assoc_module_path = output_dir / "GeneratedHidden001Candidate.lean"
    assoc_module_path.write_text(
        render_lean_module([assoc_candidate], assoc_corpus_digest), encoding="utf-8"
    )
    assoc_search = search_finite_models(
        assoc_candidate,
        min_carrier_size=2,
        max_carrier_size=2,
        max_interpretations=1_000,
        max_formula_evaluations=2_000_000,
    )
    assoc_search_path = output_dir / "GeneratedHidden001FiniteSearch.json"
    _write_json(assoc_search_path, assoc_search.as_dict())
    if assoc_search.model_witness is None:
        raise RuntimeError(
            f"associativity control found no finite model: "
            f"{assoc_search.status}; {assoc_search.stop_reason}"
        )
    generate_finite_model_certificate(
        assoc_corpus_path,
        assoc_search_path,
        candidate_id=assoc_candidate["candidate_id"],
        output_path=output_dir / "GeneratedHidden001FiniteModel.lean",
        candidate_module="UmsdLean.GeneratedHidden001Candidate",
    )

    # Control B: four explicitly selected known group laws. Right inverse is
    # recorded as a predicted consequence, never silently inserted as an axiom.
    # Three-law package: associativity, a left identity, and a left inverse
    # for every element. Both right identity and right inverse are consequences,
    # not axioms. The proposer must still produce all five reference equations.
    selected_group_axiom_ids = [
        proposal_ids["associativity"],
        proposal_ids["left_identity"],
        proposal_ids["left_inverse"],
    ]
    group_candidate = assemble_candidate_document(
        training,
        proposal_result,
        selected_proposal_ids=selected_group_axiom_ids,
        source_sha256=training_digest,
        candidate_id="HIDDEN001-GROUP-THREE-LAW-INTEGRATION-001",
        definition_name="Explicitly selected three-law group reference control",
        source_license_status="synthetic_repository_fixture_no_external_data",
        source_references=["HIDDEN-001-known-three-law-group-reference-integration-control"],
        max_recheck_assignment_checks=1_000_000,
    )
    formulas = _canonical_reference_formulas()
    group_candidate["predicted_consequences"] = [
        {
            "id": "CONJ-RIGHT-IDENTITY",
            "label": "Right identity derived from associativity, left identity and left inverse",
            "statement": formulas["right_identity"],
            "status": "conjecture",
            "uses_axioms": [item["id"] for item in group_candidate["axioms"]],
        },
        {
            "id": "CONJ-RIGHT-INVERSE",
            "label": "Right inverse derived from associativity, left identity and left inverse",
            "statement": formulas["right_inverse"],
            "status": "conjecture",
            "uses_axioms": [item["id"] for item in group_candidate["axioms"]],
        },
    ]

    def _proposal_sources(law_name: str) -> list[str]:
        return [
            proposer_name
            for proposer_name in (PAIRWISE, FINGERPRINT)
            if proposal_ids[law_name] in {
                item["proposal_id"]
                for item in next(
                    run_item for run_item in proposal_result["proposers"]
                    if run_item["proposer"] == proposer_name
                )["proposals"]
            }
        ]

    right_identity_sources = _proposal_sources("right_identity")
    right_inverse_sources = _proposal_sources("right_inverse")
    if set(right_identity_sources) != {PAIRWISE, FINGERPRINT}:
        raise RuntimeError(
            "right-identity consequence candidate was not produced by both bounded proposer paths"
        )
    if set(right_inverse_sources) != {PAIRWISE, FINGERPRINT}:
        raise RuntimeError(
            "right-inverse consequence candidate was not produced by both bounded proposer paths"
        )
    group_candidate["provenance"]["source_references"].extend([
        "predicted_consequence_proposal:"
        + proposal_ids["right_identity"]
        + ";sources=" + ",".join(sorted(right_identity_sources))
        + ";not_selected_as_axiom=true",
        "predicted_consequence_proposal:"
        + proposal_ids["right_inverse"]
        + ";sources=" + ",".join(sorted(right_inverse_sources))
        + ";not_selected_as_axiom=true",
    ])
    validate_candidate_document(group_candidate)

    group_corpus = _candidate_corpus(
        group_candidate, "UMSD-GEN-HIDDEN-001-GROUP-REFERENCE-DEVELOPMENT-CORPUS"
    )
    group_corpus_path = output_dir / "GeneratedHidden001GroupCandidate.json"
    group_corpus_bytes = _write_json(group_corpus_path, group_corpus)
    group_corpus_digest = hashlib.sha256(group_corpus_bytes).hexdigest()
    group_module_path = output_dir / "GeneratedHidden001GroupCandidate.lean"
    group_module_path.write_text(
        render_lean_module([group_candidate], group_corpus_digest), encoding="utf-8"
    )

    group_search = search_finite_models(
        group_candidate,
        min_carrier_size=2,
        max_carrier_size=2,
        max_interpretations=1_000,
        max_formula_evaluations=2_000_000,
    )
    group_search_path = output_dir / "GeneratedHidden001GroupFiniteSearch.json"
    _write_json(group_search_path, group_search.as_dict())
    if group_search.model_witness is None:
        raise RuntimeError(
            f"four-law group control found no nontrivial finite model: "
            f"{group_search.status}; {group_search.stop_reason}"
        )
    generate_finite_model_certificate(
        group_corpus_path,
        group_search_path,
        candidate_id=group_candidate["candidate_id"],
        output_path=output_dir / "GeneratedHidden001GroupFiniteModel.lean",
        candidate_module="UmsdLean.GeneratedHidden001GroupCandidate",
    )
    (output_dir / "GeneratedHidden001RightIdentityProof.lean").write_text(
        _render_right_identity_derivation(group_candidate),
        encoding="utf-8",
    )
    (output_dir / "GeneratedHidden001RightInverseProof.lean").write_text(
        _render_right_inverse_derivation(group_candidate),
        encoding="utf-8",
    )

    report = {
        "status": "DEVELOPMENT_INTEGRATION_CONTROL_COMPLETE",
        "training_artifact_sha256": training_digest,
        "evaluation_artifact_loaded": False,
        "associativity_control": {
            "candidate_id": assoc_candidate["candidate_id"],
            "candidate_status": assoc_candidate["candidate_status"],
            "selected_proposal_id": associativity_id,
            "finite_model_status": assoc_search.status,
            "finite_model_search_complete": assoc_search.search_complete,
            "finite_model_carrier_size": assoc_search.model_witness.carrier_size,
        },
        "group_reference_control": {
            "candidate_id": group_candidate["candidate_id"],
            "candidate_status": group_candidate["candidate_status"],
            "selected_axiom_count": len(group_candidate["axioms"]),
            "selected_axiom_ids": [item["id"] for item in group_candidate["axioms"]],
            "selected_proposal_ids": selected_group_axiom_ids,
            "proposal_sources": sorted((PAIRWISE, FINGERPRINT)),
            "right_identity_proposal_id": proposal_ids["right_identity"],
            "right_identity_proposal_sources": sorted(right_identity_sources),
            "right_inverse_proposal_id": proposal_ids["right_inverse"],
            "right_inverse_proposal_sources": sorted(right_inverse_sources),
            "right_identity_remains_conjecture_in_candidate_json": (
                next(item for item in group_candidate["predicted_consequences"]
                     if item["id"] == "CONJ-RIGHT-IDENTITY")["status"] == "conjecture"
            ),
            "right_inverse_remains_conjecture_in_candidate_json": (
                next(item for item in group_candidate["predicted_consequences"]
                     if item["id"] == "CONJ-RIGHT-INVERSE")["status"] == "conjecture"
            ),
            "finite_model_status": group_search.status,
            "finite_model_search_complete": group_search.search_complete,
            "finite_model_carrier_size": group_search.model_witness.carrier_size,
            "right_identity_bounded_countermodel_status": next(
                item.status for item in group_search.consequences
                if item.consequence_id == "CONJ-RIGHT-IDENTITY"
            ),
            "right_inverse_bounded_countermodel_status": next(
                item.status for item in group_search.consequences
                if item.consequence_id == "CONJ-RIGHT-INVERSE"
            ),
            "generic_right_identity_lean_proof_generated": True,
            "generic_right_inverse_lean_proof_generated": True,
            "axiom_count_reduction_from_four_law_reference": 1,
        },
        "pairwise_complete": next(
            item for item in proposal_result["proposers"] if item["proposer"] == PAIRWISE
        )["complete"],
        "fingerprint_complete": next(
            item for item in proposal_result["proposers"] if item["proposer"] == FINGERPRINT
        )["complete"],
        "assurance_boundary": (
            "All group equations are known reference laws, explicitly selected as a development control. "
            "The proposer outputs and algorithmic agreement test integration, not mathematical discovery. "
            "The right-identity and right-inverse formulas are kept in predicted_consequences and "
            "both are derived in Lean from the three candidate assumption fields. A size-two finite witness "
            "proves satisfiability only for that "
            "interpretation; bounded absence of a countermodel is not theorem evidence. No Mathlib "
            "equivalence, uniqueness, novelty, or blind held-out evaluation is claimed."
        ),
    }
    _write_json(output_dir / "GeneratedHidden001PipelineReport.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training-artifact", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.training_artifact, args.output_dir)
    print(
        f"{report['status']}: assoc_model_size="
        f"{report['associativity_control']['finite_model_carrier_size']}; "
        f"group_model_size={report['group_reference_control']['finite_model_carrier_size']}; "
        f"evaluation_artifact_loaded={report['evaluation_artifact_loaded']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
