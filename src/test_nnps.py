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


if __name__ == "__main__":
    test_plans()
    test_chain_loop_small()
    print("ok")
