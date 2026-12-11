"""Strict finite-algebra observation artifacts for UMSD-GEN-HIDDEN-001.

Training and evaluation examples live in separate artifacts. The training
loader refuses evaluation artifacts and returns only training data; it does
not open, merge, or expose a held-out file. This is data-boundary plumbing,
not a definition proposer, theorem prover, or blind-evaluation guarantee.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

SCHEMA_ID = "UMSD-GEN-MULTISYMBOL-OBSERVATIONS"
SCHEMA_VERSION = "0.1.0"
MAX_CARRIER_SIZE = 12
MAX_SYMBOLS = 8
MAX_FUNCTION_ARITY = 3
MAX_EXAMPLES = 64
MAX_TOTAL_TABLE_VALUES = 1_000_000
_IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,127}")


class MultiSymbolObservationError(ValueError):
    """Raised when a finite-algebra observation artifact is malformed."""


def _fail(path: str, message: str) -> None:
    raise MultiSymbolObservationError(f"{path}: {message}")


def _require_int(value: Any, path: str, minimum: int, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(path, "must be an integer (booleans are not accepted as integers)")
    if value < minimum or (maximum is not None and value > maximum):
        upper = f" and <= {maximum}" if maximum is not None else ""
        _fail(path, f"must be >= {minimum}{upper}")
    return value


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise MultiSymbolObservationError(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def _reject_float(value: str) -> None:
    raise MultiSymbolObservationError(
        f"floating-point JSON number {value!r} is not permitted in finite operation tables"
    )


def _reject_constant(value: str) -> None:
    raise MultiSymbolObservationError(
        f"non-standard JSON constant {value!r} is not permitted"
    )


def _require_identifier(value: Any, path: str) -> str:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        _fail(path, "must be a non-empty ASCII identifier")
    return value


def validate_observation_artifact(
    document: Any,
    *,
    expected_partition: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize one training-only or evaluation-only artifact.

    The artifact has one carrier sort, one or more total function symbols, and
    one or more constants. Function tables are flattened in lexicographic
    argument-tuple order (row-major: the final argument varies fastest).
    """
    required = {
        "schema_id", "schema_version", "corpus_id", "artifact_id",
        "partition", "signature", "examples",
    }
    if not isinstance(document, dict):
        _fail("artifact", "must be a JSON object")
    if set(document) != required:
        _fail("artifact", f"fields must be exactly {sorted(required)}")
    if document["schema_id"] != SCHEMA_ID:
        _fail("artifact.schema_id", "unsupported multi-symbol observation schema")
    if document["schema_version"] != SCHEMA_VERSION:
        _fail("artifact.schema_version", "unsupported multi-symbol observation version")

    corpus_id = _require_identifier(document["corpus_id"], "artifact.corpus_id")
    artifact_id = _require_identifier(document["artifact_id"], "artifact.artifact_id")
    partition = document["partition"]
    if not isinstance(partition, str) or partition not in {"training", "evaluation"}:
        _fail("artifact.partition", "must be exactly 'training' or 'evaluation'")
    if expected_partition is not None and partition != expected_partition:
        _fail(
            "artifact.partition",
            f"expected {expected_partition!r}; refusing to load {partition!r} data here",
        )

    signature = document["signature"]
    if not isinstance(signature, dict) or set(signature) != {"carrier_sort", "symbols"}:
        _fail("artifact.signature", "must contain exactly carrier_sort and symbols")
    carrier_sort = _require_identifier(signature["carrier_sort"], "artifact.signature.carrier_sort")
    raw_symbols = signature["symbols"]
    if not isinstance(raw_symbols, list) or not 2 <= len(raw_symbols) <= MAX_SYMBOLS:
        _fail("artifact.signature.symbols", f"must contain between 2 and {MAX_SYMBOLS} symbols")

    symbols: list[dict[str, Any]] = []
    symbol_ids: set[str] = set()
    function_count = constant_count = 0
    for index, raw_symbol in enumerate(raw_symbols):
        path = f"artifact.signature.symbols[{index}]"
        if not isinstance(raw_symbol, dict) or set(raw_symbol) != {"id", "kind", "arity"}:
            _fail(path, "must contain exactly id, kind and arity")
        symbol_id = _require_identifier(raw_symbol["id"], f"{path}.id")
        if symbol_id in symbol_ids:
            _fail(f"{path}.id", f"duplicate symbol identifier {symbol_id!r}")
        symbol_ids.add(symbol_id)
        kind = raw_symbol["kind"]
        arity = raw_symbol["arity"]
        if kind == "constant":
            _require_int(arity, f"{path}.arity", 0, 0)
            constant_count += 1
        elif kind == "function":
            _require_int(arity, f"{path}.arity", 1, MAX_FUNCTION_ARITY)
            function_count += 1
        else:
            _fail(f"{path}.kind", "must be 'function' or 'constant'")
        symbols.append({"id": symbol_id, "kind": kind, "arity": arity})

    if function_count == 0:
        _fail("artifact.signature.symbols", "at least one function symbol is required")
    if constant_count == 0:
        _fail("artifact.signature.symbols", "at least one constant symbol is required")

    raw_examples = document["examples"]
    if not isinstance(raw_examples, list) or not 1 <= len(raw_examples) <= MAX_EXAMPLES:
        _fail("artifact.examples", f"must contain between 1 and {MAX_EXAMPLES} examples")

    example_ids: set[str] = set()
    examples: list[dict[str, Any]] = []
    total_table_values = 0
    for example_index, raw_example in enumerate(raw_examples):
        path = f"artifact.examples[{example_index}]"
        if not isinstance(raw_example, dict) or set(raw_example) != {
            "id", "carrier_size", "interpretations"
        }:
            _fail(path, "must contain exactly id, carrier_size and interpretations")
        example_id = _require_identifier(raw_example["id"], f"{path}.id")
        if example_id in example_ids:
            _fail(f"{path}.id", f"duplicate example identifier {example_id!r}")
        example_ids.add(example_id)

        size = _require_int(
            raw_example["carrier_size"], f"{path}.carrier_size", 1, MAX_CARRIER_SIZE
        )
        raw_interpretations = raw_example["interpretations"]
        if not isinstance(raw_interpretations, list) or len(raw_interpretations) != len(symbols):
            _fail(
                f"{path}.interpretations",
                "must contain exactly one interpretation per declared symbol, in signature order",
            )

        interpretations: list[dict[str, Any]] = []
        for symbol_index, (symbol, raw_interpretation) in enumerate(
            zip(symbols, raw_interpretations)
        ):
            ipath = f"{path}.interpretations[{symbol_index}]"
            if not isinstance(raw_interpretation, dict):
                _fail(ipath, "must be an object")
            if raw_interpretation.get("symbol_id") != symbol["id"]:
                _fail(
                    f"{ipath}.symbol_id",
                    f"expected declared symbol {symbol['id']!r} in signature order",
                )

            if symbol["kind"] == "constant":
                if set(raw_interpretation) != {"symbol_id", "value"}:
                    _fail(ipath, "constant interpretation must contain exactly symbol_id and value")
                value = _require_int(
                    raw_interpretation["value"], f"{ipath}.value", 0, size - 1
                )
                interpretations.append({"symbol_id": symbol["id"], "value": value})
                continue

            if set(raw_interpretation) != {"symbol_id", "values"}:
                _fail(ipath, "function interpretation must contain exactly symbol_id and values")
            values = raw_interpretation["values"]
            expected_count = size ** symbol["arity"]
            if not isinstance(values, list) or len(values) != expected_count:
                _fail(
                    f"{ipath}.values",
                    f"must contain exactly carrier_size^arity = {expected_count} table entries",
                )
            checked_values = [
                _require_int(value, f"{ipath}.values[{value_index}]", 0, size - 1)
                for value_index, value in enumerate(values)
            ]
            total_table_values += len(checked_values)
            if total_table_values > MAX_TOTAL_TABLE_VALUES:
                _fail(
                    "artifact.examples",
                    f"combined function tables exceed {MAX_TOTAL_TABLE_VALUES} entries",
                )
            interpretations.append({"symbol_id": symbol["id"], "values": checked_values})

        examples.append({
            "id": example_id,
            "carrier_size": size,
            "interpretations": interpretations,
        })

    return {
        "schema_id": SCHEMA_ID,
        "schema_version": SCHEMA_VERSION,
        "corpus_id": corpus_id,
        "artifact_id": artifact_id,
        "partition": partition,
        "signature": {"carrier_sort": carrier_sort, "symbols": symbols},
        "examples": examples,
    }


def load_observation_artifact(
    path: str | Path,
    *,
    expected_partition: str | None = None,
) -> tuple[dict[str, Any], str]:
    """Load a strict artifact and return its normalized form and raw-byte digest."""
    source_path = Path(path)
    try:
        raw = source_path.read_bytes()
        document = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
        )
    except MultiSymbolObservationError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise MultiSymbolObservationError(f"cannot load observation artifact {source_path}: {exc}") from exc

    artifact = validate_observation_artifact(
        document, expected_partition=expected_partition
    )
    return artifact, hashlib.sha256(raw).hexdigest()


def load_training_input(path: str | Path) -> tuple[dict[str, Any], str]:
    """Load only a training artifact; evaluation artifacts are rejected."""
    return load_observation_artifact(path, expected_partition="training")


def load_evaluation_input(path: str | Path) -> tuple[dict[str, Any], str]:
    """Load only an evaluation artifact for a separate evaluator process."""
    return load_observation_artifact(path, expected_partition="evaluation")


def assert_compatible_signatures(
    training_artifact: dict[str, Any],
    evaluation_artifact: dict[str, Any],
) -> None:
    """Check that separately loaded artifacts belong to the same corpus/signature."""
    if training_artifact.get("partition") != "training":
        _fail("training_artifact.partition", "must be 'training'")
    if evaluation_artifact.get("partition") != "evaluation":
        _fail("evaluation_artifact.partition", "must be 'evaluation'")
    if training_artifact.get("corpus_id") != evaluation_artifact.get("corpus_id"):
        _fail("artifact.corpus_id", "training and evaluation artifacts do not belong to the same corpus")
    if training_artifact.get("artifact_id") == evaluation_artifact.get("artifact_id"):
        _fail("artifact.artifact_id", "training and evaluation artifacts must have distinct identifiers")
    training_ids = {
        item.get("id") for item in training_artifact.get("examples", [])
        if isinstance(item, dict)
    }
    evaluation_ids = {
        item.get("id") for item in evaluation_artifact.get("examples", [])
        if isinstance(item, dict)
    }
    if training_ids & evaluation_ids:
        _fail("artifact.examples", "training and evaluation example identifiers must be disjoint")
    if training_artifact.get("signature") != evaluation_artifact.get("signature"):
        _fail("artifact.signature", "training and evaluation signatures do not match")


def apply_symbol(
    artifact: dict[str, Any],
    example: dict[str, Any],
    symbol_id: str,
    arguments: tuple[int, ...] | list[int] = (),
) -> int:
    """Evaluate one declared symbol using its canonical flattened table.

    The first argument is the major index and the final argument varies fastest.
    Constants take no arguments; functions require exactly their declared arity.
    """
    if not isinstance(arguments, (tuple, list)):
        _fail("arguments", "must be a tuple or list of carrier elements")
    if not isinstance(example, dict):
        _fail("example", "must be an example object from the supplied artifact")
    examples = artifact.get("examples")
    example_id = example.get("id")
    if not isinstance(examples, list):
        _fail("artifact.examples", "is not a validated example list")
    owned_examples = [
        item for item in examples if isinstance(item, dict) and item.get("id") == example_id
    ]
    if len(owned_examples) != 1 or owned_examples[0] != example:
        _fail("example", "is not an exact member of the supplied partition artifact")
    signature = artifact.get("signature")
    if not isinstance(signature, dict) or not isinstance(signature.get("symbols"), list):
        _fail("artifact.signature", "is not a validated signature")
    symbols = [item for item in signature["symbols"] if item.get("id") == symbol_id]
    if len(symbols) != 1:
        _fail("symbol_id", f"{symbol_id!r} is not a unique declared symbol")
    symbol = symbols[0]
    size = _require_int(example.get("carrier_size"), "example.carrier_size", 1, MAX_CARRIER_SIZE)

    interpretations = example.get("interpretations")
    if not isinstance(interpretations, list):
        _fail("example.interpretations", "must be a validated interpretation list")
    matches = [
        item for item in interpretations if isinstance(item, dict) and item.get("symbol_id") == symbol_id
    ]
    if len(matches) != 1:
        _fail("example.interpretations", f"must contain exactly one interpretation for {symbol_id!r}")
    interpretation = matches[0]

    if symbol["kind"] == "constant":
        if len(arguments) != 0:
            _fail("arguments", f"constant {symbol_id!r} takes no arguments")
        return _require_int(interpretation.get("value"), "interpretation.value", 0, size - 1)

    if len(arguments) != symbol["arity"]:
        _fail("arguments", f"symbol {symbol_id!r} expects {symbol['arity']} arguments")
    index = 0
    for argument_index, argument in enumerate(arguments):
        value = _require_int(argument, f"arguments[{argument_index}]", 0, size - 1)
        index = index * size + value
    values = interpretation.get("values")
    if not isinstance(values, list) or len(values) != size ** symbol["arity"]:
        _fail("interpretation.values", "does not match the declared total function table")
    return _require_int(values[index], f"interpretation.values[{index}]", 0, size - 1)
