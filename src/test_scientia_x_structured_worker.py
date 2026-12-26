"""Actual fresh-process built-in discovery and fail-closed callback checks."""
from math import sin
from random import Random
import threading
import sys

import pytest

from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, discover, replay
from scientia_x import api, isolation
from scientia_x.portfolio import DiscoveryPortfolio

pytestmark = [pytest.mark.fork_worker, pytest.mark.skipif(sys.platform != "linux", reason="Linux structured worker")]


def data():
    rng = Random(82)
    def split(n):
        rows = tuple({"x": rng.uniform(-2, 2)} for _ in range(n))
        return DiscoveryProblem("fit", ("x",), rows, tuple(sin(r["x"]**2) for r in rows))
    return split(48), Evidence(split(16), tolerance=1e-8)


def test_threaded_builtin_and_replay_without_legacy_fork(monkeypatch):
    train, evidence = data()
    stop = threading.Event()
    thread = threading.Thread(target=stop.wait)
    thread.start()
    try:
        def forbidden(*args, **kwargs):
            raise AssertionError("legacy fork called")
        monkeypatch.setattr(isolation.os, "fork", forbidden)
        report = discover(train, DiscoveryBudget(max_seconds=20), evidence, options={"folds": 3})
        assert report.status == "VALIDATED" and report.queries == 0
        assert report.cpu_us > 0 and report.peak_kib > 0
        assert replay(train, evidence, report.certificate, report.digest)
        assert not replay(train, evidence, report.certificate, "0"*64)
        failed = discover(train, DiscoveryBudget(memory_bytes=1, max_seconds=20), evidence)
        assert failed.status == "MEMORY_LIMIT" and not failed.certificate
    finally:
        stop.set()
        thread.join()


def test_protocol_preserves_reserved_label_separation_and_rejects_callback():
    import io
    import json
    import time
    from scientia_x._structured_transport import _write_request

    train, evidence = data()
    inputs, _, _ = api._splits(train, evidence)
    args = (train, inputs, DiscoveryBudget(), "science", {}, DiscoveryPortfolio(),
            None, None, None, None, bytearray(1))
    request = api._structured_request(api._propose, args)
    assert request["operation"] == "propose"
    assert "train_y" not in request["data"]["inputs"]
    # The request is a shallow view, not an already-decoded JSON object.
    assert request["data"]["problem"]["train_y"] is train.train_y
    assert request["data"]["problem"]["train_x"] is train.train_x
    assert request["data"]["inputs"]["train_x"] is inputs.train_x
    output = io.BytesIO()
    _write_request(request, output, time.monotonic() + 5, normalize_mappings=True)
    wire = json.load(output)
    assert wire["operation"] == "propose"
    assert "train_y" not in wire["data"]["inputs"]
    assert wire["data"]["problem"]["train_y"] == list(train.train_y)
    assert wire["data"]["inputs"]["train_x"] == [dict(row) for row in inputs.train_x]
    assert api._structured_dispatch(wire["operation"], wire["data"])["status"] == "CANDIDATE"
    args = args[:7] + (lambda row: 0,) + args[8:]
    with pytest.raises(isolation.IsolationError, match="UNSUPPORTED"):
        api._structured_request(api._propose, args)
    with pytest.raises(ValueError):
        api._structured_dispatch("unknown", request["data"])


def test_exact_structured_requests_do_not_load_numerical_dependencies():
    """Fresh interpreter, real dispatch and proof, no NumPy import permitted."""
    from pathlib import Path
    import subprocess
    import textwrap
    source = str(Path(api.__file__).resolve().parents[1])
    code = textwrap.dedent(r"""
        import importlib.abc
        import sys
        sys.path.insert(0, sys.argv[1])
        class NoNumericalImports(importlib.abc.MetaPathFinder):
            def find_spec(self, fullname, path=None, target=None):
                if fullname.split('.')[0] in ('numpy', 'scipy', 'sklearn'):
                    raise AssertionError('unnecessary numerical import: ' + fullname)
        guard = NoNumericalImports()
        sys.meta_path.insert(0, guard)
        from scientia_x import api, DiscoveryBudget, DiscoveryProblem, Evidence, rdte
        from scientia_x.portfolio import DiscoveryPortfolio
        names = ('x', 'z')
        def sample(tag, points):
            rows = tuple(dict(zip(names, p)) for p in points)
            return DiscoveryProblem(tag, names, rows, tuple(x*x+z*z for x,z in points))
        train = sample('exact-dev', rdte.design(2))
        x,z = (('var', n) for n in names)
        evidence = Evidence(sample('exact-check', ((-5,6),(0,7),(4,-4),(7,0),(3,5))),
                            reference=('add', ('mul', x, x), ('mul', z, z)))
        budget = DiscoveryBudget(max_queries=0)
        inputs, _, _ = api._splits(train, evidence)
        args = (train, inputs, budget, 'rdte', {}, DiscoveryPortfolio(),
                None, None, None, None, bytearray(1))
        request = api._structured_request(api._propose, args)
        result = api._structured_dispatch(request['operation'], request['data'])
        assert result['status'] == 'CANDIDATE'
        args = (train, inputs, None, evidence.alpha, evidence.reference,
                result['candidate'], [], budget, {}, None, None)
        request = api._structured_request(api._verify, args)
        checked = api._structured_dispatch(request['operation'], request['data'])
        assert checked['status'] == 'CHECKED' and checked['proof']
        assert tuple(checked['predictions']) == evidence.holdout.train_y
        assert not any(m.split('.')[0] in ('numpy','scipy','sklearn') for m in sys.modules)
        sys.meta_path.remove(guard)
        # Numerical fitting must still work when explicitly requested.
        from scientia_x import fit_science
        from math import sin
        from random import Random
        rng = Random(82)
        rows = tuple({'x': rng.uniform(-2,2)} for _ in range(48))
        problem = DiscoveryProblem('numeric-dev', ('x',), rows,
                                   tuple(sin(r['x']**2) for r in rows))
        model = fit_science(problem)
        assert 'numpy' in sys.modules and model is not None
        assert abs(model.predict({'x': 0.7})-sin(0.7**2)) < 1e-8
        """)
    result = subprocess.run([sys.executable, "-I", "-c", code, source],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


def test_sealed_policy_routes_fresh_only_and_refuses_fallback(monkeypatch):
    train, evidence = data()
    calls = []

    def forbidden(*args, **kwargs):
        raise AssertionError("sealed policy fell back to legacy execution")

    def denied(request, **kwargs):
        assert kwargs["sealed"] is True
        assert kwargs["cpu_seconds"] == 2
        assert kwargs["memory_bytes"] == 256*1024**2
        calls.append(request["operation"])
        raise isolation.IsolationError("POLICY_UNAVAILABLE")

    monkeypatch.setattr(api, "run_isolated", forbidden)
    monkeypatch.setattr(api, "run_request", denied)
    budget = DiscoveryBudget(cpu_seconds=2, memory_bytes=256*1024**2, max_seconds=20)
    report = discover(train, budget, evidence, sealed_worker=True)
    assert report.status == "POLICY_UNAVAILABLE" and not report.certificate
    assert calls == ["propose"]
    report = discover(train, budget, evidence, sealed_worker=True, oracle=lambda row: 0)
    assert report.status == "UNSUPPORTED" and not report.certificate
    assert calls == ["propose"]
    with pytest.raises(ValueError, match="sealed worker"):
        discover(train, DiscoveryBudget(), evidence, sealed_worker=True)
    with pytest.raises(ValueError, match="sealed worker"):
        discover(train, budget, evidence, sealed_worker=1)

