"""Import bounded UMSD-GEN candidate packages as Lean structure declarations.

The importer emits model types with axiom fields and proposition definitions for
predicted consequences. It never emits global Lean axiom or theorem commands,
and it does not verify external proof-artifact references.
"""
from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path
from typing import Any

if __package__:
    from .generative_schema import (
        CandidateValidationError,
        load_candidate_documents,
        validate_candidate_document,
    )
else:
    # Direct script execution places src/umsd on sys.path. Import the sibling
    # standard-library-only module without executing umsd/__init__.py, which
    # deliberately imports the heavier scientific stack for package users.
    from generative_schema import (
        CandidateValidationError,
        load_candidate_documents,
        validate_candidate_document,
    )


class LeanImportError(ValueError):
    """Raised when a valid candidate uses constructs outside importer v1."""


def _safe_name(value: str, prefix: str) -> str:
    """Map schema identifiers to deterministic, collision-resistant Lean names."""
    slug = re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_") or "item"
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:10]
    return f"{prefix}{slug}_{digest}"


def _render_term(term: dict[str, Any], variables: dict[str, str],
                 symbol_fields: dict[str, str], instance: str | None) -> str:
    if "variable" in term:
        return variables[term["variable"]]
    if "constant" in term:
        field = symbol_fields[term["constant"]]
        return f"{instance}.{field}" if instance else field
    application = term["apply"]
    field = symbol_fields[application["symbol"]]
    function = f"{instance}.{field}" if instance else field
    arguments = [
        f"({_render_term(argument, variables, symbol_fields, instance)})"
        for argument in application["arguments"]
    ]
    return function if not arguments else f"{function} " + " ".join(arguments)


def _render_formula(formula: dict[str, Any], variables: dict[str, str],
                    symbol_fields: dict[str, str], instance: str | None) -> str:
    if "equals" in formula:
        left, right = formula["equals"]
        lhs = _render_term(left, variables, symbol_fields, instance)
        rhs = _render_term(right, variables, symbol_fields, instance)
        return f"({lhs} = {rhs})"
    if "not" in formula:
        nested = _render_formula(formula["not"], variables, symbol_fields, instance)
        return f"(¬{nested})"
    if "and" in formula:
        return "(" + " ∧ ".join(
            _render_formula(item, variables, symbol_fields, instance)
            for item in formula["and"]
        ) + ")"
    if "or" in formula:
        return "(" + " ∨ ".join(
            _render_formula(item, variables, symbol_fields, instance)
            for item in formula["or"]
        ) + ")"
    if "implies" in formula:
        antecedent = _render_formula(
            formula["implies"]["if"], variables, symbol_fields, instance
        )
        consequent = _render_formula(
            formula["implies"]["then"], variables, symbol_fields, instance
        )
        return f"({antecedent} → {consequent})"
    for quantifier in ("forall", "exists"):
        if quantifier in formula:
            declaration = formula[quantifier]
            nested = dict(variables)
            binders: list[str] = []
            for name in declaration["variables"]:
                lean_var = _safe_name(name, "v_")
                nested[name] = lean_var
                binders.append(f"({lean_var} : α)")
            body = _render_formula(
                declaration["body"], nested, symbol_fields, instance
            )
            symbol = "∀" if quantifier == "forall" else "∃"
            return f"({symbol} " + " ".join(binders) + f", {body})"
    raise LeanImportError("unsupported formula constructor reached importer")


def _candidate_namespace(candidate: dict[str, Any]) -> str:
    return _safe_name(candidate["candidate_id"], "Candidate_")


def _render_candidate(candidate: dict[str, Any]) -> list[str]:
    validate_candidate_document(candidate)
    definition = candidate["definition"]
    if definition["extends"]:
        raise LeanImportError(
            f"{candidate['candidate_id']}: non-empty definition.extends is not supported by importer v1"
        )
    for field in ("maps", "equivalences", "derived_constructions"):
        if candidate[field]:
            raise LeanImportError(
                f"{candidate['candidate_id']}: non-empty {field} is metadata-only in schema v1 and is not imported"
            )

    namespace = _candidate_namespace(candidate)
    symbol_fields = {
        symbol["id"]: _safe_name(symbol["id"], "sym_")
        for symbol in candidate["signature"]["symbols"]
    }
    axiom_fields = {
        axiom["id"]: _safe_name(axiom["id"], "law_")
        for axiom in candidate["axioms"]
    }

    lines = [
        f"namespace {namespace}",
        "",
        f"/-- Formal model of candidate {candidate['candidate_id']}: its signature and explicit axiom fields. -/",
        "structure CandidateStructure (α : Type u) where",
        "  /-- Witness that the candidate carrier is non-empty. -/",
        "  carrier_nonempty : Nonempty α",
    ]
    for symbol in candidate["signature"]["symbols"]:
        field = symbol_fields[symbol["id"]]
        if symbol["kind"] == "constant":
            lean_type = "α"
        else:
            arity = len(symbol["input_sorts"])
            lean_type = " → ".join(["α"] * (arity + 1))
        lines.append(f"  /-- Interpretation of signature symbol {symbol['id']}. -/")
        lines.append(f"  {field} : {lean_type}")

    for axiom in candidate["axioms"]:
        field = axiom_fields[axiom["id"]]
        formula = _render_formula(
            axiom["formula"], {}, symbol_fields, instance=None
        )
        lines.append(f"  /-- Explicit candidate assumption {axiom['id']}; it is not a derived theorem. -/")
        lines.append(f"  {field} : {formula}")

    lines.extend(["", "variable {α : Type u}", ""])
    for consequence in candidate["predicted_consequences"]:
        proposition_name = _safe_name(consequence["id"], "predicted_")
        formula = _render_formula(
            consequence["statement"], {}, symbol_fields, instance="candidate"
        )
        status = consequence["status"]
        declared_axioms = ", ".join(
            axiom_fields[axiom_id] for axiom_id in consequence["uses_axioms"]
        )
        if status == "proved_theorem":
            annotation = (
                "Source metadata says proved_theorem; this importer has not "
                "checked or imported its external proof artifact. "
                f"Declared axiom fields (metadata only): {declared_axioms}."
            )
        else:
            annotation = (
                "Source metadata says conjecture; this declaration is a "
                "proposition only and carries no proof. "
                f"Declared axiom fields (metadata only): {declared_axioms}."
            )
        lines.extend([
            f"/-- {annotation} -/",
            f"def {proposition_name}",
            f"    (candidate : CandidateStructure α) : Prop :=",
            f"  {formula}",
            "",
        ])
    lines.extend([f"end {namespace}", ""])
    return lines


def render_lean_module(candidates: list[dict[str, Any]], source_sha256: str) -> str:
    """Render a deterministic Lean module from validated candidate documents."""
    if not candidates:
        raise LeanImportError("candidate corpus must not be empty")
    if not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        raise LeanImportError("source_sha256 must be a lowercase SHA-256 digest")
    lines = [
        "import Mathlib",
        "",
        "/-",
        "Generated by src/umsd/lean_import.py.",
        f"Source candidate corpus SHA-256: {source_sha256}",
        "Axiom packages are represented as structure fields.",
        "Predicted consequences are propositions, never generated proof declarations.",
        "This module does not establish consistency, satisfiability, or novelty.",
        "-/",
        "",
        "universe u",
        "",
        "namespace UMSDGen",
        "",
    ]
    namespaces: set[str] = set()
    for candidate in candidates:
        validate_candidate_document(candidate)
        namespace = _candidate_namespace(candidate)
        if namespace in namespaces:
            raise LeanImportError("candidate IDs collide after Lean-name encoding")
        namespaces.add(namespace)
        lines.extend(_render_candidate(candidate))
    lines.extend(["end UMSDGen", ""])
    return "\n".join(lines)


def definition_names(candidate: dict[str, Any], definition_id: str) -> tuple[str, str]:
    """Lean names of an admitted definition and of its defining equation (namespace-qualified)."""
    base = _safe_name(definition_id, "def_")
    prefix = f"UMSDGen.{_candidate_namespace(candidate)}."
    return prefix + base, prefix + base + "_eq"


def render_definitions_module(candidate: dict[str, Any], definitions: list[dict[str, Any]],
                              candidate_module: str, definitions_module: str,
                              source_sha256: str) -> tuple[str, str]:
    """Render admitted definitions (docs/umsd_definition_discovery_v0.1.md, section 7) and their audit file.

    Each definition {"id", "parameters", "body"} (body: a schema v1.1 term over the candidate's symbols whose
    variables are the parameters) becomes a Lean ``def`` over the candidate's structure, followed by its defining
    equation proved by ``rfl``. Nothing is declared as an axiom. The second string is the audit module: one
    ``#print axioms`` line per emitted declaration, read by formal/umsd-lean/scripts/check_definition_axioms.py.
    """
    validate_candidate_document(candidate)
    if not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        raise LeanImportError("source_sha256 must be a lowercase SHA-256 digest")
    for module in (candidate_module, definitions_module):
        if not re.fullmatch(r"[A-Z][A-Za-z0-9_]*(\.[A-Z][A-Za-z0-9_]*)*", module):
            raise LeanImportError(f"{module!r} is not a Lean module path")
    namespace = _candidate_namespace(candidate)
    symbol_fields = {symbol["id"]: _safe_name(symbol["id"], "sym_") for symbol in candidate["signature"]["symbols"]}
    lines = [
        f"import {candidate_module}",
        "",
        "/-",
        "Generated by src/umsd/lean_import.py (definition path).",
        f"Source SHA-256: {source_sha256}",
        "Admitted definitions are Lean defs with their defining equations proved by rfl; no axiom is declared.",
        "-/",
        "",
        "universe u",
        "",
        "namespace UMSDGen",
        f"namespace {namespace}",
        "",
        "variable {α : Type u}",
        "",
    ]
    audit = []
    seen: set[str] = set()
    for definition in definitions:
        params = list(definition["parameters"])
        if not 1 <= len(params) <= 3 or len(set(params)) != len(params):
            raise LeanImportError(f"definition {definition['id']}: one to three distinct parameters")
        name, eq_name = definition_names(candidate, definition["id"])
        short = name.rsplit(".", 1)[1]
        if short in seen:
            raise LeanImportError("definition IDs collide after Lean-name encoding")
        seen.add(short)
        variables = {p: _safe_name(p, "v_") for p in params}
        body = _render_term(definition["body"], variables, symbol_fields, instance="candidate")
        binders = " ".join(f"({variables[p]} : α)" for p in params)
        args = " ".join(variables[p] for p in params)
        lines.extend([
            f"/-- Admitted definition {definition['id']} (definition discovery by compression). -/",
            f"def {short} (candidate : CandidateStructure α) {binders} : α :=",
            f"  {body}",
            "",
            f"/-- Defining equation of {definition['id']}. -/",
            f"theorem {short}_eq (candidate : CandidateStructure α) {binders} :",
            f"    {short} candidate {args} = {body} :=",
            "  rfl",
            "",
        ])
        audit.extend([f"#print axioms {name}", f"#print axioms {eq_name}"])
    lines.extend([f"end {namespace}", "end UMSDGen", ""])
    return "\n".join(lines), "\n".join(["import " + definitions_module, ""] + audit + [""])


def generate_lean_module(input_path: str | Path, output_path: str | Path) -> list[dict[str, Any]]:
    """Validate a source corpus, emit Lean, and return candidate summaries."""
    input_file = Path(input_path)
    output_file = Path(output_path)
    try:
        source_bytes = input_file.read_bytes()
        source_sha256 = hashlib.sha256(source_bytes).hexdigest()
        candidates = load_candidate_documents(input_file)
        rendered = render_lean_module(candidates, source_sha256)
    except CandidateValidationError:
        raise
    except OSError as exc:
        raise LeanImportError(f"unable to read or write importer files: {exc}") from exc
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(rendered, encoding="utf-8")
    return [validate_candidate_document(candidate) for candidate in candidates]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path, help="path to a UMSD-GEN candidate JSON corpus")
    parser.add_argument("--output", type=Path, required=True, help="destination Lean module path")
    args = parser.parse_args(argv)
    summaries = generate_lean_module(args.corpus, args.output)
    for summary in summaries:
        print(
            f"IMPORTED {summary['candidate_id']}: {summary['definition_name']} "
            f"({summary['axiom_count']} axiom fields, "
            f"{summary['predicted_consequence_count']} proposition definitions)"
        )
    print(
        f"Generated {args.output}; no axiom assumptions were asserted globally "
        "and no predicted consequence was proved."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
