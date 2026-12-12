#!/usr/bin/env python3
"""Finite countermodel ablations for the three-law HIDDEN-001 group control.

The script removes one known reference law at a time and searches all
interpretations on a two-element carrier for a model of the remaining laws
that falsifies the omitted law. The search result is independently converted
into a Lean-kernel-checkable finite countermodel certificate.

These are finite countermodels to entailment claims, not a discovery result.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from umsd.finite_models import COUNTERMODEL_FOUND, FINITE_MODEL_FOUND, search_finite_models
from umsd.generative_schema import load_candidate_documents, validate_candidate_document
from umsd.lean_finite_certificate import generate_finite_countermodel_certificate
from umsd.lean_import import render_lean_module
from run_umsd_hidden001_development_pipeline import _canonical_reference_formulas

LAW_ORDER = ("associativity", "left_identity", "left_inverse")
OUTPUTS = {
    "associativity": (
        "GeneratedHidden001AblateAssociativityCandidate",
        "GeneratedHidden001AblateAssociativityCountermodel",
    ),
    "left_identity": (
        "GeneratedHidden001AblateLeftIdentityCandidate",
        "GeneratedHidden001AblateLeftIdentityCountermodel",
    ),
    "left_inverse": (
        "GeneratedHidden001AblateLeftInverseCandidate",
        "GeneratedHidden001AblateLeftInverseCountermodel",
    ),
}


def _write_json(path: Path, value: Any) -> bytes:
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return raw


def _ablation_candidate(
    base: dict[str, Any],
    omitted_law: str,
    formulas: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    candidate = copy.deepcopy(base)
    omitted_formula = formulas[omitted_law]
    retained = [
        copy.deepcopy(axiom)
        for axiom in candidate["axioms"]
        if axiom["formula"] != omitted_formula
    ]
    if len(candidate["axioms"]) != 3 or len(retained) != 2:
        raise RuntimeError(
            f"{omitted_law}: expected a three-law base package and exactly two retained axioms"
        )
    candidate["candidate_id"] = (
        "HIDDEN001-ABLATE-" + omitted_law.upper().replace("_", "-") + "-001"
    )
    candidate["candidate_status"] = "KNOWN_REFERENCE_CONTROL"
    candidate["definition"]["name"] = (
        "Known three-law group reference with " + omitted_law.replace("_", " ") + " omitted"
    )
    candidate["axioms"] = retained
    candidate["predicted_consequences"] = [{
        "id": "CONJ-OMITTED-" + omitted_law.upper().replace("_", "-"),
        "label": "Omitted reference law; expected to fail without its own assumption",
        "statement": copy.deepcopy(omitted_formula),
        "status": "conjecture",
        "uses_axioms": [item["id"] for item in retained],
    }]
    provenance = candidate["provenance"]
    provenance["source_corpus"] = list(provenance["source_corpus"]) + [
        "ablation_parent_candidate:" + base["candidate_id"]
    ]
    provenance["source_references"] = [
        "derived_from_known_reference_candidate:" + base["candidate_id"],
        "omitted_reference_law:" + omitted_law,
        "countermodel_scope:all_interpretations_on_carrier_size_2",
        "discovery_claim:false",
    ]
    provenance["source_license_status"] = (
        "synthetic_repository_reference_control_no_external_data"
    )
    provenance["extraction_method"] = (
        "manual_known_reference_law_ablation_followed_by_exhaustive_finite_search"
    )
    provenance["search_grammar"] = (
        "same one-sorted signature; retain two of associativity, left identity, "
        "left inverse; test the omitted universally quantified equation"
    )
    provenance["proposer"] = {
        "name": "UMSD-GEN-REFERENCE-AXIOM-ABLATION-CONTROL",
        "version": "1.0",
    }
    provenance["seed"] = None
    provenance["compute_budget"] = {
        "unit": "finite_interpretations",
        "limit": 1_000,
    }
    provenance["stopping_reason"] = (
        "complete enumeration of every operation/unary/constant interpretation "
        "on carrier size 2; no discovery or theorem promotion"
    )
    validate_candidate_document(candidate)
    return candidate


def run(group_candidate_path: Path, output_dir: Path) -> dict[str, Any]:
    candidates = load_candidate_documents(group_candidate_path)
    if len(candidates) != 1:
        raise RuntimeError("group candidate corpus must contain exactly one candidate")
    base = candidates[0]
    formulas = _canonical_reference_formulas()
    expected_base = {
        json.dumps(formulas[name], sort_keys=True, separators=(",", ":"))
        for name in LAW_ORDER
    }
    actual_base = {
        json.dumps(item["formula"], sort_keys=True, separators=(",", ":"))
        for item in base["axioms"]
    }
    if len(base["axioms"]) != 3 or actual_base != expected_base:
        raise RuntimeError(
            "ablation runner requires exactly associativity, left identity, and left inverse"
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    result_records: dict[str, Any] = {}
    candidate_artifacts: list[str] = []
    for law in LAW_ORDER:
        candidate_module_name, certificate_module_name = OUTPUTS[law]
        candidate = _ablation_candidate(base, law, formulas)
        corpus = {
            "corpus_id": (
                "UMSD-GEN-HIDDEN-001-ABLATION-" + law.upper().replace("_", "-")
            ),
            "schema_id": "UMSD-GEN-CANDIDATE",
            "schema_version": "1.1.0",
            "candidates": [candidate],
        }
        corpus_path = output_dir / (candidate_module_name + ".json")
        corpus_bytes = _write_json(corpus_path, corpus)
        digest = hashlib.sha256(corpus_bytes).hexdigest()

        candidate_lean_path = output_dir / (candidate_module_name + ".lean")
        candidate_lean_path.write_text(
            render_lean_module([candidate], digest), encoding="utf-8"
        )
        search = search_finite_models(
            candidate,
            min_carrier_size=2,
            max_carrier_size=2,
            max_interpretations=1_000,
            max_formula_evaluations=2_000_000,
        )
        search_json = search.as_dict()
        consequence_id = candidate["predicted_consequences"][0]["id"]
        consequence_result = search_json["consequences"][0]
        if (
            search.status != FINITE_MODEL_FOUND
            or not search.search_complete
            or consequence_result["status"] != COUNTERMODEL_FOUND
            or consequence_result["countermodel"] is None
        ):
            raise RuntimeError(
                f"{law}: failed to find a complete size-two countermodel: "
                f"{search.status}; {search.stop_reason}; "
                f"{consequence_result['status']}"
            )

        search_path = output_dir / (candidate_module_name + "Search.json")
        _write_json(search_path, search_json)
        certificate_path = output_dir / (certificate_module_name + ".lean")
        generate_finite_countermodel_certificate(
            corpus_path,
            search_path,
            candidate_id=candidate["candidate_id"],
            consequence_id=consequence_id,
            output_path=certificate_path,
            candidate_module="UmsdLean." + candidate_module_name,
        )
        witness = consequence_result["countermodel"]
        result_records[law] = {
            "candidate_id": candidate["candidate_id"],
            "retained_axiom_count": len(candidate["axioms"]),
            "omitted_law_id": consequence_id,
            "finite_model_status": search.status,
            "search_complete": search.search_complete,
            "interpretations_examined": search.interpretations_examined,
            "formula_evaluations": search.formula_evaluations,
            "countermodel_status": consequence_result["status"],
            "countermodel_carrier_size": witness["carrier_size"],
            "countermodel_symbols": witness["symbols"],
            "lean_certificate_generated": certificate_path.name,
        }
        candidate_artifacts.extend([
            corpus_path.name,
            candidate_lean_path.name,
            search_path.name,
            certificate_path.name,
        ])

    report = {
        "status": "THREE_LAW_ABLATION_CONTROLS_COMPLETE",
        "base_candidate_id": base["candidate_id"],
        "base_axiom_count": len(base["axioms"]),
        "carrier_size_searched": 2,
        "all_interpretations_exhausted_for_each_ablation": True,
        "ablation_results": result_records,
        "assurance_boundary": (
            "For each retained pair of axioms, an explicit finite structure "
            "satisfies both retained equations and falsifies the omitted law. "
            "Each witness is a semantic counterexample to entailment of that law "
            "by the other two in the declared signature. Lean certificates check "
            "the finite tables. This establishes independence of these three "
            "axioms relative to first-order structures, but does not establish "
            "novelty, discovery, or equivalence to an external library structure."
        ),
        "generated_artifacts": candidate_artifacts,
    }
    _write_json(output_dir / "GeneratedHidden001AxiomAblationReport.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group-candidate", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.group_candidate, args.output_dir)
    print(
        f"{report['status']}: "
        f"ablations={len(report['ablation_results'])}; "
        f"all_size_two_interpretations_exhausted="
        f"{report['all_interpretations_exhausted_for_each_ablation']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
