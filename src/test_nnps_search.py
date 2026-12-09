"""Tests of nnps.search, the package's search contract (Phase 1 of docs/implementation_and_validation_spec.md).

1. Budgets and results keep their contract: limits are validated, a result is FOUND exactly when it holds a program.
2. With no guide the engine executes the candidates of study 16's search (nnps.domains.search_lines), and with a
   single row of probabilities those of study 11's (deepcoder.search); a guide that gives every state the same
   score changes nothing.
3. With a state model it executes the candidates of study 20's search (distsearch.search), engine options included.
4. Results are deterministic, and neither the engine nor a guide can see a task's reference program.
5. Every program found re-executes on the task's examples, generated and adversarial ones alike.
6. Limits are exact: the search stops at max_evaluations, never spends more than max_ast_work, and stops at its
   CPU, wall-clock and memory limits; the guide's work is counted in the work.
7. EXHAUSTED is reported only when every candidate within the line limit has been executed.
8. With provenance on, every program that reaches a state is kept, while the state is still expanded once.
9. The package plans the state model only where it was built, and System runs it end to end.
"""
import math
import os
import random

import numpy as np
import pytest

os.environ.setdefault("TN_MAXLEN", "7")
import deepcoder as DC                                       # noqa: E402
import distsearch as DS                                      # noqa: E402
from nnps import Config, Situation, System, plan             # noqa: E402
from nnps.domains import search_lines                        # noqa: E402
from nnps.search import (                                    # noqa: E402
    EXHAUSTED, FOUND, UNRESOLVED_BUDGET, ConstantGuide, LineProblem, LineSearchEngine, RelationStateGuide,
    SearchBudget, SearchContractError, SearchResult, SearchState,
)


def _guides(tasks, rng, noise=0.3):
    """Per-line probabilities near the functions each program uses (as in test_distsearch.py)."""
    return [np.tile(DC.presence(t) + noise * rng.random(DC.NF), (DC.MAXT, 1)) + 0.05 * rng.random((DC.MAXT, DC.NF))
            for t in tasks]


def _found(result):
    return (result.evaluations, result.candidates[0]) if result.status == FOUND else (None, None)


_MODEL = None


def _state_model():
    """A small state model on hand-written relations, fitted once (as in test_distsearch.py)."""
    global _MODEL
    if _MODEL is None:
        rng = np.random.default_rng(1)
        tasks = DC.make_dataset(200, 778, (2, 3, 4))
        R = DS.collect(tasks, _guides(tasks, rng), 300, rng)
        flat, info, _ = DS.fit_state_model(R["X"].astype(np.float64), R["y"].astype(int), R["task"])
        assert info["trees"] > 0
        _MODEL = DS.StateModel(flat, w=4.0)
    return _MODEL


# ------------------------------------------------------------------------------------------------- 1. contracts
def test_budgets_and_results_keep_their_contract():
    for bad in (dict(max_evaluations=-1), dict(max_evaluations=True), dict(max_evaluations=1.5),
                dict(max_evaluations=10, max_ast_work=-1), dict(max_evaluations=10, max_cpu_seconds=0),
                dict(max_evaluations=10, max_wall_seconds=math.inf), dict(max_evaluations=10, max_memory_bytes=0)):
        with pytest.raises(SearchContractError):
            SearchBudget(**bad)
    assert SearchBudget(0).max_evaluations == 0
    common = dict(unique_states=0, evaluations=0, interpreter_work=3, guide_work=4, elapsed_seconds=0.0, stop_reason="x")
    with pytest.raises(SearchContractError):
        SearchResult(status="DONE", candidates=(), **common)
    with pytest.raises(SearchContractError):
        SearchResult(status=FOUND, candidates=(), **common)
    with pytest.raises(SearchContractError):
        SearchResult(status=EXHAUSTED, candidates=(((0, (0,)),),), **common)
    assert SearchResult(status=EXHAUSTED, candidates=(), **common).work == 7
    with pytest.raises(SearchContractError):
        LineProblem({"ins": [], "outs": [], "sig": []}, np.ones(DC.NF))
    task = DC.make_dataset(1, 790, (2,))[0]
    for bad in (np.full(DC.NF, np.nan), -np.ones(DC.NF), np.ones((2, 3, DC.NF))):
        with pytest.raises(SearchContractError):
            LineProblem(task, bad)
    with pytest.raises(SearchContractError):
        LineSearchEngine(max_lines=DC.MAXT + 1)
    with pytest.raises(SearchContractError):
        LineSearchEngine().search(LineProblem(task, np.ones(DC.NF - 1)), None, SearchBudget(10))
    with pytest.raises(SearchContractError):
        LineSearchEngine().search(LineProblem(task, np.ones(DC.NF)), None, 10)


# ------------------------------------------------------------------------------------- 2-3. earlier searches
def test_with_no_guide_the_candidates_are_those_of_studies_11_and_16():
    rng = np.random.default_rng(0)
    tasks = DC.make_dataset(30, 777, (3, 4))
    for t, pl in zip(tasks, _guides(tasks, rng, 0.1)):
        r = LineSearchEngine().search(LineProblem(t, pl), None, SearchBudget(2000))
        assert search_lines(t, pl, 2000) == _found(r)                          # study 16: a row per line
        r1 = LineSearchEngine().search(LineProblem(t, pl[0]), None, SearchBudget(2000))
        assert DC.search(t, pl[0], 2000) == _found(r1)                         # study 11: one row for every line


def test_a_guide_that_scores_every_state_alike_keeps_the_baseline_order():
    rng = np.random.default_rng(4)
    tasks = DC.make_dataset(20, 783, (3, 4, 5))
    for t, pl in zip(tasks, _guides(tasks, rng)):
        for engine in (LineSearchEngine(), LineSearchEngine(dedup="set", last_type=True)):
            base = engine.search(LineProblem(t, pl), None, SearchBudget(1500))
            for value in (0.0, -2.5, 7.0):
                same = engine.search(LineProblem(t, pl), ConstantGuide(value), SearchBudget(1500))
                assert (same.status, same.evaluations, same.candidates, same.unique_states) == \
                       (base.status, base.evaluations, base.candidates, base.unique_states)
    with pytest.raises(SearchContractError):
        ConstantGuide(math.nan)


def test_with_a_state_model_the_candidates_are_those_of_study_20():
    model, rng = _state_model(), np.random.default_rng(5)
    tasks = DC.make_dataset(20, 779, (4, 5))
    for t, pl in zip(tasks, _guides(tasks, rng)):
        for kw in (dict(), dict(dedup="set", last_type=True), dict(dedup="set", accumulate=True)):
            study = DS.search(t, pl, 3000, model=model, **kw)
            r = LineSearchEngine(**kw).search(LineProblem(t, pl), RelationStateGuide(model), SearchBudget(3000))
            assert (study["cands"], study["prog"]) == _found(r)
            assert study["n"] == r.evaluations
            assert r.guide_work == r.record["states_scored"] * len(t["ins"]) and r.record["states_scored"] > 0


# ---------------------------------------------------------------------------- 4. determinism, hidden program
def test_results_are_deterministic():
    model, rng = _state_model(), np.random.default_rng(6)
    tasks = DC.make_dataset(8, 784, (3, 4, 5))
    for t, pl in zip(tasks, _guides(tasks, rng)):
        for guide in (None, RelationStateGuide(model)):
            a, b = (LineSearchEngine(dedup="set").search(LineProblem(t, pl), guide, SearchBudget(2000)) for _ in range(2))
            keep = ("status", "candidates", "unique_states", "evaluations", "interpreter_work", "guide_work", "stop_reason")
            assert [getattr(a, k) for k in keep] == [getattr(b, k) for k in keep]
            assert {k: v for k, v in a.record.items()} == {k: v for k, v in b.record.items()}


class _Spy:
    """A guide that records what it is shown."""

    def __init__(self):
        self.keys, self.depths = set(), set()

    def score(self, state, target, depth, context):
        self.keys |= set(target)
        self.depths.add(depth)
        assert "prog" not in target
        return 0.0


def test_neither_the_search_nor_its_guide_sees_the_reference_program():
    task = DC.make_dataset(1, 785, (4,))[0]
    problem = LineProblem(task, np.ones(DC.NF))
    assert "prog" in task and "prog" not in problem.task
    with pytest.raises(TypeError):
        problem.task["prog"] = task["prog"]                    # the problem's task cannot be changed
    spy = _Spy()
    LineSearchEngine().search(problem, spy, SearchBudget(500))
    assert spy.keys == {"ins", "outs", "sig", "out_type"} and 0 in spy.depths and max(spy.depths) >= 1
    # The same search with the program removed from the task gives the same result.
    blind = dict(task)
    del blind["prog"]
    a = LineSearchEngine().search(LineProblem(task, np.ones(DC.NF)), None, SearchBudget(500))
    b = LineSearchEngine().search(LineProblem(blind, np.ones(DC.NF)), None, SearchBudget(500))
    assert (a.status, a.evaluations, a.candidates) == (b.status, b.evaluations, b.candidates)


# -------------------------------------------------------------------------------------------- 5. re-execution
def _adversarial_tasks():
    """Tasks whose inputs sit at the edges of the value range or are empty, with outputs from random programs."""
    rng, tasks = random.Random(11), []
    edges = [[], [DC.CAP], [-DC.CAP], [0], [DC.CAP, -DC.CAP, 0, 1, -1], list(range(-5, 6))]
    while len(tasks) < 24:
        sig = rng.choice([(DC.L_,), (DC.L_, DC.I_), (DC.L_, DC.L_)])
        prog, types = [], list(sig)
        for _ in range(rng.choice((1, 2, 3))):
            f = rng.randrange(DC.NF)
            choices = DC.arg_choices(types, f)
            if not choices:
                break
            prog.append((f, rng.choice(choices)))
            types.append(DC.FUNCS[f][2])
        if not prog:
            continue
        ins = [[rng.choice(edges) if t == DC.L_ else rng.choice((0, 1, 8, -1)) for t in sig] for _ in range(5)]
        runs = [DC.run(prog, list(sig), x) for x in ins]
        if any(r is None for r in runs):
            continue
        tasks.append({"ins": ins, "outs": [r[-1] for r in runs], "sig": list(sig), "out_type": types[-1], "prog": prog})
    return tasks


def test_every_program_found_re_executes_on_generated_and_adversarial_examples():
    model, rng = _state_model(), np.random.default_rng(7)
    generated = DC.make_dataset(20, 786, (2, 3, 4, 5))
    found = 0
    for tasks, guides in ((generated, _guides(generated, rng)), (_adversarial_tasks(), None)):
        for i, t in enumerate(tasks):
            pl = guides[i] if guides is not None else np.ones(DC.NF)
            for guide in (None, RelationStateGuide(model)):
                r = LineSearchEngine(dedup="set", last_type=True).search(LineProblem(t, pl), guide, SearchBudget(3000))
                if r.status == FOUND:
                    prog = list(r.candidates[0])
                    assert DC.check(t, prog)
                    assert [DC.run(prog, t["sig"], x)[-1] for x in t["ins"]] == t["outs"]
                    found += 1
    assert found > 40


# --------------------------------------------------------------------------------------------------- 6. limits
def _hard():
    """Five-line tasks the blind search does not solve within a few thousand candidates."""
    return DC.make_dataset(6, 787, (5,))


def test_the_evaluation_limit_is_exact():
    stopped = 0
    for t in _hard():
        for limit in (0, 1, 37, 800):
            r = LineSearchEngine().search(LineProblem(t, np.ones(DC.NF)), None, SearchBudget(limit))
            assert r.evaluations <= limit
            if r.status == UNRESOLVED_BUDGET:
                assert r.evaluations == limit and r.stop_reason == "max_evaluations"
                stopped += 1
    assert stopped >= 4


class _Busy:
    """A guide that says it runs `per_state` functions of the language on each example of every state it scores."""

    def __init__(self, per_state):
        self.per_state, self.n = per_state, 0

    def begin(self, problem):
        self.n = len(problem.task["ins"])
        return {"made": 0}

    def score(self, state, target, depth, context):
        context["made"] += self.per_state * self.n
        return 0.0

    def hidden_work(self, context):
        return context["made"]

    def max_hidden_work_per_state(self, n_examples):
        return self.per_state * n_examples


def test_the_work_limit_is_never_exceeded_and_the_guide_is_charged():
    model = _state_model()
    for t in _hard():
        n_ex = len(t["ins"])
        for guide in (None, RelationStateGuide(model), _Busy(3)):
            for limit in (0, 7, 250, 5000):
                r = LineSearchEngine().search(LineProblem(t, np.ones(DC.NF)), guide, SearchBudget(10 ** 6, max_ast_work=limit))
                assert r.work <= limit
                if r.status == UNRESOLVED_BUDGET:
                    assert r.stop_reason == "max_ast_work"
                assert r.evaluations <= r.interpreter_work <= r.evaluations * n_ex
                if guide is None:
                    assert r.guide_work == 0
                else:
                    extra = 3 * n_ex if isinstance(guide, _Busy) else 0
                    assert r.guide_work == r.record["states_scored"] * (n_ex + extra)
    # A guide that cannot bound what it runs cannot be held to a work limit.
    unbounded = _Busy(3)
    unbounded.max_hidden_work_per_state = lambda n: None
    t = _hard()[0]
    with pytest.raises(SearchContractError):
        LineSearchEngine().search(LineProblem(t, np.ones(DC.NF)), unbounded, SearchBudget(100, max_ast_work=1000))
    assert LineSearchEngine().search(LineProblem(t, np.ones(DC.NF)), unbounded, SearchBudget(100)).evaluations <= 100


def test_time_and_memory_limits_stop_the_search():
    t = _hard()[0]
    problem = LineProblem(t, np.ones(DC.NF))
    # Each limit has a finite backstop, so that a search that ignores the limit ends with the wrong stop reason
    # instead of running until memory runs out.
    r = LineSearchEngine().search(problem, None, SearchBudget(300_000, max_cpu_seconds=0.05))
    assert r.status == UNRESOLVED_BUDGET and r.stop_reason == "max_cpu_seconds"
    assert 0.05 <= r.cpu_seconds < 2.0                        # one candidate past the limit at most; slack for slow runners
    r = LineSearchEngine().search(problem, RelationStateGuide(_state_model()), SearchBudget(100_000, max_wall_seconds=0.05))
    assert r.status == UNRESOLVED_BUDGET and r.stop_reason == "max_wall_seconds"
    assert 0.05 <= r.elapsed_seconds < 2.0
    if not os.path.exists("/proc/self/statm"):
        with pytest.raises(SearchContractError):
            LineSearchEngine().search(problem, None, SearchBudget(10, max_memory_bytes=1))
        pytest.skip("this platform does not report memory use; the memory limit is refused, as it should be")
    r = LineSearchEngine().search(problem, None, SearchBudget(300_000, max_memory_bytes=1))
    assert r.status == UNRESOLVED_BUDGET and r.stop_reason == "max_memory_bytes" and r.peak_memory_bytes >= 1


# ------------------------------------------------------------------------------------------------ 7. exhausted
def test_exhausted_only_when_every_candidate_within_the_line_limit_has_run():
    rng = random.Random(3)
    for t in DC.make_dataset(10, 788, (3, 4)):
        unreachable = dict(t, outs=[[rng.randint(-200, 200) for _ in range(17)] for _ in t["outs"]], out_type=DC.L_)
        r = LineSearchEngine(max_lines=1).search(LineProblem(unreachable, np.ones(DC.NF)), None, SearchBudget(10 ** 6))
        assert r.status == EXHAUSTED and r.stop_reason == "queue_empty" and not r.candidates
        assert r.evaluations == sum(len(DC.arg_choices(list(t["sig"]), f)) for f in range(DC.NF))
        r2 = LineSearchEngine(max_lines=1).search(LineProblem(unreachable, np.ones(DC.NF)), None, SearchBudget(r.evaluations - 1))
        assert r2.status == UNRESOLVED_BUDGET                  # one candidate short: not exhausted
        # With the output type on the last line, the one line allowed may only make a list.
        r3 = LineSearchEngine(max_lines=1, last_type=True).search(LineProblem(unreachable, np.ones(DC.NF)), None, SearchBudget(10 ** 6))
        assert r3.status == EXHAUSTED
        assert r3.evaluations == sum(len(DC.arg_choices(list(t["sig"]), f)) for f in range(DC.NF) if DC.FUNCS[f][2] == DC.L_)
        assert r3.evaluations < r.evaluations


# ------------------------------------------------------------------------------------------------ 8. provenance
def test_duplicate_states_keep_every_path_and_are_expanded_once():
    rng = np.random.default_rng(8)
    tasks = DC.make_dataset(8, 789, (4, 5))
    several = 0
    for t, pl in zip(tasks, _guides(tasks, rng)):
        plain = LineSearchEngine(dedup="set").search(LineProblem(t, pl), None, SearchBudget(1500))
        kept = LineSearchEngine(dedup="set", record_provenance=True).search(LineProblem(t, pl), None, SearchBudget(1500))
        assert (plain.status, plain.evaluations, plain.candidates, plain.unique_states) == \
               (kept.status, kept.evaluations, kept.candidates, kept.unique_states)
        provenance = kept.record["provenance"]
        assert len(provenance) == kept.unique_states
        inputs = {repr([x[j] for x in t["ins"]]) for j in range(len(t["sig"]))}
        for state, paths in provenance.items():
            for prog in paths:
                envs = [DC.run(list(prog), t["sig"], x) for x in t["ins"]]
                made = {repr([env[k] for env in envs]) for k in range(len(t["sig"]), len(envs[0]))}
                assert inputs | made == set(state)             # every recorded program reaches that state
            several += len(paths) > 1
    assert several > 0


# --------------------------------------------------------------------------------------------- guide contract
def test_a_guide_must_return_a_finite_number():
    t = _hard()[0]
    for value in (math.nan, math.inf, True, "1"):
        class Bad:
            def score(self, state, target, depth, context, v=value):
                return v
        with pytest.raises(SearchContractError):
            LineSearchEngine().search(LineProblem(t, np.ones(DC.NF)), Bad(), SearchBudget(100))
    with pytest.raises(SearchContractError):
        LineSearchEngine().search(LineProblem(t, np.ones(DC.NF)), object(), SearchBudget(100))


def test_the_relation_guide_states_how_much_it_runs_per_state():
    class Model:
        def __init__(self, rel):
            self.rel, self.args = rel, ()

        def cost(self, z):
            return 0.0

    class Generated:                                           # like genrel.GenRel: functions run on each new value
        n_x = 3

    class FastGradedRel:                                       # target-only, compiled (study 22): runs none
        pass

    class Unknown:
        pass

    assert RelationStateGuide(Model(DS.Target)).max_hidden_work_per_state(5) == 0
    assert RelationStateGuide(Model(Generated())).max_hidden_work_per_state(5) == 15
    assert RelationStateGuide(Model(FastGradedRel())).max_hidden_work_per_state(5) == 0
    assert RelationStateGuide(Model(Unknown())).max_hidden_work_per_state(5) is None
    with pytest.raises(SearchContractError):
        RelationStateGuide(object())
    assert SearchState(None, None, None, 0).summary is None


# --------------------------------------------------------------------------------------- 9. plans and System
def test_the_state_model_is_planned_only_where_it_was_built():
    for kind in ("hand", "generated"):
        p = plan(Config(state_model=kind), Situation("deepcoder"))
        assert p.state_model == kind and p.engine == {"dedup": "set", "last_type": True}
        assert any("study 20" in r or "study 22" in r for r in p.reasons)
    off = plan(Config(), Situation("deepcoder"))
    assert off.state_model == "" and off.engine == {}
    for situation in (Situation("chain"), Situation("manyops", unseen_ops=40, n_ops=200), Situation("deepcoder", has_training_data=False)):
        p = plan(Config(state_model="hand"), situation)
        assert p.state_model == "" and any("state model 'hand' requested" in r for r in p.reasons)
    for bad in (dict(state_model="neural"), dict(state_model="hand", state_weight=0), dict(state_model="hand", state_trace_tasks=0)):
        with pytest.raises(ValueError):
            plan(Config(**bad), Situation("deepcoder"))


def test_system_trains_the_state_model_and_searches_with_it():
    tests = DC.make_dataset(12, 791, (3, 4))
    cfg = Config(state_model="hand", state_trace_tasks=25, state_trace_budget=800)
    out = System(cfg, log=lambda m: None).solve_deepcoder(seed=990, n_train=1500, n_val=300, test=tests,
                                                           budget=SearchBudget(1500))
    assert out["engine"] == {"dedup": "set", "last_type": True}
    info = out["state_model"]
    assert info["kind"] == "hand" and info["trace_tasks"] == 100 and info["trees"] > 0 and 0.5 < info["auc_held_out"] <= 1.0
    assert len(out["searches"]) == len(tests) == len(out["progs"])
    for t, prog, s in zip(tests, out["progs"], out["searches"]):
        assert s["evaluations"] <= 1500 and s["guide_work"] > 0
        if prog is not None:
            assert DC.check(t, [(DC.NAMES.index(f), tuple(a)) for f, a in prog])
    assert sum(p is not None for p in out["progs"]) >= 3
    # The same System with no state model and a candidate count runs the search of studies 11 to 16.
    base = System(Config(state_model="off"), log=lambda m: None).solve_deepcoder(seed=990, n_train=1500, n_val=300, test=tests,
                                                                  budget=1500)
    assert "searches" not in base and len(base["cands"]) == len(tests)


def test_the_hand_state_model_learns_from_the_same_rows_without_raw_states():
    """The hand state model's traces are collected without the raw states and values that only the generated
    relations need (they are most of the traces' memory); the rows, labels and features are the same either way."""
    tasks = DC.make_dataset(6, 793, (2, 3))
    PL = np.full((len(tasks), DC.MAXT, DC.NF), 1.0 / DC.NF)
    a, b = (DS.collect(tasks, PL, 600, np.random.default_rng(7), n_neg=20, raw=raw, dedup="set", last_type=True) for raw in (False, True))
    assert "states" not in a and "states" in b and len(b["states"]) == len(b["y"]) > 0
    for k in ("X", "y", "task", "depth", "src", "solved", "cands"):
        assert np.array_equal(a[k], b[k]), k
    from nnps.domains import DeepCoderDomain
    d = DeepCoderDomain(plan(Config(state_model="hand", state_trace_tasks=6, state_trace_budget=300), Situation("deepcoder")),
                        992, n_train=600, n_val=150, test=tasks, log=lambda m: None)
    d.state_guide()
    assert "states" not in d._traces[2]
