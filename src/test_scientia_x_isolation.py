import os
import signal
import sys
import time

import pytest

from scientia_x.isolation import IsolationError, run_isolated
from scientia_x.verification import verify_polynomial_equivalence


pytestmark = [pytest.mark.skipif(sys.platform != "linux", reason="Linux worker"),
              pytest.mark.fork_worker]  # needs a single-threaded process; see conftest.py


def test_local_callback_and_proof_use_private_worker():
    calls = []

    def verify(*, variable):
        calls.append(variable)
        expr = ("var", variable)
        result = verify_polynomial_equivalence(expr, ("mul", ("const", 1), expr),
                                                variables=(variable,))
        return {"pid": os.getpid(), "group": os.getpgrp(), "status": result.status}

    result = run_isolated(verify, timeout=2, variable="x")
    assert result["status"] == "VERIFIED_EQUIVALENT" and calls == []
    assert result["group"] == result["pid"] != os.getpid()
    with pytest.raises(ChildProcessError):
        os.waitpid(result["pid"], os.WNOHANG)


def test_blocked_oracle_is_interrupted_and_worker_reaped():
    start = time.monotonic()
    with pytest.raises(IsolationError, match="TIME_LIMIT") as caught:
        run_isolated(signal.pause, timeout=0.1)
    assert caught.value.status == "TIME_LIMIT"
    assert time.monotonic() - start < 3
    assert run_isolated(lambda x: x**2, 9, timeout=2) == 81


def test_address_space_limits_apply_only_to_child():
    import resource

    original = resource.getrlimit(resource.RLIMIT_AS)
    with open("/proc/self/statm", "rb") as stat:
        current = int(stat.read().split()[0]) * os.sysconf("SC_PAGE_SIZE")
    cap = current + 16 * 1024**2
    # The forked child inherits the parent's free heap, which can already hold
    # a fixed-size allocation after memory-heavy work. Request more than the
    # whole inherited address space, so it cannot fit without crossing the cap.
    with pytest.raises(IsolationError, match="MEMORY_LIMIT"):
        run_isolated(bytearray, current + 64 * 1024**2, timeout=2, memory_bytes=cap)
    with pytest.raises(IsolationError, match="MEMORY_LIMIT"):
        run_isolated(lambda: True, timeout=2, memory_bytes=1)
    assert resource.getrlimit(resource.RLIMIT_AS) == original


@pytest.mark.parametrize("fn,status", [
    (lambda: "x" * 100000, "RESULT_LIMIT"),
    (lambda: object(), "WORKER_ERROR"),
    (lambda: float("nan"), "WORKER_ERROR"),
    (lambda: 1/0, "WORKER_ERROR"),
    (lambda: os._exit(1), "WORKER_ERROR"),
])
def test_failure_never_returns_a_partial_result(fn, status):
    with pytest.raises(IsolationError, match=status):
        run_isolated(fn, timeout=2)


@pytest.mark.parametrize("options", [dict(timeout=0), dict(timeout=float("nan")),
                                     dict(timeout=1, memory_bytes=True)])
def test_invalid_limits(options):
    with pytest.raises(ValueError):
        run_isolated(lambda: None, **options)
