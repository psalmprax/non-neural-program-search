"""Lean-kernel-checkable positive finite-model certificates for UMSD-GEN.

A finite model witness is a concrete interpretation satisfying every declared
candidate axiom. The Python search proposes the witness; this module validates
it independently and emits Lean proofs of each axiom plus a Nonempty model
instance. It does not prove that the candidate has no other models, is
consistent in an infinitary metatheory, or is equivalent to a reference theory.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

if __package__:
    from .generative_schema import CandidateValidationError, load_candidate_documents, validate_candidate_document
    from .lean_finite_certificate import (
        FiniteCertificateError,
        _load_strict_json,
        _render_formula,
        _render_symbol_definition,
        _safe_name,
        _validate_lean_module_path,
        validate_witness,
    )
    from .lean_import import _candidate_namespace
    from .finite_models import (
        FINITE_MODEL_FOUND,
        SymbolInterpretation,
        _BudgetExhausted,
        _EvaluationBudget,
        _formula_value,
    )
else:
    from generative_schema import CandidateValidationError, load_candidate_documents, validate_candidate_document
    from lean_finite_certificate import (
        FiniteCertificateError,
        _load_strict_json,
        _render_formula,
        _render_symbol_definition,
        _safe_name,
        _validate_lean_module_path,
        validate_witness,
    )
    from lean_import import _candidate_namespace
    from finite_models import (
        FINITE_MODEL_FOUND,
        SymbolInterpretation,
        _BudgetExhausted,
        _EvaluationBudget,
        _formula_value,
    )


class FiniteModelCertificateError(ValueError):
    """Raised when a positive finite-model witness cannot be certified."""


def _fail(path: str, message: str) -> None:
    raise FiniteModelCertificateError(f"{path}: {message}")


def _assert_witness_satisfies_axioms(
    candidate: dict[str, Any],
    parsed_witness: dict[str, dict[str, Any]],
    carrier_size: int,
    *,
    max_formula_evaluations: int = 2_000_000,
) -> None:
    """Independently re-evaluate every candidate axiom on the supplied witness."""
    interpretation: dict[str, SymbolInterpretation] = {}
    for spec in candidate["signature"]["symbols"]:
        raw = parsed_witness[spec["id"]]
        if spec["kind"] == "constant":
            interpretation[spec["id"]] = SymbolInterpretation(
                spec["id"], "constant", 0, (raw["value"],)
            )
        else:
            interpretation[spec["id"]] = SymbolInterpretation(
                spec["id"],
                "function",
                len(spec["input_sorts"]),
                tuple(raw["values"]),
            )
    budget = _EvaluationBudget(max_formula_evaluations)
    for axiom in candidate["axioms"]:
        try:
            holds = _formula_value(
                axiom["formula"], {}, interpretation, carrier_size, budget
            )
        except _BudgetExhausted as exc:
            _fail("witness", f"axiom recheck budget exhausted: {exc}")
        if not holds:
            _fail(
                "witness",
                f"does not satisfy candidate axiom {axiom['id']!r}",
            )


def render_finite_model_certificate(
    candidate: dict[str, Any],
    witness: dict[str, Any],
    *,
    source_digest: str,
    search_digest: str,
    candidate_module: str,
    search_complete: bool,
) -> str:
    """Render a Lean proof that one finite interpretation satisfies all axioms."""
    validate_candidate_document(candidate)
    if candidate["definition"]["extends"]:
        _fail("candidate.definition.extends", "non-empty extensions are unsupported")
    for field in ("maps", "equivalences", "derived_constructions"):
        if candidate[field]:
            _fail(f"candidate.{field}", "non-empty declarations are unsupported")
    if len(source_digest) != 64 or any(ch not in "0123456789abcdef" for ch in source_digest):
        _fail("source_digest", "must be a lowercase SHA-256 digest")
    if len(search_digest) != 64 or any(ch not in "0123456789abcdef" for ch in search_digest):
        _fail("search_digest", "must be a lowercase SHA-256 digest")
    if not isinstance(search_complete, bool):
        _fail("search_complete", "must be boolean")

    candidate_module = _validate_lean_module_path(candidate_module)
    try:
        carrier_size, parsed = validate_witness(candidate, witness)
    except FiniteCertificateError as exc:
        raise FiniteModelCertificateError(
            f"finite witness validation failed: {exc}"
        ) from exc
    _assert_witness_satisfies_axioms(candidate, parsed, carrier_size)
    namespace = _candidate_namespace(candidate)
    model_type = f"UMSDGen.{namespace}.CandidateStructure (Fin {carrier_size})"
    model_name = _safe_name(candidate["candidate_id"], "finite_model_")
    symbol_names = {
        spec["id"]: _safe_name(spec["id"], "model_symbol_")
        for spec in candidate["signature"]["symbols"]
    }
    structure_symbol_fields = {
        spec["id"]: _safe_name(spec["id"], "sym_")
        for spec in candidate["signature"]["symbols"]
    }
    axiom_fields = {
        axiom["id"]: _safe_name(axiom["id"], "law_")
        for axiom in candidate["axioms"]
    }
    certificate_identity = (
        f"{candidate['candidate_id']}:{source_digest}:{search_digest}:positive-model"
    )
    certificate_namespace = (
        "ModelCertificate_" + hashlib.sha256(
            certificate_identity.encode("utf-8")
        ).hexdigest()
    )

    lines = [
        f"import {candidate_module}",
        "",
        "/-",
        "Generated positive finite-model certificate.",
        f"Candidate corpus SHA-256: {source_digest}",
        f"Finite-search result SHA-256: {search_digest}",
        f"Finite-model search complete in requested bounds: {str(search_complete).lower()}",
        "Every declared candidate axiom is checked by Lean's kernel on this finite interpretation.",
        "The resulting model is a constructive witness for the candidate's axiom fields.",
        "This does not prove reference equivalence, uniqueness, novelty, or search exhaustiveness.",
        "-/",
        "",
        f"namespace UMSDGenFiniteModels.{certificate_namespace}",
        "",
    ]
    carrier_type = f"Fin {carrier_size}"
    for spec in candidate["signature"]["symbols"]:
        lines.extend(
            _render_symbol_definition(
                parsed[spec["id"]],
                symbol_names[spec["id"]],
                carrier_type,
                carrier_size,
            )
        )
        lines.append("")

    for axiom in candidate["axioms"]:
        proof_name = _safe_name(axiom["id"], "model_axiom_")
        formula = _render_formula(axiom["formula"], {}, symbol_names, carrier_type)
        lines.extend([
            f"/-- Lean-kernel-checked proof that the finite witness satisfies {axiom['id']}. -/",
            f"theorem {proof_name} :",
            f"    {formula} := by",
            "  decide",
            "",
        ])

    lines.extend([
        "/-- Concrete finite structure satisfying every declared candidate axiom. -/",
        f"def {model_name} : {model_type} where",
        "  carrier_nonempty := ⟨0⟩",
    ])
    for spec in candidate["signature"]["symbols"]:
        lines.append(
            f"  {structure_symbol_fields[spec['id']]} := {symbol_names[spec['id']]}"
        )
    for axiom in candidate["axioms"]:
        lines.append(
            f"  {axiom_fields[axiom['id']]} := {_safe_name(axiom['id'], 'model_axiom_')}"
        )
    existence_name = _safe_name(candidate["candidate_id"], "finite_model_exists_")
    lines.extend([
        "",
        "/-- Kernel-checked existence of the explicitly constructed finite candidate model. -/",
        f"theorem {existence_name} : Nonempty ({model_type}) := ⟨{model_name}⟩",
        "",
        f"#print axioms {existence_name}",
    ])
    for axiom in candidate["axioms"]:
        lines.append(f"#print axioms {_safe_name(axiom['id'], 'model_axiom_')}")
    lines.extend([
        "",
        f"end UMSDGenFiniteModels.{certificate_namespace}",
        "",
    ])
    rendered = "\n".join(lines)
    import re
    if re.search(r"(?m)^\s*(?:axiom|sorry|admit)\b", rendered):
        _fail("rendered_certificate", "contains a forbidden proof token")
    return rendered


def generate_finite_model_certificate(
    corpus_path: str | Path,
    search_result_path: str | Path,
    *,
    candidate_id: str,
    output_path: str | Path,
    candidate_module: str = "UmsdLean.GeneratedCandidates",
) -> str:
    """Validate a finite search result and write a positive model certificate."""
    corpus_document, corpus_bytes = _load_strict_json(corpus_path, "candidate corpus")
    search_result, search_bytes = _load_strict_json(
        search_result_path, "finite-search result"
    )
    try:
        candidates = load_candidate_documents(corpus_path)
    except CandidateValidationError as exc:
        _fail("candidate_corpus", f"validation failed: {exc}")
    matches = [item for item in candidates if item["candidate_id"] == candidate_id]
    if len(matches) != 1:
        _fail("candidate_id", "must identify exactly one candidate in the corpus")
    candidate = matches[0]
    if search_result.get("candidate_id") != candidate_id:
        _fail("search_result.candidate_id", "does not match the selected candidate")
    if search_result.get("status") != FINITE_MODEL_FOUND:
        _fail("search_result.status", "must equal FINITE_MODEL_FOUND")
    if not isinstance(search_result.get("search_complete"), bool):
        _fail("search_result.search_complete", "must be boolean")
    bounds = search_result.get("carrier_size_range")
    if not isinstance(bounds, list) or len(bounds) != 2:
        _fail("search_result.carrier_size_range", "must contain two bounds")
    lower, upper = bounds
    if (
        isinstance(lower, bool) or not isinstance(lower, int)
        or isinstance(upper, bool) or not isinstance(upper, int)
        or lower < 1 or upper < lower
    ):
        _fail("search_result.carrier_size_range", "must be an ascending positive-integer interval")
    witness = search_result.get("model_witness")
    try:
        size, _parsed = validate_witness(
            candidate, witness, min_carrier_size=lower, max_carrier_size=upper
        )
    except FiniteCertificateError as exc:
        raise FiniteModelCertificateError(
            f"search_result.model_witness validation failed: {exc}"
        ) from exc
    if size != witness["carrier_size"]:
        _fail("search_result.model_witness", "carrier size changed during witness validation")

    rendered = render_finite_model_certificate(
        candidate,
        witness,
        source_digest=hashlib.sha256(corpus_bytes).hexdigest(),
        search_digest=hashlib.sha256(search_bytes).hexdigest(),
        candidate_module=_validate_lean_module_path(candidate_module),
        search_complete=search_result["search_complete"],
    )
    output = Path(output_path)
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
    except OSError as exc:
        _fail("output_path", f"cannot write Lean certificate: {exc}")
    return rendered
