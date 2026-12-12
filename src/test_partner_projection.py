"""Parity checks for the optional native partner index."""

import random

import pytest

import voc_b64 as b64
import voc_bv
import vocab
import xe


@pytest.fixture
def engine():
    e = xe.Engine(b64, reentrant=True)
    ctx = e.new_context()
    assert ctx
    e.use_context(ctx)
    try:
        e.set_partner(True)
        yield e
    finally:
        e.free_context(ctx)


def compare(e, task, **options):
    e.set_partner_projection(False)
    baseline = e.search(task, **options)
    e.set_partner_projection(True)
    filtered = e.search(task, **options)
    assert baseline["projection_checks"] == baseline["projection_rejections"] == 0
    assert 0 <= filtered["projection_rejections"] <= filtered["projection_checks"]
    ignored = {"cpu", "projection_checks", "projection_rejections"}
    assert {k: v for k, v in baseline.items() if k not in ignored} == {
        k: v for k, v in filtered.items() if k not in ignored
    }
    assert filtered["error"] is None
    if filtered["prog"]:
        assert vocab.check(e.V, task, filtered["prog"])
    return filtered


def example(combine):
    rows = [[0, 3], [1, -7], [-1, 21], [2**63 - 1, -2**63], [-2**63, 117]]
    return dict(sig=["I", "I"], ins=rows, out_type="I",
                outs=[b64.s64(combine(b64.s64(x + 1), y)) for x, y in rows])


def inc_first():
    inc = b64.NAMES.index("INC")
    return [inc] + [i for i in range(len(b64.FUNCS)) if i != inc]


@pytest.mark.parametrize("combine", [
    lambda a, b: a ^ b,
    lambda a, b: a + b,
    lambda a, b: a - b,
    lambda a, b: b - a,
    lambda a, b: a + a,
], ids=["xor", "add", "subtract", "subtract-reversed", "self"])
def test_partner_directions(engine, combine):
    result = compare(engine, example(combine), maxl=2, perm=inc_first())
    assert result["partner_hits"] == 1
    assert result["projection_checks"] > result["projection_rejections"]


def test_projection_collision(engine):
    # With even column length, complementing every word leaves the XOR of
    # rotations unchanged. The implied ~x is absent even though x is indexed.
    xs = [0, 1, 2, 7]
    task = dict(sig=["I"], ins=[[x] for x in xs], out_type="I",
                outs=[(x + 1) ^ ~x for x in xs])
    r = compare(engine, task, maxl=2, max_exec=2, perm=inc_first())
    assert r["projection_checks"] > r["projection_rejections"]
    assert r["prog"] is None


def test_projection_contexts(engine):
    task = example(lambda a, b: b - a)
    options = dict(maxl=2, perm=inc_first())
    initial = engine.search(task, **options)
    assert initial["projection_rejections"] > 0
    engine.set_partner(False)
    assert engine.search(task, **options)["projection_checks"] == 0
    engine.set_partner(True)
    engine.set_partner_projection(False)
    ctx = engine.new_context()
    assert ctx
    try:
        engine.use_context(ctx)
        assert engine.search(task, **options)["projection_checks"] == 0
        engine.set_partner(True)
        assert engine.search(task, **options)["projection_checks"] == initial["projection_checks"]
    finally:
        engine.free_context(ctx)


def test_projection_repeated_search(engine):
    rng = random.Random(211)
    rejections = 0
    for i in range(36):
        n = (2, 5, 12, 24)[i % 4]
        length = 2 + i % 3
        task = vocab.make_task(b64, rng, length, n_ex=n)
        r = compare(engine, task, maxl=length, max_exec=15_000, perm=vocab.order(b64, i))
        rejections += r["projection_rejections"]
    assert rejections > 0


def test_other_domains_bypass_projection():
    e = xe.Engine(voc_bv, reentrant=True)
    ctx = e.new_context()
    assert ctx
    e.use_context(ctx)
    try:
        e.set_partner(True)
        task = vocab.make_task(voc_bv, random.Random(76), 3)
        r = compare(e, task, maxl=3, max_exec=15_000)
        assert r["projection_checks"] == 0
    finally:
        e.free_context(ctx)
