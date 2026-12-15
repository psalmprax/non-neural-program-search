"""Last-use release preserves exact verification and bounded work."""
from itertools import product
import weakref

from scientia_x import computational_dag as dag


def _dense_fixture():
    exponents = [e for e in product(range(5), repeat=4) if sum(e) <= 4][:64]
    terms = [[list(e), '1'] for e in exponents]
    return terms, dag.compile_dag(terms, dimension=4)


def test_last_use_releases_expanded_intermediates(monkeypatch):
    terms, compiled = _dense_fixture()
    assert compiled['status'] == 'COMPILED'
    original = dag._combine
    references, live_counts = [], []

    class Tracked(dict):
        pass

    def track(*args):
        result = Tracked(original(*args))
        references.append(weakref.ref(result))
        live_counts.append(sum(ref() is not None for ref in references))
        return result

    monkeypatch.setattr(dag, '_combine', track)
    checked = dag.verify(compiled['program'], terms, dimension=4,
                         expected_pin=compiled['program_pin'])
    assert checked['status'] == 'EXACT_PROOF'
    assert len(references) > 60
    # The long sum's completed prefixes have no future users. Shared
    # monomials remain live only until their actual last reference.
    assert max(live_counts) <= 64
    assert all(ref() is None for ref in references)


def test_shared_references_and_budget_receipts():
    x, y = [[[1, 0], '1']], [[[0, 1], '1']]
    shared = ['add', x, y]
    expression = ['add', ['mul', shared, shared], shared]
    compiled = dag.compile_dag(expression, dimension=2)
    program, digest = compiled['program'], compiled['program_pin']
    target = [[[0, 1], '1'], [[0, 2], '1'], [[1, 0], '1'],
              [[1, 1], '2'], [[2, 0], '1']]
    receipt = dag.verify(program, target, dimension=2, expected_pin=digest)
    assert receipt['status'] == 'EXACT_PROOF'
    assert receipt['arithmetic_cost'] == 3
    assert dag.verify(program, target, dimension=2, expected_pin=digest,
                      max_ops=receipt['work']) == receipt
    assert dag.verify(program, target, dimension=2, expected_pin=digest,
                      max_ops=receipt['work']-1)['status'] == 'BUDGET_EXHAUSTED'
    assert dag.verify(program, [], dimension=2, expected_pin=digest)['status'] == 'REJECTED'
