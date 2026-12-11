"""Generate Lean-kernel-checkable certificates for finite countermodels.

The Python finite-model search is a proposer. This module validates its
serialized witness shape and emits a concrete Fin n structure instance whose
axioms and selected falsified consequence are checked by Lean's kernel.
It does not prove that the search was exhaustive or that no other models exist.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import re
from pathlib import Path
from typing import Any

if __package__:
    from .generative_schema import CandidateValidationError, load_candidate_documents, validate_candidate_document
    from .lean_import import _candidate_namespace, _safe_name
    from .finite_models import (
        COUNTERMODEL_FOUND,
        FINITE_MODEL_FOUND,
        NO_PROOF_CLAIM,
        PROVED_THEOREM_CONFLICT,
    )
else:
    from generative_schema import CandidateValidationError, load_candidate_documents, validate_candidate_document
    from lean_import import _candidate_namespace, _safe_name
    from finite_models import (
        COUNTERMODEL_FOUND,
        FINITE_MODEL_FOUND,
        NO_PROOF_CLAIM,
        PROVED_THEOREM_CONFLICT,
    )


class FiniteCertificateError(ValueError):
    """Raised when a finite search witness cannot be safely certified."""


def _fail(path: str, message: str) -> None:
    raise FiniteCertificateError(f"{path}: {message}")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise FiniteCertificateError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _reject_float(value: str) -> None:
    raise FiniteCertificateError(f"floating-point JSON number {value!r} is not permitted")


def _reject_constant(value: str) -> None:
    raise FiniteCertificateError(f"non-standard JSON constant {value!r} is not permitted")


def _load_strict_json(path: str | Path, label: str) -> tuple[dict[str, Any], bytes]:
    try:
        raw = Path(path).read_bytes()
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
        )
    except FiniteCertificateError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise FiniteCertificateError(f"cannot load {label}: {exc}") from exc
    if not isinstance(value, dict):
        _fail(label, "top-level JSON value must be an object")
    return value, raw


def _check_integer(value: Any, path: str, *, minimum: int, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(path, "must be an integer (booleans are not integers here)")
    if value < minimum or (maximum is not None and value > maximum):
        upper = f" and <= {maximum}" if maximum is not None else ""
        _fail(path, f"must be >= {minimum}{upper}")
    return value


def validate_witness(
    candidate: dict[str, Any],
    witness: Any,
    *,
    min_carrier_size: int | None = None,
    max_carrier_size: int | None = None,
) -> tuple[int, dict[str, dict[str, Any]]]:
    """Validate a serialized witness against the candidate signature exactly.

    Function tables must contain every argument tuple exactly once in the
    canonical lexicographic order used by the searcher.
    """
    validate_candidate_document(candidate)
    if not isinstance(witness, dict):
        _fail("countermodel", "must be an object")
    required = {"carrier", "carrier_size", "nontrivial", "symbols"}
    if set(witness) != required:
        _fail("countermodel", f"fields must be exactly {sorted(required)}")

    size = _check_integer(witness["carrier_size"], "countermodel.carrier_size", minimum=1)
    if min_carrier_size is not None and size < min_carrier_size:
        _fail("countermodel.carrier_size", "is below the declared search lower bound")
    if max_carrier_size is not None and size > max_carrier_size:
        _fail("countermodel.carrier_size", "is above the declared search upper bound")
    carrier = witness["carrier"]
    if not isinstance(carrier, list) or len(carrier) != size:
        _fail("countermodel.carrier", "must be the canonical carrier [0, ..., n-1]")
    for index, value in enumerate(carrier):
        _check_integer(value, f"countermodel.carrier[{index}]", minimum=0, maximum=size - 1)
        if value != index:
            _fail("countermodel.carrier", "must be the canonical carrier [0, ..., n-1]")
    if not isinstance(witness["nontrivial"], bool) or witness["nontrivial"] != (size > 1):
        _fail("countermodel.nontrivial", "must be a boolean matching the carrier cardinality")

    raw_symbols = witness["symbols"]
    specs = candidate["signature"]["symbols"]
    if not isinstance(raw_symbols, list) or len(raw_symbols) != len(specs):
        _fail("countermodel.symbols", "must contain exactly one entry per declared symbol")

    parsed: dict[str, dict[str, Any]] = {}
    for index, (spec, raw) in enumerate(zip(specs, raw_symbols)):
        path = f"countermodel.symbols[{index}]"
        if not isinstance(raw, dict):
            _fail(path, "must be an object")
        expected_id = spec["id"]
        kind = spec["kind"]
        if raw.get("symbol_id") != expected_id or raw.get("kind") != kind:
            _fail(path, "symbol ID/order or kind does not match the candidate signature")
        if expected_id in parsed:
            _fail(path, f"duplicate symbol {expected_id!r}")

        if kind == "constant":
            if set(raw) != {"symbol_id", "kind", "value"}:
                _fail(path, "constant entry fields are invalid")
            value = _check_integer(raw["value"], f"{path}.value", minimum=0, maximum=size - 1)
            parsed[expected_id] = {"kind": "constant", "value": value}
            continue

        arity = len(spec["input_sorts"])
        if set(raw) != {"symbol_id", "kind", "arity", "table"}:
            _fail(path, "function entry fields are invalid")
        _check_integer(raw["arity"], f"{path}.arity", minimum=1)
        if raw["arity"] != arity:
            _fail(f"{path}.arity", "does not match the declared function arity")
        table = raw["table"]
        if not isinstance(table, list):
            _fail(f"{path}.table", "must be an array")
        expected_arguments = list(itertools.product(range(size), repeat=arity))
        if len(table) != len(expected_arguments):
            _fail(f"{path}.table", f"must contain exactly {len(expected_arguments)} rows")
        values: list[int] = []
        for row_index, (row, arguments) in enumerate(zip(table, expected_arguments)):
            row_path = f"{path}.table[{row_index}]"
            if not isinstance(row, dict) or set(row) != {"arguments", "value"}:
                _fail(row_path, "must contain exactly arguments and value")
            actual_arguments = row["arguments"]
            if not isinstance(actual_arguments, list) or len(actual_arguments) != arity:
                _fail(row_path, "arguments must be a complete arity-sized list")
            checked_arguments = tuple(
                _check_integer(value, f"{row_path}.arguments[{argument_index}]", minimum=0, maximum=size - 1)
                for argument_index, value in enumerate(actual_arguments)
            )
            if checked_arguments != arguments:
                _fail(row_path, "argument tuple is missing, duplicated, or out of canonical order")
            values.append(
                _check_integer(row["value"], f"{row_path}.value", minimum=0, maximum=size - 1)
            )
        parsed[expected_id] = {"kind": "function", "arity": arity, "values": values}

    return size, parsed


def _render_term(term: dict[str, Any], variables: dict[str, str], symbol_names: dict[str, str]) -> str:
    if "variable" in term:
        return variables[term["variable"]]
    if "constant" in term:
        return symbol_names[term["constant"]]
    application = term["apply"]
    function = symbol_names[application["symbol"]]
    arguments = [
        f"({_render_term(argument, variables, symbol_names)})"
        for argument in application["arguments"]
    ]
    return function if not arguments else function + " " + " ".join(arguments)


def _render_formula(
    formula: dict[str, Any],
    variables: dict[str, str],
    symbol_names: dict[str, str],
    carrier_type: str,
) -> str:
    if "equals" in formula:
        left, right = formula["equals"]
        return (
            f"({_render_term(left, variables, symbol_names)} = "
            f"{_render_term(right, variables, symbol_names)})"
        )
    if "not" in formula:
        return f"(¬{_render_formula(formula['not'], variables, symbol_names, carrier_type)})"
    if "and" in formula:
        return "(" + " ∧ ".join(
            _render_formula(item, variables, symbol_names, carrier_type) for item in formula["and"]
        ) + ")"
    if "or" in formula:
        return "(" + " ∨ ".join(
            _render_formula(item, variables, symbol_names, carrier_type) for item in formula["or"]
        ) + ")"
    if "implies" in formula:
        condition = _render_formula(formula["implies"]["if"], variables, symbol_names, carrier_type)
        result = _render_formula(formula["implies"]["then"], variables, symbol_names, carrier_type)
        return f"({condition} → {result})"
    for quantifier in ("forall", "exists"):
        if quantifier in formula:
            declaration = formula[quantifier]
            nested = dict(variables)
            binders: list[str] = []
            for variable in declaration["variables"]:
                lean_name = _safe_name(variable, "v_")
                nested[variable] = lean_name
                binders.append(f"({lean_name} : {carrier_type})")
            body = _render_formula(declaration["body"], nested, symbol_names, carrier_type)
            quantifier_symbol = "∀" if quantifier == "forall" else "∃"
            return f"({quantifier_symbol} " + " ".join(binders) + f", {body})"
    raise FiniteCertificateError("unsupported formula constructor reached renderer")


def _render_symbol_definition(
    interpretation: dict[str, Any],
    name: str,
    carrier_type: str,
    carrier_size: int,
) -> list[str]:
    if interpretation["kind"] == "constant":
        return [
            "/-- Interpretation of a candidate constant in the certified finite carrier. -/",
            f"def {name} : {carrier_type} := ({interpretation['value']} : {carrier_type})",
        ]

    arity = interpretation["arity"]
    arguments = [f"(arg{i} : {carrier_type})" for i in range(arity)]
    index = "arg0.val"
    for position in range(1, arity):
        index = f"({index} * {carrier_size} + arg{position}.val)"
    values = ", ".join(f"({value} : {carrier_type})" for value in interpretation["values"])
    table = f"([{values}] : List ({carrier_type}))"
    return [
        "/-- Finite-table interpretation of a candidate operation on the certified carrier. -/",
        f"def {name} {' '.join(arguments)} : {carrier_type} :=",
        f"  {table}.getD ({index}) (0 : {carrier_type})",
    ]


def _validate_lean_module_path(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"[A-Z][A-Za-z0-9_]*(?:\.[A-Z][A-Za-z0-9_]*)*", value
    ):
        raise FiniteCertificateError(
            "candidate_module must be a dotted Lean module path with capitalized segments"
        )
    return value


def _render_certificate(
    candidate: dict[str, Any],
    consequence: dict[str, Any],
    parsed_witness: dict[str, dict[str, Any]],
    carrier_size: int,
    source_digest: str,
    search_digest: str,
    candidate_module: str = "UmsdLean.GeneratedCandidates",
) -> str:
    validate_candidate_document(candidate)
    candidate_module = _validate_lean_module_path(candidate_module)
    if candidate["definition"]["extends"]:
        raise FiniteCertificateError("definition.extends is not supported by certificate v1")
    for field in ("maps", "equivalences", "derived_constructions"):
        if candidate[field]:
            raise FiniteCertificateError(f"{field} is not supported by certificate v1")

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
    metadata_assessment = (
        PROVED_THEOREM_CONFLICT
        if consequence["status"] == "proved_theorem"
        else NO_PROOF_CLAIM
    )
    metadata_name = _safe_name(
        f"{candidate['candidate_id']}:{consequence['id']}",
        "proof_metadata_assessment_",
    )
    # A certificate is a separate generated Lean module. Keep every generated
    # declaration, including tactic-created auxiliaries, under a namespace that
    # is unique to both source artifacts. Candidate/axiom IDs intentionally recur
    # across candidate corpora, so a shared namespace causes environment collisions.
    certificate_identity = (
        f"{candidate['candidate_id']}:{consequence['id']}:{source_digest}:{search_digest}"
    )
    certificate_namespace = (
        "Certificate_" + hashlib.sha256(certificate_identity.encode("utf-8")).hexdigest()
    )

    lines = [
        f"import {candidate_module}",
        "",
        "/-",
        "Generated finite countermodel certificate.",
        f"Candidate corpus SHA-256: {source_digest}",
        f"Finite-search result SHA-256: {search_digest}",
        "All candidate axioms are checked by Lean while constructing the model.",
        "The selected predicted consequence is proved false in this model.",
        f"Candidate declaration status: {consequence['status']}.",
        f"Proof-metadata assessment: {metadata_assessment}.",
        "External proof-artifact references are metadata and are not imported or authenticated.",
        "A metadata conflict is scoped to the encoded candidate axioms and proposition.",
        "This certificate does not attest to search exhaustiveness or novelty.",
        "-/",
        "",
        f"namespace UMSDGenFiniteCertificates.{certificate_namespace}",
        "",
        "/-- Classification of external proof metadata relative to this finite witness. -/",
        f"def {metadata_name} : String := {json.dumps(metadata_assessment)}",
        "",
    ]
    carrier_type = f"Fin {carrier_size}"
    for spec in candidate["signature"]["symbols"]:
        lines.extend(
            _render_symbol_definition(
                parsed_witness[spec["id"]], symbol_names[spec["id"]],
                carrier_type, carrier_size
            )
        )
        lines.append("")

    for axiom in candidate["axioms"]:
        proof_name = _safe_name(axiom["id"], "model_axiom_")
        formula = _render_formula(axiom["formula"], {}, symbol_names, carrier_type)
        lines.extend([
            f"/-- Lean-checked proof that the finite witness satisfies candidate axiom {axiom['id']}. -/",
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
        proof_name = _safe_name(axiom["id"], "model_axiom_")
        lines.append(f"  {axiom_fields[axiom['id']]} := {proof_name}")
    lines.append("")

    consequence_name = _safe_name(consequence["id"], "predicted_")
    proposition_path = f"UMSDGen.{namespace}.{consequence_name}"
    consequence_formula = _render_formula(
        consequence["statement"], {}, symbol_names, carrier_type
    )
    refutation_name = _safe_name(consequence["id"], "finite_countermodel_")
    lines.extend([
        "/-- Kernel-checked refutation of the selected consequence in this finite model. -/",
        f"theorem {refutation_name} :",
        f"    ¬ ({proposition_path} {model_name}) := by",
        f"  change ¬ ({consequence_formula})",
        "  decide",
        "",
        f"#print axioms {refutation_name}",
    ])
    for axiom in candidate["axioms"]:
        lines.append(f"#print axioms {_safe_name(axiom['id'], 'model_axiom_')}")
    lines.extend(["", f"end UMSDGenFiniteCertificates.{certificate_namespace}", ""])
    rendered = "\n".join(lines)
    if re.search(r"(?m)^\s*(?:axiom|sorry|admit)\b", rendered):
        raise FiniteCertificateError("generated certificate unexpectedly contains a forbidden proof token")
    return rendered


def generate_finite_countermodel_certificate(
    corpus_path: str | Path,
    search_result_path: str | Path,
    *,
    candidate_id: str,
    consequence_id: str,
    output_path: str | Path,
    candidate_module: str = "UmsdLean.GeneratedCandidates",
) -> str:
    """Validate a search witness and emit a Lean proof certificate.

    candidate_module names the Lean module generated from the same candidate
    corpus. The default retains the original shared GeneratedCandidates module.
    """
    _, corpus_bytes = _load_strict_json(corpus_path, "candidate corpus")
    search_result, search_bytes = _load_strict_json(search_result_path, "finite-search result")
    try:
        candidate_documents = load_candidate_documents(corpus_path)
    except CandidateValidationError as exc:
        raise FiniteCertificateError(f"candidate corpus validation failed: {exc}") from exc
    candidates = [item for item in candidate_documents if item["candidate_id"] == candidate_id]
    if len(candidates) != 1:
        _fail("candidate_id", "must identify exactly one candidate in the corpus")
    candidate = candidates[0]
    if search_result.get("candidate_id") != candidate_id:
        _fail("search_result.candidate_id", "does not match the selected candidate")
    if search_result.get("status") != FINITE_MODEL_FOUND:
        _fail("search_result.status", "must equal FINITE_MODEL_FOUND")

    bounds = search_result.get("carrier_size_range")
    if not isinstance(bounds, list) or len(bounds) != 2:
        _fail("search_result.carrier_size_range", "must be a two-element integer array")
    lower = _check_integer(bounds[0], "search_result.carrier_size_range[0]", minimum=1)
    upper = _check_integer(bounds[1], "search_result.carrier_size_range[1]", minimum=1)
    if lower > upper:
        _fail("search_result.carrier_size_range", "lower bound must not exceed upper bound")

    consequences = search_result.get("consequences")
    if not isinstance(consequences, list):
        _fail("search_result.consequences", "must be an array")
    results = [
        item for item in consequences
        if isinstance(item, dict) and item.get("consequence_id") == consequence_id
    ]
    if len(results) != 1:
        _fail("consequence_id", "must identify exactly one consequence result")
    result = results[0]
    if result.get("status") != COUNTERMODEL_FOUND:
        _fail("search_result.consequence.status", "must equal COUNTERMODEL_FOUND")
    consequence_matches = [
        item for item in candidate["predicted_consequences"] if item["id"] == consequence_id
    ]
    if len(consequence_matches) != 1:
        _fail("consequence_id", "is not declared in the selected candidate")
    selected_consequence = consequence_matches[0]
    declared_status = selected_consequence["status"]
    expected_assessment = (
        PROVED_THEOREM_CONFLICT
        if declared_status == "proved_theorem"
        else NO_PROOF_CLAIM
    )
    if result.get("declared_consequence_status") != declared_status:
        _fail(
            "search_result.consequence.declared_consequence_status",
            "does not match the candidate's declared consequence status",
        )
    if result.get("proof_metadata_assessment") != expected_assessment:
        _fail(
            "search_result.consequence.proof_metadata_assessment",
            "does not match the verified witness and candidate metadata",
        )
    carrier_size, parsed_witness = validate_witness(
        candidate,
        result.get("countermodel"),
        min_carrier_size=lower,
        max_carrier_size=upper,
    )

    rendered = _render_certificate(
        candidate,
        selected_consequence,
        parsed_witness,
        carrier_size,
        hashlib.sha256(corpus_bytes).hexdigest(),
        hashlib.sha256(search_bytes).hexdigest(),
        _validate_lean_module_path(candidate_module),
    )
    output = Path(output_path)
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
    except OSError as exc:
        raise FiniteCertificateError(f"cannot write Lean certificate: {exc}") from exc
    return rendered


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path, help="validated candidate JSON corpus")
    parser.add_argument("search_result", type=Path, help="serialized finite-search result")
    parser.add_argument("--candidate-id", required=True)
    parser.add_argument("--consequence-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--candidate-module",
        default="UmsdLean.GeneratedCandidates",
        help="Lean module containing the candidate structures generated from corpus",
    )
    args = parser.parse_args(argv)
    generate_finite_countermodel_certificate(
        args.corpus,
        args.search_result,
        candidate_id=args.candidate_id,
        consequence_id=args.consequence_id,
        output_path=args.output,
        candidate_module=args.candidate_module,
    )
    print(
        f"Generated Lean certificate for {args.candidate_id}/{args.consequence_id}; "
        "Lean must compile it to certify the supplied finite model."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
