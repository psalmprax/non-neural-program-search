"""Cross-check inverse polynomial proposals against independent scoring and proof."""

from itertools import product

from scientia_x import (
    DiscoveryProblem, EvidenceLedger, ExhaustiveExpressionProposer,
    ProposalMemory, ResidualExpressionProposer, evaluate_expression,
    verify_polynomial_equivalence,
)


def square_problem(xs):
    return DiscoveryProblem("offset", ("x",), tuple({"x": x} for x in xs),
                            tuple(x*x + 1 for x in xs))


def test_offset_probes_and_budget():
    proposer = ResidualExpressionProposer()
    problem = square_problem((1, 2, 3))
    batch = proposer.propose(problem, budget=100, seed=7)
    best = batch.candidates[0]
    assert best.training_mse == 0
    assert best.metadata["search"] == "inverse"
    assert evaluate_expression(best.program, {"x": -4}) == 17
    # Four leaves, 36 size-three trees, four inverse probes, one final tree.
    assert batch.evaluations == 41
    assert best.metadata["probes_so_far"] == 4
    assert batch.work_used == (4 + 36 * 3 + 4 * 3 + 5) * 3
    for limit in (1, 12, 336, 344, batch.work_used - 1):
        cut = proposer.propose(problem, budget=100, seed=7, work_budget=limit)
        assert cut.work_used <= limit
        assert cut.stop_reason == "work_budget_exhausted"
        assert all(c.training_mse > 0 for c in cut.candidates)
    cut = proposer.propose(problem, budget=40, seed=7)
    assert cut.evaluations == 40
    assert cut.stop_reason == "evaluation_budget_exhausted"
    ledger = EvidenceLedger()
    try:
        memory = ProposalMemory(ledger)
        memory.archive_batch(batch)
        assert len(memory.batches()) == 1
    finally:
        ledger.close()


def test_training_equivalence_is_local_to_observations():
    proposer = ResidualExpressionProposer()
    initial = proposer.propose(square_problem((0, 1)), budget=100, seed=1)
    refined = proposer.propose(square_problem((0, 1, 2)), budget=100, seed=1)
    assert initial.candidates[0].training_mse == refined.candidates[0].training_mse == 0
    assert evaluate_expression(initial.candidates[0].program, {"x": 2}) == 3
    assert evaluate_expression(refined.candidates[0].program, {"x": 2}) == 5


def test_rounding_can_hide_inverse():
    rows = tuple({"x": x, "y": y} for x, y in ((1, 1e20), (2, 0), (3, 3), (4, 7)))
    problem = DiscoveryProblem("rounding", ("x", "y"), rows, (1e20, 4, 12, 23), target_name="z")
    assert problem.train_y[0] - rows[0]["y"] == 0
    batch = ResidualExpressionProposer().propose(problem, budget=1000, seed=1)
    assert batch.candidates[0].training_mse == 0
    assert batch.candidates[0].metadata["search"] == "forward"


def test_residual_covers_all_five_node_polynomials():
    rows = tuple({"x": x, "y": y} for x, y in product(range(-2, 3), repeat=2))
    names = ("x", "y")
    empty = DiscoveryProblem("index", names, rows, (0,) * len(rows), target_name="z")
    baseline = ExhaustiveExpressionProposer(operators=("add", "sub", "mul"))
    targets = {}
    for c in baseline.propose(empty, budget=2000, seed=1).candidates:
        values = tuple(evaluate_expression(c.program, row) for row in rows)
        targets.setdefault(values, c.program)
    assert len(targets) == 112
    proposer = ResidualExpressionProposer()
    for i, (values, reference) in enumerate(targets.items()):
        problem = DiscoveryProblem(str(i), names, rows, values, target_name="z")
        batch = proposer.propose(problem, budget=1000, seed=1)
        best = batch.candidates[0]
        assert best.training_mse == 0
        check = verify_polynomial_equivalence(best.program, reference, variables=names)
        assert check.status == "VERIFIED_EQUIVALENT"
