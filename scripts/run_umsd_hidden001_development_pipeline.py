#!/usr/bin/env python3
"""Run the public HIDDEN-001 integration control using training evidence only.

This is a software-pipeline integration fixture, not a blind experiment or a
claim of discovering group theory: the associativity target is a known
reference equation selected explicitly to test proposal-to-package plumbing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from umsd.lean_import import render_lean_module
from umsd.multisymbol_observations import load_training_input
from umsd.multisymbol_proposers import run_training_proposers
from umsd.multisymbol_candidate_package import assemble_candidate_document
from umsd.finite_models import search_finite_models
from umsd.lean_finite_model_certificate import generate_finite_model_certificate


def is_associativity(formula: dict[str, Any]) -> bool:
    if set(formula) != {"forall"}:
        return False
    quantified = formula["forall"]
    if quantified.get("variables") != ["x", "y", "z"]:
        return False
    body = quantified.get("body")
    if not isinstance(body, dict) or set(body) != {"equals"}:
        return False
    left, right = body["equals"]
    lhs = {
        "apply": {"symbol": "f0", "arguments": [
            {"apply": {"symbol": "f0", "arguments": [
                {"variable": "x"}, {"variable": "y"}
            ]}},
            {"variable": "z"},
        ]}
    }
    rhs = {
        "apply": {"symbol": "f0", "arguments": [
            {"variable": "x"},
            {"apply": {"symbol": "f0", "arguments": [
                {"variable": "y"}, {"variable": "z"}
            ]}},
        ]}
    }
    return (left, right) in ((lhs, rhs), (rhs, lhs))


def write_json(path: Path, value: Any) -> bytes:
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return raw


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

    found_by_proposer: dict[str, dict[str, Any]] = {}
    for proposer_run in proposal_result["proposers"]:
        matches = [item for item in proposer_run["proposals"] if is_associativity(item["formula"])]
        if len(matches) != 1:
            raise RuntimeError(
                f"{proposer_run['proposer']} produced {len(matches)} exact normalized associativity candidates"
            )
        found_by_proposer[proposer_run["proposer"]] = matches[0]
    proposal_ids = {item["proposal_id"] for item in found_by_proposer.values()}
    if len(proposal_ids) != 1:
        raise RuntimeError("pairwise and fingerprint paths disagree on normalized associativity proposal ID")
    selected_id = next(iter(proposal_ids))

    candidate = assemble_candidate_document(
        training,
        proposal_result,
        selected_proposal_ids=[selected_id],
        source_sha256=training_digest,
        candidate_id="HIDDEN001-ASSOCIATIVITY-INTEGRATION-001",
        definition_name="Explicitly selected one-equation development control",
        source_license_status="synthetic_repository_fixture_no_external_data",
        source_references=["HIDDEN-001-development-integration-control"],
        max_recheck_assignment_checks=1_000_000,
    )
    corpus = {
        "corpus_id": "UMSD-GEN-HIDDEN-001-DEVELOPMENT-INTEGRATION-CORPUS",
        "schema_id": "UMSD-GEN-CANDIDATE",
        "schema_version": "1.1.0",
        "candidates": [candidate],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    corpus_path = output_dir / "GeneratedHidden001Candidate.json"
    corpus_bytes = write_json(corpus_path, corpus)
    corpus_digest = hashlib.sha256(corpus_bytes).hexdigest()

    candidate_module_path = output_dir / "GeneratedHidden001Candidate.lean"
    candidate_module_path.write_text(
        render_lean_module([candidate], corpus_digest), encoding="utf-8"
    )

    search = search_finite_models(
        candidate,
        min_carrier_size=2,
        max_carrier_size=2,
        max_interpretations=1_000,
        max_formula_evaluations=2_000_000,
    )
    search_path = output_dir / "GeneratedHidden001FiniteSearch.json"
    search_bytes = write_json(search_path, search.as_dict())
    if search.model_witness is None:
        raise RuntimeError(
            f"no nontrivial finite model witness found: {search.status}; {search.stop_reason}"
        )

    certificate_path = output_dir / "GeneratedHidden001FiniteModel.lean"
    generate_finite_model_certificate(
        corpus_path,
        search_path,
        candidate_id=candidate["candidate_id"],
        output_path=certificate_path,
        candidate_module="UmsdLean.GeneratedHidden001Candidate",
    )

    report = {
        "status": "DEVELOPMENT_INTEGRATION_CONTROL_COMPLETE",
        "candidate_id": candidate["candidate_id"],
        "candidate_status": candidate["candidate_status"],
        "selected_proposal_id": selected_id,
        "proposal_sources": sorted(found_by_proposer),
        "pairwise_complete": next(x for x in proposal_result["proposers"] if x["proposer"].endswith("PAIR_ENUMERATOR"))["complete"],
        "fingerprint_complete": next(x for x in proposal_result["proposers"] if x["proposer"].endswith("FUNCTION_FINGERPRINT"))["complete"],
        "training_artifact_sha256": training_digest,
        "candidate_corpus_sha256": corpus_digest,
        "finite_model_status": search.status,
        "finite_model_search_complete": search.search_complete,
        "finite_model_carrier_size": search.model_witness.carrier_size,
        "evaluation_artifact_loaded": False,
        "assurance_boundary": (
            "Associativity is a known reference equation explicitly selected to test integration; "
            "this is not a discovery result. The finite witness is checked by Lean against the "
            "candidate's single axiom. No group characterization, equivalence, novelty, or blind "
            "held-out evaluation is claimed."
        ),
    }
    write_json(output_dir / "GeneratedHidden001PipelineReport.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training-artifact", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.training_artifact, args.output_dir)
    print(
        f"{report['status']}: {report['candidate_id']}; "
        f"finite_model_size={report['finite_model_carrier_size']}; "
        f"evaluation_artifact_loaded={report['evaluation_artifact_loaded']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
