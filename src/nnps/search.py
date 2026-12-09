"""Search contracts of the nnps package, and the first engine behind them.

Phase 1 of docs/implementation_and_validation_spec.md. Until now the package searched through functions with
their own arguments and return values (deepcoder.search, nnps.domains.search_lines), and the state-aware search of
studies 20 to 22 (distsearch.py, genrel.py) could only be run from the study scripts. This module gives the
package one interface for a search:

  SearchBudget     what a search may spend: candidates, work units, CPU and wall time, memory
  SearchResult     what it found, what it spent and why it stopped
  StateGuide       a model that scores the state a partial program has reached, next to the target
  SearchEngine     anything with search(problem, guide, budget) -> SearchResult

and the first engine:

  LineSearchEngine     best-first search over straight-line programs of the DeepCoder-style language
  RelationStateGuide   the state model of study 20 (hand-written relations) or 21-22 (generated ones)
  ConstantGuide        the same score for every state; the search order is then the baseline's

What the counters mean (a result names every budget it used, so that two runs are compared on the same one):

  evaluations        candidate lines executed. A candidate is one function with its arguments, run on every example.
  interpreter_work   applications of a function of the language to one example, made by the engine.
  guide_work         one unit per example for every state the guide scored (it reads the new value on each
                     example), plus every application of a function of the language that the guide made itself.
  work               interpreter_work + guide_work; SearchBudget.max_ast_work limits it.
  cpu_seconds        CPU time of the whole search, the guide included.
  elapsed_seconds    wall-clock time of the whole search, the guide included.

A work unit is a count, not a time: scoring a state costs more time than one unit suggests when the relations are
computed in Python and less when they are compiled. The count is there for deterministic comparisons and tests;
time is the cost that matters, and a comparison "at equal cost" has to say which of the two it means.

Limits are exact. A candidate is started only if it fits: evaluations stay at or below max_evaluations and work at
or below max_ast_work, whatever the candidate turns out to do. Time and memory are read before every candidate, so
a search overruns them by at most one candidate.

A score is a ranking hint, not a certificate. The engine is complete for its grammar in this sense only: when the
queue runs empty before any limit is reached, every candidate line it would generate within the line limit has
been executed, and the result says EXHAUSTED. When a limit stops it, the result says UNRESOLVED_BUDGET and names
the limit.
"""
from __future__ import annotations

import gc
import hashlib
import heapq
import itertools
import json
import math
import os
import time
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping, Protocol, runtime_checkable

import numpy as np

FOUND = "FOUND"
EXHAUSTED = "EXHAUSTED"
UNRESOLVED_BUDGET = "UNRESOLVED_BUDGET"
STATUSES = (FOUND, EXHAUSTED, UNRESOLVED_BUDGET)


class SearchContractError(ValueError):
    """A budget, problem or guide that the search contract does not allow."""


def _whole(value: Any, name: str, least: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < least:
        raise SearchContractError(f"{name} must be a whole number of at least {least}")
    return value


def _seconds(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise SearchContractError(f"{name} must be a positive number of seconds")
    return float(value)


@dataclass(frozen=True)
class SearchBudget:
    """What one search may spend. A limit left at None is not applied; max_evaluations always is."""

    max_evaluations: int
    max_ast_work: int | None = None
    max_wall_seconds: float | None = None
    max_memory_bytes: int | None = None
    max_cpu_seconds: float | None = None

    def __post_init__(self) -> None:
        _whole(self.max_evaluations, "max_evaluations", 0)
        if self.max_ast_work is not None:
            _whole(self.max_ast_work, "max_ast_work", 0)
        if self.max_memory_bytes is not None:
            _whole(self.max_memory_bytes, "max_memory_bytes", 1)
        if self.max_wall_seconds is not None:
            object.__setattr__(self, "max_wall_seconds", _seconds(self.max_wall_seconds, "max_wall_seconds"))
        if self.max_cpu_seconds is not None:
            object.__setattr__(self, "max_cpu_seconds", _seconds(self.max_cpu_seconds, "max_cpu_seconds"))


@dataclass(frozen=True)
class SearchResult:
    """The outcome of one search. `candidates` holds the programs found (none or one for LineSearchEngine)."""

    status: str
    candidates: tuple
    unique_states: int
    evaluations: int
    interpreter_work: int
    guide_work: int
    elapsed_seconds: float
    stop_reason: str
    cpu_seconds: float = 0.0
    peak_memory_bytes: int | None = None
    record: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise SearchContractError(f"unknown search status {self.status!r}")
        if (self.status == FOUND) != bool(self.candidates):
            raise SearchContractError("a result is FOUND exactly when it holds a candidate")
        object.__setattr__(self, "record", MappingProxyType(dict(self.record)))

    @property
    def work(self) -> int:
        return self.interpreter_work + self.guide_work


@dataclass
class SearchState:
    """What a state guide is shown: the newest variable of a partial program on every example.

    At the start state `values`, `value_type` and `signature` are None. `parent` is whatever the guide stored
    in `summary` when it scored the state this one was made from; the engine never reads either field.
    """

    values: list | None
    value_type: str | None
    signature: str | None
    depth: int
    parent: Any = None
    summary: Any = None


@runtime_checkable
class StateGuide(Protocol):
    def score(self, state: SearchState, target: Any, depth: int, context: Any) -> float:
        """Lower estimated remaining cost is preferred. Must return a finite number."""


@runtime_checkable
class SearchEngine(Protocol):
    def search(self, problem: Any, guide: StateGuide | None, budget: SearchBudget) -> SearchResult: ...


# The three optional methods of a guide. A guide that leaves one out gets the default beside it.
#   begin(problem) -> context                  called once per search, before the start state is scored (None)
#   hidden_work(context) -> int                applications of the language's functions to one example that the
#                                              guide has made so far in this search (0)
#   max_hidden_work_per_state(n_examples)      a bound on those per scored state, or None if there is none (0)
def _guide_method(guide: Any, name: str, default: Any) -> Any:
    method = getattr(guide, name, None)
    return method if callable(method) else default


class ConstantGuide:
    """The same score for every state. The engine's candidates are then those of the search with no guide."""

    guide_id = "nnps.constant-guide"

    def __init__(self, value: float = 0.0) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise SearchContractError("a constant guide needs a finite number")
        self.value = float(value)

    def score(self, state: SearchState, target: Any, depth: int, context: Any) -> float:
        return self.value


class RelationStateGuide:
    """The state model of studies 20 to 22 behind the StateGuide interface.

    `model` is a distsearch.StateModel: boosted trees on the relations between a state and the target, with the
    cost it adds to the state's children. Its relation set is the hand-written one of study 20
    (distsearch.Target) or a generated one (genrel). The start state is on every path, so its score is 0, as in
    the studies; every other state costs model.cost(tree score).
    """

    guide_id = "nnps.relation-state-guide"

    def __init__(self, model: Any) -> None:
        for name in ("cost", "rel", "args"):
            if not hasattr(model, name):
                raise SearchContractError("RelationStateGuide needs a distsearch.StateModel")
        self.model = model

    def begin(self, problem: "LineProblem") -> Any:
        task = problem.task
        return _RelationContext(self.model.rel(task["outs"], task["out_type"]), len(task["ins"]))

    def score(self, state: SearchState, target: Any, depth: int, context: Any) -> float:
        relations = context.relations
        if state.values is None:
            state.summary = relations.root(target["ins"], target["sig"])
            return 0.0
        best, _, z = relations.child(state.parent, state.values, state.value_type, state.signature, self.model)
        state.summary = best
        return self.model.cost(z)

    def hidden_work(self, context: Any) -> int:
        # Relations.executions counts functions of the language run on a variable; each runs on every example.
        return int(context.relations.executions) * context.n_examples

    def max_hidden_work_per_state(self, n_examples: int) -> int | None:
        relations = self.model.rel
        if isinstance(relations, type):                        # distsearch.Target: nothing is run on a variable
            return 0
        per_value = getattr(relations, "n_x", None)            # genrel.GenRel: functions run per new value
        if per_value is None:                                  # the compiled target-only sets run none
            return 0 if type(relations).__name__ in _TARGET_ONLY_RELATIONS else None
        return int(per_value) * n_examples


_TARGET_ONLY_RELATIONS = frozenset({"FastGradedRel", "FastTypedRel"})


@dataclass
class _RelationContext:
    relations: Any
    n_examples: int


@dataclass(frozen=True)
class LineProblem:
    """A task of the DeepCoder-style language with the prior that orders its candidate lines.

    task: {"ins", "outs", "sig", "out_type"} as deepcoder.make_task returns them; nothing else is read, so a
    reference program stored with a task cannot reach the search or a guide.
    line_probabilities: probability per function, either one row per line of the program (study 16) or one row
    for every line (studies 11 to 15).
    """

    task: Mapping[str, Any]
    line_probabilities: Any
    eps: float = 0.02

    def __post_init__(self) -> None:
        missing = [key for key in ("ins", "outs", "sig", "out_type") if key not in self.task]
        if missing:
            raise SearchContractError(f"the task lacks {missing}")
        visible = {key: self.task[key] for key in ("ins", "outs", "sig", "out_type")}
        object.__setattr__(self, "task", MappingProxyType(visible))
        probabilities = np.asarray(self.line_probabilities, dtype=np.float64)
        if probabilities.ndim == 1:
            probabilities = probabilities[None, :]
        if probabilities.ndim != 2 or not np.all(np.isfinite(probabilities)) or np.any(probabilities < 0):
            raise SearchContractError("line_probabilities must be finite and not negative, one row per line or one row")
        probabilities.setflags(write=False)
        object.__setattr__(self, "line_probabilities", probabilities)
        if not 0.0 < self.eps < 1.0:
            raise SearchContractError("eps must lie strictly between 0 and 1")

    def digest(self) -> str:
        body = json.dumps(
            {key: self.task[key] for key in ("ins", "outs", "sig", "out_type")}, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        h = hashlib.sha256(body)
        h.update(np.ascontiguousarray(self.line_probabilities).tobytes())
        h.update(repr((self.line_probabilities.shape, self.eps)).encode("utf-8"))
        return h.hexdigest()


_GRAMMAR_DIGEST: str | None = None


def grammar_digest() -> str:
    """Fingerprint of the DeepCoder-style language: its functions' names and types, the line limit and its source."""
    global _GRAMMAR_DIGEST
    if _GRAMMAR_DIGEST is not None:
        return _GRAMMAR_DIGEST
    import deepcoder as DC

    h = hashlib.sha256(json.dumps(
        [[name, list(arguments), result] for name, arguments, result, _ in DC.FUNCS] + [DC.MAXT],
        separators=(",", ":"),
    ).encode("utf-8"))
    with open(DC.__file__, "rb") as source:
        h.update(source.read())
    _GRAMMAR_DIGEST = h.hexdigest()
    return _GRAMMAR_DIGEST


def _memory_reader():
    """A function returning this process's resident memory in bytes, or None where it cannot be read."""
    try:
        page = os.sysconf("SC_PAGE_SIZE")
        with open("/proc/self/statm") as f:
            int(f.read().split()[1])
    except (OSError, ValueError, AttributeError, IndexError):
        return None

    def read() -> int:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * page

    return read


class LineSearchEngine:
    """Best-first search over straight-line programs of the DeepCoder-style language.

    The search of studies 11 and 16 with the engine choices of study 20, behind SearchEngine. Candidate lines
    are ordered by the cost of the lines so far, the cost of the new line under the problem's prior and, with a
    guide, the guide's score of the state the line would extend, taken relative to its score of the start state.
    A constant guide therefore leaves the baseline order unchanged, to the last candidate.

      dedup="pair"         a state is (variables before, new variable), which tells orders apart (studies 11-16)
      dedup="set"          a state is the set of its variables (study 20)
      last_type=True       on the last line only functions that return the output's type are tried (study 20)
      accumulate=True      a state's score is added to everything below it, not to its own children only
      record_provenance    keep, for every state, each program that reached it; duplicates are still expanded once
      max_lines            the longest program tried (default and most: the language's limit, deepcoder.MAXT)

    With no guide and the defaults the candidates are those of nnps.domains.search_lines exactly; with a
    RelationStateGuide they are those of distsearch.search with that model (src/test_nnps_search.py).
    """

    engine_id = "nnps.line-search"
    version = 1

    def __init__(self, *, dedup: str = "pair", last_type: bool = False, accumulate: bool = False,
                 record_provenance: bool = False, max_lines: int | None = None) -> None:
        import deepcoder as DC

        if dedup not in ("pair", "set"):
            raise SearchContractError("dedup must be 'pair' or 'set'")
        if max_lines is None:
            max_lines = DC.MAXT
        if isinstance(max_lines, bool) or not isinstance(max_lines, int) or not 1 <= max_lines <= DC.MAXT:
            raise SearchContractError(f"max_lines must be a whole number from 1 to {DC.MAXT}")
        self.dedup, self.last_type = dedup, bool(last_type)
        self.accumulate, self.record_provenance = bool(accumulate), bool(record_provenance)
        self.max_lines = max_lines

    def configuration(self) -> dict:
        return {"dedup": self.dedup, "last_type": self.last_type, "accumulate": self.accumulate,
                "record_provenance": self.record_provenance, "max_lines": self.max_lines}

    def search(self, problem: LineProblem, guide: StateGuide | None, budget: SearchBudget) -> SearchResult:
        if not isinstance(problem, LineProblem):
            raise SearchContractError("LineSearchEngine searches a LineProblem")
        if not isinstance(budget, SearchBudget):
            raise SearchContractError("the budget must be a SearchBudget")
        if guide is not None and not isinstance(guide, StateGuide):
            raise SearchContractError("the guide must have score(state, target, depth, context)")
        was_enabled = gc.isenabled()
        gc.disable()                                           # the search creates no reference cycles
        try:
            return self._search(problem, guide, budget)
        finally:
            if was_enabled:
                gc.enable()

    def _search(self, problem: LineProblem, guide: StateGuide | None, budget: SearchBudget) -> SearchResult:
        import deepcoder as DC

        NF, MAXT, FUNCS, apply = DC.NF, self.max_lines, DC.FUNCS, DC.apply
        wall0, cpu0 = time.perf_counter(), time.process_time()
        task = problem.task
        ins, outs, out_type = task["ins"], task["outs"], task["out_type"]
        n_ex = len(ins)
        PL, eps = problem.line_probabilities, problem.eps
        if PL.shape[1] != NF:
            raise SearchContractError(f"line_probabilities needs {NF} columns, one per function")
        P = (1 - eps) * PL / np.maximum(np.sum(PL, 1, keepdims=True), 1e-12) + eps / NF
        LP = -np.log(P)
        by_set, last_type, accumulate = self.dedup == "set", self.last_type, self.accumulate
        paths: dict | None = {} if self.record_provenance else None

        max_evaluations, max_work = budget.max_evaluations, budget.max_ast_work
        max_wall, max_cpu, max_memory = budget.max_wall_seconds, budget.max_cpu_seconds, budget.max_memory_bytes
        read_memory, memory0, peak = None, 0, None
        if max_memory is not None:
            read_memory = _memory_reader()
            if read_memory is None:
                raise SearchContractError("max_memory_bytes was given, but this platform does not report memory use")
            memory0 = read_memory()
            peak = 0

        context, hidden_work, state_bound = None, None, 0
        if guide is not None:
            context = _guide_method(guide, "begin", lambda problem: None)(problem)
            hidden_work = _guide_method(guide, "hidden_work", None)
            bound = _guide_method(guide, "max_hidden_work_per_state", lambda n: 0)(n_ex)
            if bound is None and max_work is not None:
                raise SearchContractError(
                    "max_ast_work cannot be kept exactly: the guide runs functions of the language and gives no "
                    "bound on how many per state"
                )
            state_bound = n_ex + (bound or 0)
        candidate_bound = n_ex + state_bound                   # the most work one candidate can cost

        tick = itertools.count()
        heap: list = []
        seen: set = set()
        memo: dict = {}

        def children(types, line):
            key = (tuple(types), min(line, len(LP) - 1))
            ch = memo.get(key)
            if ch is None:
                lp, ch = LP[key[1]], []
                only = out_type if (last_type and line == MAXT - 1) else None
                for f in range(NF):
                    if only is not None and FUNCS[f][2] != only:
                        continue
                    a = DC.arg_choices(types, f)
                    if a:
                        c = lp[f] + np.log(len(a))
                        ch += [(c, f, args) for args in a]
                ch.sort(key=lambda x: x[0])
                memo[key] = ch
            return ch

        def push_first(cost, envs, types, prog, pen, extra):
            ch = children(types, len(prog))
            if ch:
                heapq.heappush(heap, (cost + ch[0][0] + pen, next(tick), cost, envs, types, prog, ch, 0, pen, extra))

        evaluations = interpreter_work = scored = 0
        guide_calls_work = 0

        def guide_work() -> int:
            return scored * n_ex + (hidden_work(context) if hidden_work is not None else 0)

        def finish(status, stop_reason, found=()):
            return SearchResult(
                status=status,
                candidates=tuple(found),
                unique_states=len(seen),
                evaluations=evaluations,
                interpreter_work=interpreter_work,
                guide_work=guide_work(),
                elapsed_seconds=time.perf_counter() - wall0,
                stop_reason=stop_reason,
                cpu_seconds=time.process_time() - cpu0,
                peak_memory_bytes=peak,
                record={
                    "engine": self.engine_id,
                    "engine_version": self.version,
                    "configuration": self.configuration(),
                    "guide": None if guide is None else getattr(guide, "guide_id", type(guide).__name__),
                    "problem_digest": problem.digest(),
                    "grammar_digest": grammar_digest(),
                    "rng": None,                               # the search draws no random numbers
                    "budget": {
                        "max_evaluations": max_evaluations, "max_ast_work": max_work,
                        "max_wall_seconds": max_wall, "max_cpu_seconds": max_cpu, "max_memory_bytes": max_memory,
                    },
                    "states_scored": scored,
                    "provenance": None if paths is None else {key: tuple(value) for key, value in paths.items()},
                },
            )

        root_score = 0.0
        root = SearchState(None, None, None, 0)
        if guide is not None:
            if max_work is not None and state_bound > max_work:
                return finish(UNRESOLVED_BUDGET, "max_ast_work")
            root_score = self._checked(guide.score(root, task, 0, context))
            scored += 1
        vset0 = frozenset(repr([x[j] for x in ins]) for j in range(len(task["sig"])))
        push_first(0.0, [list(x) for x in ins], list(task["sig"]), (), 0.0, (vset0, root.summary))
        target = [repr(o) for o in outs]

        while heap:
            if evaluations >= max_evaluations:
                return finish(UNRESOLVED_BUDGET, "max_evaluations")
            if max_work is not None and interpreter_work + guide_work() + candidate_bound > max_work:
                return finish(UNRESOLVED_BUDGET, "max_ast_work")
            if max_cpu is not None and time.process_time() - cpu0 >= max_cpu:
                return finish(UNRESOLVED_BUDGET, "max_cpu_seconds")
            if max_wall is not None and time.perf_counter() - wall0 >= max_wall:
                return finish(UNRESOLVED_BUDGET, "max_wall_seconds")
            if read_memory is not None:
                peak = max(peak, read_memory() - memory0)
                if peak >= max_memory:
                    return finish(UNRESOLVED_BUDGET, "max_memory_bytes")
            _, _, pcost, envs, types, prog, ch, k, pen, extra = heapq.heappop(heap)
            if k + 1 < len(ch):
                heapq.heappush(heap, (pcost + ch[k + 1][0] + pen, next(tick), pcost, envs, types, prog, ch, k + 1, pen, extra))
            c, f, args = ch[k]
            evaluations += 1
            vals = []
            for e in range(n_ex):
                interpreter_work += 1
                v = apply(f, [envs[e][a] for a in args])
                if v is None:
                    break
                vals.append(v)
            if len(vals) < n_ex:
                continue
            nprog = prog + ((f, args),)
            if [repr(v) for v in vals] == target:
                return finish(FOUND, "found", (nprog,))
            if len(nprog) >= MAXT:
                continue
            sig = repr(vals)
            vset = extra[0]
            if sig in vset:
                continue                                       # the new variable repeats an existing one
            nvset = vset | {sig}
            key = nvset if by_set else (vset, sig)
            if key in seen:
                if paths is not None:
                    paths[key].append(nprog)
                continue
            seen.add(key)
            if paths is not None:
                paths[key] = [nprog]
            vtype = FUNCS[f][2]
            npen, summary = 0.0, None
            if guide is not None:
                state = SearchState(vals, vtype, sig, len(nprog), extra[1])
                npen = self._checked(guide.score(state, task, len(nprog), context)) - root_score
                summary = state.summary
                scored += 1
            nenvs = [envs[e] + [vals[e]] for e in range(n_ex)]
            push_first(pcost + c + (pen if accumulate else 0.0), nenvs, types + [vtype], nprog, npen, (nvset, summary))
        return finish(EXHAUSTED, "queue_empty")

    @staticmethod
    def _checked(score: Any) -> float:
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
            raise SearchContractError("a state guide returned a score that is not a finite number")
        return float(score)
