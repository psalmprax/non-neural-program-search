"""Tests for the UMSD-GEN JSON-to-Lean declaration importer."""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from umsd.generative_schema import CandidateValidationError
from umsd.lean_import import (
    LeanImportError,
    generate_lean_module,
    render_lean_module,
)

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "fixtures" / "umsd_generative_candidates_v1.json"


def read_candidates():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["candidates"]


def test_importer_emits_structures_for_semigroup_monoid_and_group(tmp_path):
    output = tmp_path / "GeneratedCandidates.lean"
    summaries = generate_lean_module(FIXTURE, output)
    source = output.read_text(encoding="utf-8")
    assert [item["definition_name"] for item in summaries] == ["Semigroup", "Monoid", "Group", "NontrivialGroup"]
    assert source.count("structure CandidateStructure (α : Type u) where") == 4
    assert source.count("carrier_nonempty : Nonempty α") == 4
    assert re.search(r"sym_mul_[0-9a-f]{10} : α → α → α", source)
    assert re.search(r"sym_one_[0-9a-f]{10} : α", source)
    assert re.search(r"sym_inv_[0-9a-f]{10} : α → α", source)
    assert "Source candidate corpus SHA-256:" in source


def test_axioms_are_structure_fields_not_global_axiom_commands():
    source = render_lean_module(read_candidates(), "a" * 64)
    assert re.search(r"(?m)^\s+law_AX_ASSOC_[0-9a-f]{10}\s*:", source)
    assert not re.search(r"(?m)^\s*(?:axiom|theorem)\s+\S+", source)


def test_consequences_are_proposition_definitions_and_never_theorems():
    source = render_lean_module(read_candidates(), "b" * 64)
    assert re.search(r"def predicted_CONJ_UNIT_UNIQUE_[0-9a-f]{10}", source)
    assert re.search(r"def predicted_CONJ_SEMIGROUP_RIGHT_IDENTITY_EXISTS_[0-9a-f]{10}", source)
    assert re.search(r"def predicted_CONJ_LEFT_CANCEL_[0-9a-f]{10}", source)
    assert "proposition only and carries no proof" in source
    assert "Declared axiom fields (metadata only)" in source
    assert not re.search(r"(?m)^\s*theorem\s+", source)
    assert not re.search(r"(?m)^\s*axiom\s+", source)


def test_rendered_formulas_refer_to_candidate_operations_and_bound_variables():
    source = render_lean_module(read_candidates(), "c" * 64)
    assert "candidate.sym_mul_" in source
    assert "∀ (v_x_" in source
    assert "∀ (v_a_" in source
    assert "→" in source
    assert "∧" in source


def test_proved_theorem_metadata_is_not_promoted_to_a_lean_proof():
    candidates = read_candidates()
    group = next(item for item in candidates if item["definition"]["name"] == "Group")
    group["predicted_consequences"][0]["status"] = "proved_theorem"
    group["predicted_consequences"][0]["proof"] = {
        "system": "Lean",
        "artifact_ref": "unverified/external-proof",
        "axiom_dependencies": ["AX-ASSOC", "AX-LEFT-UNIT", "AX-LEFT-INVERSE"],
    }
    source = render_lean_module([group], "d" * 64)
    assert "has not checked or imported its external proof artifact" in source
    assert not re.search(r"(?m)^\s*theorem\s+", source)


def test_unsupported_maps_equivalences_constructions_and_extensions_fail_closed():
    candidates = read_candidates()
    group = next(item for item in candidates if item["definition"]["name"] == "Group")

    mapped = copy.deepcopy(group)
    mapped["maps"] = [{
        "id": "MAP1", "kind": "homomorphism",
        "source_candidate_id": mapped["candidate_id"],
        "target_candidate_id": mapped["candidate_id"],
        "carrier_map_symbol": "f", "preserves_operations": [],
    }]
    with pytest.raises(LeanImportError, match="maps is metadata-only"):
        render_lean_module([mapped], "e" * 64)

    extended = copy.deepcopy(group)
    extended["definition"]["extends"] = ["GEN-ALG-MONOID-REF-001"]
    with pytest.raises(LeanImportError, match="definition.extends"):
        render_lean_module([extended], "f" * 64)

    constructed = copy.deepcopy(group)
    constructed["derived_constructions"] = [{
        "id": "SUB", "kind": "substructure", "name": "Sub", "description": "Substructure",
        "depends_on_axioms": ["AX-ASSOC"],
    }]
    with pytest.raises(LeanImportError, match="derived_constructions is metadata-only"):
        render_lean_module([constructed], "0" * 64)


def test_invalid_candidate_packages_never_reach_lean_rendering():
    candidates = read_candidates()
    malformed = copy.deepcopy(candidates[0])
    malformed["axioms"][0]["formula"]["forall"]["body"]["equals"][0] = {
        "variable": "not_bound"
    }
    with pytest.raises(CandidateValidationError, match="unbound variable"):
        render_lean_module([malformed], "1" * 64)


def test_source_digest_is_mandatory_and_output_is_deterministic():
    candidates = read_candidates()
    first = render_lean_module(candidates, "2" * 64)
    second = render_lean_module(candidates, "2" * 64)
    assert first == second
    with pytest.raises(LeanImportError, match="SHA-256"):
        render_lean_module(candidates, "bad-digest")


def test_identifier_encoding_is_deterministic_and_does_not_emit_schema_names_verbatim():
    candidates = read_candidates()
    candidate = copy.deepcopy(candidates[0])
    candidate["candidate_id"] = "GROUP.namespace-theorem"
    candidate["definition"]["name"] = "theorem / namespace"
    source = render_lean_module([candidate], "3" * 64)
    assert re.search(
        r"(?m)^namespace Candidate_GROUP_namespace_theorem_[0-9a-f]{10}$",
        source,
    )


def test_importer_translates_negation_without_promoting_it_to_a_theorem():
    source = render_lean_module(read_candidates(), "4" * 64)
    assert "¬" in source
    assert "def predicted_CONJ_SEMIGROUP_RIGHT_IDENTITY_EXISTS_" in source
    assert "def predicted_CONJ_LEFT_CANCEL_" in source
    assert not re.search(r"(?m)^\s*theorem\s+", source)
