"""Fast tests of the integrated system (python3 -m pytest -q test_nnps.py, or python3 test_nnps.py)."""
import os

os.environ.setdefault("TN_MAXLEN", "7")
from nnps import Config, Situation, System, plan            # noqa: E402
from nnps import chain                                       # noqa: E402


def test_plans():
    assert plan(Config(), Situation("chain")).guide == "trees"
    assert plan(Config(neural_allowed=True), Situation("chain")).guide == "trees&nn"
    assert plan(Config(non_neural_ensemble=True), Situation("chain")).guide == "trees&tt"
    p = plan(Config(), Situation("chain", has_training_data=False))
    assert p.loop and p.round0 == "match" and p.guide == "trees"          # the loop always starts from nothing
    assert plan(Config(), Situation("deepcoder", has_training_data=False)).guide == "match"
    assert plan(Config(), Situation("manyops", unseen_ops=40, n_ops=200)).guide == "tt_drop*match"
    assert plan(Config(neural_allowed=True), Situation("manyops", unseen_ops=40, n_ops=200)).guide == "nn_drop*match"
    p = plan(Config(), Situation("chain"))
    assert (p.library_actions, p.library_features, p.practice_tasks, p.budget, p.rounds) == (True, True, 3000, 600, 5)
    assert all(p.reasons)
    assert p.depth_guides == ""                                                # D1: no effect in the loop
    assert plan(Config(), Situation("deepcoder")).guide == "lines"            # D2 passed
    assert plan(Config(neural_allowed=True), Situation("deepcoder")).guide == "lines&nn"
    # every plan names a guide its domain builds (30 November: two combinations used to name one it rejects)
    for kw in (dict(non_neural_ensemble=True, depth_guides="off"), dict(non_neural_ensemble=True), dict(depth_guides="split&shared")):
        assert plan(Config(**kw), Situation("deepcoder")).guide in ("trees", "trees&nn", "lines", "lines&nn"), kw
    p = plan(Config(neural_allowed=True, depth_guides="split"), Situation("chain"))
    assert not (p.depth_guides and p.guide != "trees")
    p = plan(Config(non_neural_ensemble=True), Situation("deepcoder"))
    assert "tensor train (study 15" not in p.explain()                    # the explanation matches the plan
    assert plan(Config(seq_lambda=0.5), Situation("chain")).seq_lambda == 0.5
    assert plan(Config(depth_guides="off"), Situation("deepcoder")).guide == "trees"


def test_chain_loop_small():
    cfg = Config(practice_tasks=40, rounds=2, budget=200)
    pool = chain.pool_for(999, n=60)
    res = System(cfg, log=lambda m: None).self_improve(pool=pool, pool_seed=999)
    assert len(res["curve"]) == 3 and res["curve"] == sorted(res["curve"])      # never loses a solved task
    for t, p in zip(pool, res["progs"]):                                        # every reported program solves its task
        if p is not None:
            prog = [chain.NAMES.index(x) for x in p]
            assert [chain.run(prog, x) for x in t["ins"]] == t["outs"]


def test_sequence():
    import numpy as np
    from nnps import plan_sequence
    from nnps.regress import seq_streams
    assert plan_sequence(Config(), "text")["model"] == "context-mixer"
    assert plan_sequence(Config(), "tokens", low_bits=2)["model"] == "context-mixer+side"
    assert plan_sequence(Config(neural_allowed=True), "tokens")["model"] == "gru"          # study 18: L2 failed for the mixer
    tr, te, _, _ = seq_streams()
    m = System(Config(), log=lambda m: None).sequence_model("text").fit(tr[:30])
    bits = m.bits(te[:4])
    n = sum(map(len, te[:4]))
    assert 0 < bits.sum() / n < 1.5                                             # the files reuse their own names: far below 8 bits
    d = m.next_dist()
    assert abs(d.sum() - 1) < 1e-9 and (d >= 0).all()
    first, rest = m.bits(te[0][:300]).sum() / 300, m.bits(te[0]).sum() / len(te[0])
    assert rest < first                                                         # it gets better as it reads the file


def test_synthesize():
    """Programming by example through the package (xe.c, studies 28-29): the program fits the examples and runs."""
    from nnps import synthesize
    r = synthesize("il", [([[3, 1, 2]], 6), ([[5, 5]], 10), ([[1, -4, 7, 2]], 6)], time_limit=1.0, scorer=None)
    assert r is not None and r["run"]([[10, 20]]) == 30
    assert synthesize("bv", [([5], 10), ([7], 14)], time_limit=0.5, scorer=None)["lines"] == 1
    import run28
    scorer_file = f"{run28.CACHE}/scorer28_st_32_gen.txt"
    if not os.path.exists(scorer_file):         # the trained scorer is not in the repository (made by run28.py)
        print("skipped: no", scorer_file)
        return
    r = synthesize("st", [(["john.smith@acme.com"], "JOHN"), (["ann.lee@globex.org"], "ANN"), (["bo.diaz@initech.net"], "BO")], time_limit=2.0)
    assert r is not None and r["run"](["cy.wu@hooli.io"]) == "CY", r and r["text"]


if __name__ == "__main__":
    test_plans()
    test_chain_loop_small()
    test_sequence()
    test_synthesize()
    print("ok")
