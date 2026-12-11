"""Bounded finite-model and consequence-countermodel search for UMSD-GEN schema v1.1.

The search is exhaustive only over the declared carrier-size interval and
within explicit interpretation/evaluation/table budgets. It does not prove
consistency, theoremhood, or absence of infinite models.
"""
from __future__ import annotations

import argparse
import itertools
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

if __package__:
    from .generative_schema import CandidateValidationError, validate_candidate_document
else:
    from generative_schema import CandidateValidationError, validate_candidate_document


FINITE_MODEL_FOUND = "FINITE_MODEL_FOUND"
NO_MODEL_FOUND_WITHIN_BOUND = "NO_MODEL_FOUND_WITHIN_BOUND"
UNRESOLVED_BUDGET = "UNRESOLVED_BUDGET"

COUNTERMODEL_FOUND = "COUNTERMODEL_FOUND"
NO_COUNTERMODEL_FOUND_WITHIN_BOUND = "NO_COUNTERMODEL_FOUND_WITHIN_BOUND"
NO_AXIOM_MODEL_FOUND_WITHIN_BOUND = "NO_AXIOM_MODEL_FOUND_WITHIN_BOUND"

NO_PROOF_CLAIM = "NO_PROOF_CLAIM"
UNVERIFIED_PROOF_METADATA = "UNVERIFIED_PROOF_METADATA"
PROVED_THEOREM_CONFLICT = "PROVED_THEOREM_CONFLICT"


class FiniteModelSearchError(ValueError):
    """Raised for invalid search budgets or unsupported candidate input."""


class _BudgetExhausted(Exception):
    pass


@dataclass(frozen=True)
class SymbolInterpretation:
    symbol_id: str
    kind: str
    arity: int
    values: tuple[int, ...]

    def as_dict(self, carrier_size: int) -> dict[str, Any]:
        if self.kind == "constant":
            return {
                "symbol_id": self.symbol_id,
                "kind": self.kind,
                "value": self.values[0],
            }
        arguments = itertools.product(range(carrier_size), repeat=self.arity)
        return {
            "symbol_id": self.symbol_id,
            "kind": self.kind,
            "arity": self.arity,
            "table": [
                {"arguments": list(args), "value": value}
                for args, value in zip(arguments, self.values)
            ],
        }


@dataclass(frozen=True)
class FiniteModelWitness:
    carrier_size: int
    symbols: tuple[SymbolInterpretation, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "carrier": list(range(self.carrier_size)),
            "carrier_size": self.carrier_size,
            "nontrivial": self.carrier_size > 1,
            "symbols": [item.as_dict(self.carrier_size) for item in self.symbols],
        }


@dataclass(frozen=True)
class ConsequenceCountermodelResult:
    consequence_id: str
    status: str
    witness: FiniteModelWitness | None
    declared_consequence_status: str
    proof_metadata_assessment: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "consequence_id": self.consequence_id,
            "status": self.status,
            "countermodel": self.witness.as_dict() if self.witness else None,
            "declared_consequence_status": self.declared_consequence_status,
            "proof_metadata_assessment": self.proof_metadata_assessment,
        }


@dataclass(frozen=True)
class FiniteModelSearchResult:
    candidate_id: str
    status: str
    min_carrier_size: int
    max_carrier_size: int
    interpretations_examined: int
    models_found: int
    formula_evaluations: int
    search_complete: bool
    stop_reason: str
    model_witness: FiniteModelWitness | None
    consequences: tuple[ConsequenceCountermodelResult, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "status": self.status,
            "carrier_size_range": [self.min_carrier_size, self.max_carrier_size],
            "interpretations_examined": self.interpretations_examined,
            "models_found": self.models_found,
            "formula_evaluations": self.formula_evaluations,
            "search_complete": self.search_complete,
            "stop_reason": self.stop_reason,
            "model_witness": self.model_witness.as_dict() if self.model_witness else None,
            "consequences": [item.as_dict() for item in self.consequences],
            "assurance_boundary": (
                "Results are exhaustive only for the searched finite carrier sizes and declared budgets. "
                "No finite countermodel found is not a proof of a consequence; no model in this size range "
                "is not a consistency or inconsistency theorem. A proved_theorem label is unverified metadata; "
                "a finite witness that falsifies it is reported as a proof-metadata conflict."
            ),
        }


class _EvaluationBudget:
    def __init__(self, maximum: int):
        self.maximum = maximum
        self.count = 0

    def tick(self) -> None:
        if self.count >= self.maximum:
            raise _BudgetExhausted("max_formula_evaluations exhausted")
        self.count += 1


def _positive_int(value: Any, name: str, *, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise FiniteModelSearchError(f"{name} must be an integer >= {minimum}")
    return value


def _table_entry_count(symbols: list[dict[str, Any]], carrier_size: int) -> int:
    total = 0
    for symbol in symbols:
        if symbol["kind"] == "constant":
            total += 1
        else:
            total += carrier_size ** len(symbol["input_sorts"])
    return total


def _iter_symbol_interpretations(
    symbols: list[dict[str, Any]], carrier_size: int
) -> Iterator[tuple[SymbolInterpretation, ...]]:
    """Yield every interpretation exactly once in deterministic product order."""
    selected: list[SymbolInterpretation] = []

    def visit(position: int) -> Iterator[tuple[SymbolInterpretation, ...]]:
        if position == len(symbols):
            yield tuple(selected)
            return
        spec = symbols[position]
        symbol_id = spec["id"]
        kind = spec["kind"]
        arity = 0 if kind == "constant" else len(spec["input_sorts"])
        entries = 1 if kind == "constant" else carrier_size ** arity
        for values in itertools.product(range(carrier_size), repeat=entries):
            selected.append(SymbolInterpretation(symbol_id, kind, arity, tuple(values)))
            yield from visit(position + 1)
            selected.pop()

    yield from visit(0)


def _term_value(
    term: dict[str, Any],
    environment: dict[str, int],
    interpretation: dict[str, SymbolInterpretation],
    carrier_size: int,
    budget: _EvaluationBudget,
) -> int:
    budget.tick()
    if "variable" in term:
        return environment[term["variable"]]
    if "constant" in term:
        return interpretation[term["constant"]].values[0]
    application = term["apply"]
    symbol = interpretation[application["symbol"]]
    arguments = tuple(
        _term_value(item, environment, interpretation, carrier_size, budget)
        for item in application["arguments"]
    )
    index = 0
    for value in arguments:
        index = index * carrier_size + value
    return symbol.values[index]


def _formula_value(
    formula: dict[str, Any],
    environment: dict[str, int],
    interpretation: dict[str, SymbolInterpretation],
    carrier_size: int,
    budget: _EvaluationBudget,
) -> bool:
    budget.tick()
    if "equals" in formula:
        left, right = formula["equals"]
        return (
            _term_value(left, environment, interpretation, carrier_size, budget)
            == _term_value(right, environment, interpretation, carrier_size, budget)
        )
    if "not" in formula:
        return not _formula_value(
            formula["not"], environment, interpretation, carrier_size, budget
        )
    if "and" in formula:
        return all(
            _formula_value(item, environment, interpretation, carrier_size, budget)
            for item in formula["and"]
        )
    if "or" in formula:
        return any(
            _formula_value(item, environment, interpretation, carrier_size, budget)
            for item in formula["or"]
        )
    if "implies" in formula:
        condition = _formula_value(
            formula["implies"]["if"], environment, interpretation, carrier_size, budget
        )
        return (not condition) or _formula_value(
            formula["implies"]["then"], environment, interpretation, carrier_size, budget
        )
    for quantifier in ("forall", "exists"):
        if quantifier in formula:
            declaration = formula[quantifier]
            names = declaration["variables"]
            if quantifier == "forall":
                for values in itertools.product(range(carrier_size), repeat=len(names)):
                    nested = dict(environment)
                    nested.update(zip(names, values))
                    if not _formula_value(
                        declaration["body"], nested, interpretation, carrier_size, budget
                    ):
                        return False
                return True
            for values in itertools.product(range(carrier_size), repeat=len(names)):
                nested = dict(environment)
                nested.update(zip(names, values))
                if _formula_value(
                    declaration["body"], nested, interpretation, carrier_size, budget
                ):
                    return True
            return False
    raise FiniteModelSearchError("unsupported formula constructor reached evaluator")


def search_finite_models(
    candidate: dict[str, Any],
    *,
    min_carrier_size: int = 2,
    max_carrier_size: int = 2,
    max_interpretations: int = 250_000,
    max_formula_evaluations: int = 20_000_000,
    max_table_entries_per_interpretation: int = 256,
) -> FiniteModelSearchResult:
    """Search all finite interpretations in a bounded one-sorted candidate fragment.

    The default starts at carrier size 2 to prioritize nontrivial finite models.
    Schema v1.1 supports negation, so candidate axioms can exclude singleton
    interpretations (for example, an existential disequality axiom). Set
    min_carrier_size=1 to test singleton models explicitly.
    """
    try:
        validate_candidate_document(candidate)
    except CandidateValidationError as exc:
        raise FiniteModelSearchError(f"candidate validation failed: {exc}") from exc

    minimum = _positive_int(min_carrier_size, "min_carrier_size")
    maximum = _positive_int(max_carrier_size, "max_carrier_size")
    interpretation_limit = _positive_int(max_interpretations, "max_interpretations")
    formula_limit = _positive_int(max_formula_evaluations, "max_formula_evaluations")
    table_limit = _positive_int(
        max_table_entries_per_interpretation, "max_table_entries_per_interpretation"
    )
    if maximum < minimum:
        raise FiniteModelSearchError("max_carrier_size must be >= min_carrier_size")

    symbols = candidate["signature"]["symbols"]
    axioms = candidate["axioms"]
    consequences = candidate["predicted_consequences"]
    budget = _EvaluationBudget(formula_limit)

    interpretations_examined = 0
    models_found = 0
    first_model: FiniteModelWitness | None = None
    countermodels: dict[str, FiniteModelWitness] = {}
    search_complete = True
    stop_reason = "all interpretations in the requested carrier-size range were exhausted"

    for carrier_size in range(minimum, maximum + 1):
        table_entries = _table_entry_count(symbols, carrier_size)
        if table_entries > table_limit:
            search_complete = False
            stop_reason = (
                f"carrier size {carrier_size} requires {table_entries} table entries "
                f"per interpretation; limit is {table_limit}"
            )
            break

        for selected in _iter_symbol_interpretations(symbols, carrier_size):
            if interpretations_examined >= interpretation_limit:
                search_complete = False
                stop_reason = "max_interpretations exhausted"
                break
            interpretations_examined += 1
            by_id = {item.symbol_id: item for item in selected}
            try:
                satisfies_axioms = True
                for axiom in axioms:
                    if not _formula_value(
                        axiom["formula"], {}, by_id, carrier_size, budget
                    ):
                        satisfies_axioms = False
                        break
                if not satisfies_axioms:
                    continue

                models_found += 1
                witness = FiniteModelWitness(carrier_size, selected)
                if first_model is None:
                    first_model = witness

                for consequence in consequences:
                    consequence_id = consequence["id"]
                    if consequence_id in countermodels:
                        continue
                    holds = _formula_value(
                        consequence["statement"], {}, by_id, carrier_size, budget
                    )
                    if not holds:
                        countermodels[consequence_id] = witness

            except _BudgetExhausted as exc:
                search_complete = False
                stop_reason = str(exc)
                break

        if not search_complete:
            break

    if first_model is not None:
        status = FINITE_MODEL_FOUND
    elif search_complete:
        status = NO_MODEL_FOUND_WITHIN_BOUND
    else:
        status = UNRESOLVED_BUDGET

    consequence_results = []
    for consequence in consequences:
        consequence_id = consequence["id"]
        witness = countermodels.get(consequence_id)
        if witness is not None:
            consequence_status = COUNTERMODEL_FOUND
        elif not search_complete:
            consequence_status = UNRESOLVED_BUDGET
        elif models_found == 0:
            consequence_status = NO_AXIOM_MODEL_FOUND_WITHIN_BOUND
        else:
            consequence_status = NO_COUNTERMODEL_FOUND_WITHIN_BOUND
        declared_status = consequence["status"]
        if declared_status == "proved_theorem":
            proof_metadata_assessment = (
                PROVED_THEOREM_CONFLICT if witness is not None
                else UNVERIFIED_PROOF_METADATA
            )
        else:
            proof_metadata_assessment = NO_PROOF_CLAIM
        consequence_results.append(
            ConsequenceCountermodelResult(
                consequence_id,
                consequence_status,
                witness,
                declared_status,
                proof_metadata_assessment,
            )
        )

    return FiniteModelSearchResult(
        candidate_id=candidate["candidate_id"],
        status=status,
        min_carrier_size=minimum,
        max_carrier_size=maximum,
        interpretations_examined=interpretations_examined,
        models_found=models_found,
        formula_evaluations=budget.count,
        search_complete=search_complete,
        stop_reason=stop_reason,
        model_witness=first_model,
        consequences=tuple(consequence_results),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path, help="validated UMSD-GEN candidate corpus")
    parser.add_argument("--candidate-id", required=True, help="candidate package to search")
    parser.add_argument("--min-carrier-size", type=int, default=2)
    parser.add_argument("--max-carrier-size", type=int, default=2)
    parser.add_argument("--max-interpretations", type=int, default=250_000)
    parser.add_argument("--max-formula-evaluations", type=int, default=20_000_000)
    parser.add_argument("--max-table-entries", type=int, default=256)
    parser.add_argument("--output", type=Path, help="optional JSON result path")
    args = parser.parse_args(argv)

    try:
        from .generative_schema import load_candidate_documents
    except ImportError:
        from generative_schema import load_candidate_documents
    candidates = load_candidate_documents(args.corpus)
    matches = [item for item in candidates if item["candidate_id"] == args.candidate_id]
    if len(matches) != 1:
        raise SystemExit(f"candidate ID {args.candidate_id!r} was not found exactly once")

    result = search_finite_models(
        matches[0],
        min_carrier_size=args.min_carrier_size,
        max_carrier_size=args.max_carrier_size,
        max_interpretations=args.max_interpretations,
        max_formula_evaluations=args.max_formula_evaluations,
        max_table_entries_per_interpretation=args.max_table_entries,
    ).as_dict()
    rendered = json.dumps(result, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
