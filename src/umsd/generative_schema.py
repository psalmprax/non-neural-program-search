"""Strict schema and well-formedness checks for UMSD-GEN candidate packages.

This module validates a deliberately bounded, one-sorted first-order algebra
fragment. It does not discover structures, prove consequences, or establish
consistency or novelty.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

SCHEMA_ID = "UMSD-GEN-CANDIDATE"
SCHEMA_VERSION = "1.1.0"
_IDENTIFIER = re.compile(r"^[A-Za-z][A-Za-z0-9_.:-]*$")


class CandidateValidationError(ValueError):
    """Raised when a candidate package is malformed or out of scope."""


def _fail(path: str, message: str) -> None:
    raise CandidateValidationError(f"{path}: {message}")


def _keys(value: Any, required: set[str], path: str, optional: set[str] | None = None) -> None:
    if not isinstance(value, dict):
        _fail(path, "must be an object")
    optional = optional or set()
    missing = required - set(value)
    extra = set(value) - required - optional
    if missing:
        _fail(path, f"missing required fields: {sorted(missing)}")
    if extra:
        _fail(path, f"unsupported fields: {sorted(extra)}")


def _identifier(value: Any, path: str) -> str:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        _fail(path, "must be a non-empty identifier using letters, digits, '.', '_', ':' or '-'")
    return value


def _text(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        _fail(path, "must be a non-empty string")
    return value


def _choice(value: Any, choices: set[str], path: str) -> str:
    if not isinstance(value, str) or value not in choices:
        _fail(path, f"must be one of {sorted(choices)}")
    return value


def _string_list(value: Any, path: str, *, allow_empty: bool = True) -> list[str]:
    if not isinstance(value, list) or (not allow_empty and not value):
        _fail(path, "must be a list" + (" with at least one item" if not allow_empty else ""))
    result = [_identifier(item, f"{path}[{i}]") for i, item in enumerate(value)]
    if len(result) != len(set(result)):
        _fail(path, "items must be unique")
    return result


def _check_term(term: Any, variables: set[str], symbols: dict[str, dict[str, Any]], path: str) -> None:
    if not isinstance(term, dict) or len(term) != 1:
        _fail(path, "term must contain exactly one of variable, constant, or apply")
    key, value = next(iter(term.items()))
    if key == "variable":
        name = _identifier(value, f"{path}.variable")
        if name not in variables:
            _fail(path, f"unbound variable {name!r}")
        return
    if key == "constant":
        name = _identifier(value, f"{path}.constant")
        symbol = symbols.get(name)
        if symbol is None or symbol["kind"] != "constant":
            _fail(path, f"{name!r} is not a declared constant")
        return
    if key == "apply":
        _keys(value, {"symbol", "arguments"}, f"{path}.apply")
        name = _identifier(value["symbol"], f"{path}.apply.symbol")
        symbol = symbols.get(name)
        if symbol is None or symbol["kind"] != "function":
            _fail(path, f"{name!r} is not a declared function symbol")
        args = value["arguments"]
        if not isinstance(args, list):
            _fail(f"{path}.apply.arguments", "must be a list")
        if len(args) != len(symbol["input_sorts"]):
            _fail(f"{path}.apply.arguments", f"expected {len(symbol['input_sorts'])} arguments, got {len(args)}")
        for i, arg in enumerate(args):
            _check_term(arg, variables, symbols, f"{path}.apply.arguments[{i}]")
        return
    _fail(path, f"unsupported term constructor {key!r}")


def _check_formula(formula: Any, variables: set[str], symbols: dict[str, dict[str, Any]], path: str) -> None:
    if not isinstance(formula, dict) or len(formula) != 1:
        _fail(path, "formula must contain exactly one supported logical constructor")
    key, value = next(iter(formula.items()))
    if key == "equals":
        if not isinstance(value, list) or len(value) != 2:
            _fail(f"{path}.equals", "must be a two-element list of terms")
        _check_term(value[0], variables, symbols, f"{path}.equals[0]")
        _check_term(value[1], variables, symbols, f"{path}.equals[1]")
        return
    if key == "not":
        _check_formula(value, variables, symbols, f"{path}.not")
        return
    if key in {"and", "or"}:
        if not isinstance(value, list) or len(value) < 2:
            _fail(f"{path}.{key}", "must contain at least two formulas")
        for i, item in enumerate(value):
            _check_formula(item, variables, symbols, f"{path}.{key}[{i}]")
        return
    if key == "implies":
        _keys(value, {"if", "then"}, f"{path}.implies")
        _check_formula(value["if"], variables, symbols, f"{path}.implies.if")
        _check_formula(value["then"], variables, symbols, f"{path}.implies.then")
        return
    if key in {"forall", "exists"}:
        _keys(value, {"variables", "body"}, f"{path}.{key}")
        names = _string_list(value["variables"], f"{path}.{key}.variables", allow_empty=False)
        if set(names) & variables:
            _fail(f"{path}.{key}.variables", "shadowing an in-scope variable is not allowed")
        _check_formula(value["body"], variables | set(names), symbols, f"{path}.{key}.body")
        return
    _fail(path, f"unsupported formula constructor {key!r}")


def validate_candidate_document(document: Any) -> dict[str, Any]:
    """Validate one candidate and return a small, deterministic summary."""
    _keys(document, {
        "schema_id", "schema_version", "candidate_id", "candidate_status",
        "ambient", "signature", "definition", "axioms", "maps",
        "equivalences", "derived_constructions", "predicted_consequences",
        "provenance",
    }, "candidate")
    if document["schema_id"] != SCHEMA_ID:
        _fail("candidate.schema_id", f"must equal {SCHEMA_ID!r}")
    if document["schema_version"] != SCHEMA_VERSION:
        _fail("candidate.schema_version", f"unsupported version {document['schema_version']!r}")
    candidate_id = _identifier(document["candidate_id"], "candidate.candidate_id")
    _choice(document["candidate_status"], {"KNOWN_REFERENCE_CONTROL", "PROPOSED_CANDIDATE"}, "candidate.candidate_status")

    ambient = document["ambient"]
    _keys(ambient, {"logic", "carrier_sort", "nonempty_carrier"}, "candidate.ambient")
    if ambient["logic"] != "first_order_equality":
        _fail("candidate.ambient.logic", "only first_order_equality is supported in v1")
    carrier = _identifier(ambient["carrier_sort"], "candidate.ambient.carrier_sort")
    if ambient["nonempty_carrier"] is not True:
        _fail("candidate.ambient.nonempty_carrier", "must be explicitly true in the v1 algebra fragment")

    signature = document["signature"]
    _keys(signature, {"sorts", "symbols"}, "candidate.signature")
    if not isinstance(signature["sorts"], list) or len(signature["sorts"]) != 1:
        _fail("candidate.signature.sorts", "v1 supports exactly one carrier sort")
    sort = signature["sorts"][0]
    _keys(sort, {"id", "kind"}, "candidate.signature.sorts[0]")
    if sort["id"] != carrier or sort["kind"] != "uninterpreted":
        _fail("candidate.signature.sorts[0]", "must declare the ambient carrier as an uninterpreted sort")
    if not isinstance(signature["symbols"], list) or not signature["symbols"]:
        _fail("candidate.signature.symbols", "must be a non-empty list")
    symbols: dict[str, dict[str, Any]] = {}
    for i, raw in enumerate(signature["symbols"]):
        path = f"candidate.signature.symbols[{i}]"
        _keys(raw, {"id", "kind", "input_sorts", "output_sort"}, path)
        name = _identifier(raw["id"], f"{path}.id")
        if name in symbols:
            _fail(f"{path}.id", f"duplicate symbol {name!r}")
        _choice(raw["kind"], {"constant", "function"}, f"{path}.kind")
        inputs = raw["input_sorts"]
        if not isinstance(inputs, list) or any(item != carrier for item in inputs):
            _fail(f"{path}.input_sorts", f"all input sorts must be {carrier!r}")
        if raw["kind"] == "constant" and inputs:
            _fail(f"{path}.input_sorts", "constant symbols must have no input sorts")
        if raw["kind"] == "function" and not inputs:
            _fail(f"{path}.input_sorts", "function symbols must have at least one input sort")
        if raw["output_sort"] != carrier:
            _fail(f"{path}.output_sort", f"must equal the carrier sort {carrier!r}")
        symbols[name] = raw

    definition = document["definition"]
    _keys(definition, {"name", "kind", "primitive_symbols", "extends"}, "candidate.definition")
    _text(definition["name"], "candidate.definition.name")
    if definition["kind"] != "axiom_characterized_structure":
        _fail("candidate.definition.kind", "v1 supports axiom_characterized_structure")
    primitive_symbols = _string_list(definition["primitive_symbols"], "candidate.definition.primitive_symbols", allow_empty=False)
    if not set(primitive_symbols) <= set(symbols):
        _fail("candidate.definition.primitive_symbols", "must reference declared symbols")
    _string_list(definition["extends"], "candidate.definition.extends")

    axioms = document["axioms"]
    if not isinstance(axioms, list) or not axioms:
        _fail("candidate.axioms", "must contain at least one axiom")
    axiom_ids: set[str] = set()
    for i, axiom in enumerate(axioms):
        path = f"candidate.axioms[{i}]"
        _keys(axiom, {"id", "kind", "label", "formula"}, path)
        axiom_id = _identifier(axiom["id"], f"{path}.id")
        if axiom_id in axiom_ids:
            _fail(f"{path}.id", f"duplicate axiom id {axiom_id!r}")
        axiom_ids.add(axiom_id)
        if axiom["kind"] != "axiom":
            _fail(f"{path}.kind", "must be axiom; consequences belong in predicted_consequences")
        _text(axiom["label"], f"{path}.label")
        _check_formula(axiom["formula"], set(), symbols, f"{path}.formula")

    maps = document["maps"]
    if not isinstance(maps, list):
        _fail("candidate.maps", "must be a list")
    map_ids: set[str] = set()
    for i, mapping in enumerate(maps):
        path = f"candidate.maps[{i}]"
        _keys(mapping, {"id", "kind", "source_candidate_id", "target_candidate_id", "carrier_map_symbol", "preserves_operations"}, path)
        map_id = _identifier(mapping["id"], f"{path}.id")
        if map_id in map_ids:
            _fail(f"{path}.id", f"duplicate map id {map_id!r}")
        map_ids.add(map_id)
        if mapping["kind"] != "homomorphism":
            _fail(f"{path}.kind", "v1 supports homomorphism declarations")
        for field in ("source_candidate_id", "target_candidate_id", "carrier_map_symbol"):
            _identifier(mapping[field], f"{path}.{field}")
        preserved = mapping["preserves_operations"]
        if not isinstance(preserved, list):
            _fail(f"{path}.preserves_operations", "must be a list")
        for j, pair in enumerate(preserved):
            pair_path = f"{path}.preserves_operations[{j}]"
            _keys(pair, {"source_symbol_id", "target_symbol_id"}, pair_path)
            _identifier(pair["source_symbol_id"], f"{pair_path}.source_symbol_id")
            _identifier(pair["target_symbol_id"], f"{pair_path}.target_symbol_id")

    equivalences = document["equivalences"]
    if not isinstance(equivalences, list):
        _fail("candidate.equivalences", "must be a list")
    equivalence_ids: set[str] = set()
    for i, equivalence in enumerate(equivalences):
        path = f"candidate.equivalences[{i}]"
        _keys(equivalence, {"id", "kind", "forward_map_id", "inverse_map_id"}, path)
        equivalence_id = _identifier(equivalence["id"], f"{path}.id")
        if equivalence_id in equivalence_ids:
            _fail(f"{path}.id", f"duplicate equivalence id {equivalence_id!r}")
        equivalence_ids.add(equivalence_id)
        _choice(equivalence["kind"], {"isomorphism", "definitional_equivalence"}, f"{path}.kind")
        for field in ("forward_map_id", "inverse_map_id"):
            map_ref = _identifier(equivalence[field], f"{path}.{field}")
            if map_ref not in map_ids:
                _fail(f"{path}.{field}", "must reference a declared map")

    constructions = document["derived_constructions"]
    if not isinstance(constructions, list):
        _fail("candidate.derived_constructions", "must be a list")
    construction_ids: set[str] = set()
    for i, construction in enumerate(constructions):
        path = f"candidate.derived_constructions[{i}]"
        _keys(construction, {"id", "kind", "name", "description", "depends_on_axioms"}, path)
        construction_id = _identifier(construction["id"], f"{path}.id")
        if construction_id in construction_ids:
            _fail(f"{path}.id", f"duplicate construction id {construction_id!r}")
        construction_ids.add(construction_id)
        _choice(construction["kind"], {"substructure", "quotient", "product", "generated_substructure", "other"}, f"{path}.kind")
        _text(construction["name"], f"{path}.name")
        _text(construction["description"], f"{path}.description")
        dependencies = _string_list(construction["depends_on_axioms"], f"{path}.depends_on_axioms", allow_empty=False)
        if not set(dependencies) <= axiom_ids:
            _fail(f"{path}.depends_on_axioms", "must reference declared axiom IDs only")

    consequences = document["predicted_consequences"]
    if not isinstance(consequences, list):
        _fail("candidate.predicted_consequences", "must be a list")
    consequence_ids: set[str] = set()
    for i, consequence in enumerate(consequences):
        path = f"candidate.predicted_consequences[{i}]"
        _keys(consequence, {"id", "label", "statement", "status", "uses_axioms"}, path, {"proof"})
        consequence_id = _identifier(consequence["id"], f"{path}.id")
        if consequence_id in consequence_ids or consequence_id in axiom_ids:
            _fail(f"{path}.id", f"duplicate or axiom-colliding id {consequence_id!r}")
        consequence_ids.add(consequence_id)
        _text(consequence["label"], f"{path}.label")
        _choice(consequence["status"], {"conjecture", "proved_theorem"}, f"{path}.status")
        used = _string_list(consequence["uses_axioms"], f"{path}.uses_axioms", allow_empty=False)
        if not set(used) <= axiom_ids:
            _fail(f"{path}.uses_axioms", "must reference declared axiom IDs only")
        _check_formula(consequence["statement"], set(), symbols, f"{path}.statement")
        if consequence["status"] == "proved_theorem":
            if "proof" not in consequence:
                _fail(f"{path}.proof", "proved_theorem requires proof-system and artifact evidence")
            proof = consequence["proof"]
            _keys(proof, {"system", "artifact_ref", "axiom_dependencies"}, f"{path}.proof")
            _text(proof["system"], f"{path}.proof.system")
            _text(proof["artifact_ref"], f"{path}.proof.artifact_ref")
            deps = _string_list(proof["axiom_dependencies"], f"{path}.proof.axiom_dependencies", allow_empty=False)
            if not set(deps) <= set(used):
                _fail(f"{path}.proof.axiom_dependencies", "must be a subset of uses_axioms")
        elif "proof" in consequence:
            _fail(f"{path}.proof", "unproved conjectures must not carry a proof claim")

    provenance = document["provenance"]
    _keys(provenance, {
        "source_corpus", "source_references", "source_license_status", "extraction_method",
        "search_grammar", "proposer", "seed", "compute_budget", "stopping_reason",
    }, "candidate.provenance")
    for field in ("source_corpus", "source_references"):
        if not isinstance(provenance[field], list) or any(not isinstance(x, str) for x in provenance[field]):
            _fail(f"candidate.provenance.{field}", "must be a list of strings")
    for field in ("source_license_status", "extraction_method", "search_grammar", "stopping_reason"):
        _text(provenance[field], f"candidate.provenance.{field}")
    proposer = provenance["proposer"]
    _keys(proposer, {"name", "version"}, "candidate.provenance.proposer")
    _text(proposer["name"], "candidate.provenance.proposer.name")
    _text(proposer["version"], "candidate.provenance.proposer.version")
    if provenance["seed"] is not None and (isinstance(provenance["seed"], bool) or not isinstance(provenance["seed"], int)):
        _fail("candidate.provenance.seed", "must be an integer or null")
    budget = provenance["compute_budget"]
    _keys(budget, {"unit", "limit"}, "candidate.provenance.compute_budget")
    _text(budget["unit"], "candidate.provenance.compute_budget.unit")
    if (
        isinstance(budget["limit"], bool)
        or not isinstance(budget["limit"], (int, float))
        or not math.isfinite(budget["limit"])
        or budget["limit"] < 0
    ):
        _fail("candidate.provenance.compute_budget.limit", "must be a finite non-negative number")

    return {
        "candidate_id": candidate_id,
        "candidate_status": document["candidate_status"],
        "definition_name": definition["name"],
        "sort_count": len(signature["sorts"]),
        "symbol_count": len(symbols),
        "axiom_count": len(axioms),
        "predicted_consequence_count": len(consequences),
    }


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise CandidateValidationError(f"JSON contains duplicate object key {key!r}")
        result[key] = value
    return result


def _reject_float(value: str) -> None:
    raise CandidateValidationError(f"JSON floating-point number {value!r} is not permitted in schema v1")


def _reject_constant(value: str) -> None:
    raise CandidateValidationError(f"non-standard JSON constant {value!r} is not permitted")


def load_candidate_documents(path: str | Path) -> list[dict[str, Any]]:
    """Load a JSON corpus, rejecting duplicate keys, floats and duplicate candidate IDs."""
    try:
        raw = Path(path).read_text(encoding="utf-8")
        corpus = json.loads(
            raw,
            object_pairs_hook=_reject_duplicate_keys,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
        )
    except CandidateValidationError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CandidateValidationError(f"cannot load candidate corpus: {exc}") from exc
    if not isinstance(corpus, dict):
        _fail("corpus", "must be an object")
    _keys(corpus, {"corpus_id", "schema_id", "schema_version", "candidates"}, "corpus")
    _text(corpus["corpus_id"], "corpus.corpus_id")
    if corpus["schema_id"] != SCHEMA_ID or corpus["schema_version"] != SCHEMA_VERSION:
        _fail("corpus", "schema identifier or version is unsupported")
    candidates = corpus["candidates"]
    if not isinstance(candidates, list) or not candidates:
        _fail("corpus.candidates", "must be a non-empty list")
    summaries = [validate_candidate_document(candidate) for candidate in candidates]
    ids = [summary["candidate_id"] for summary in summaries]
    if len(ids) != len(set(ids)):
        _fail("corpus.candidates", "candidate IDs must be unique within the corpus")

    by_id = {candidate["candidate_id"]: candidate for candidate in candidates}
    for candidate in candidates:
        candidate_id = candidate["candidate_id"]
        maps_by_id = {mapping["id"]: mapping for mapping in candidate["maps"]}
        for mapping in candidate["maps"]:
            path = f"corpus.candidate[{candidate_id}].map[{mapping['id']}]"
            source = by_id.get(mapping["source_candidate_id"])
            target = by_id.get(mapping["target_candidate_id"])
            if source is None or target is None:
                _fail(path, "source and target candidates must both exist in this corpus")
            source_symbols = {item["id"] for item in source["signature"]["symbols"]}
            target_symbols = {item["id"] for item in target["signature"]["symbols"]}
            seen_source: set[str] = set()
            seen_target: set[str] = set()
            for pair in mapping["preserves_operations"]:
                if pair["source_symbol_id"] not in source_symbols:
                    _fail(path, f"unknown source operation {pair['source_symbol_id']!r}")
                if pair["target_symbol_id"] not in target_symbols:
                    _fail(path, f"unknown target operation {pair['target_symbol_id']!r}")
                if pair["source_symbol_id"] in seen_source or pair["target_symbol_id"] in seen_target:
                    _fail(path, "operation-preservation pairs must be one-to-one")
                seen_source.add(pair["source_symbol_id"])
                seen_target.add(pair["target_symbol_id"])
        for equivalence in candidate["equivalences"]:
            path = f"corpus.candidate[{candidate_id}].equivalence[{equivalence['id']}]"
            forward = maps_by_id[equivalence["forward_map_id"]]
            inverse = maps_by_id[equivalence["inverse_map_id"]]
            if (
                forward["source_candidate_id"] != inverse["target_candidate_id"]
                or forward["target_candidate_id"] != inverse["source_candidate_id"]
            ):
                _fail(path, "forward and inverse maps must have opposite source/target candidates")
            forward_pairs = {
                (pair["source_symbol_id"], pair["target_symbol_id"])
                for pair in forward["preserves_operations"]
            }
            inverse_pairs = {
                (pair["target_symbol_id"], pair["source_symbol_id"])
                for pair in inverse["preserves_operations"]
            }
            if forward_pairs != inverse_pairs:
                _fail(path, "inverse map must declare the reverse operation correspondence")
    return candidates



def load_candidate_corpus(path: str | Path) -> list[dict[str, Any]]:
    """Load a candidate corpus and return validated deterministic summaries."""
    return [validate_candidate_document(document) for document in load_candidate_documents(path)]

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path, help="path to a UMSD-GEN candidate JSON corpus")
    args = parser.parse_args(argv)
    summaries = load_candidate_corpus(args.corpus)
    for summary in summaries:
        print(
            f"VALID {summary['candidate_id']}: {summary['definition_name']} "
            f"({summary['axiom_count']} axioms, {summary['predicted_consequence_count']} predicted consequences)"
        )
    print(f"Validated {len(summaries)} candidate packages; no proofs or discovery claims were evaluated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
