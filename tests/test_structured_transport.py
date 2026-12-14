"""Transport-level subprocess controls without numerical/scientific dependencies.

The copied entry and transport files are the actual production sources.
The stub dispatcher is deliberately not a scientific verification test.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "src" / "scientia_x"

DISPATCH = '''
import os, time

def _structured_dispatch(op, data):
    print("not a protocol packet", flush=True)
    if data == "busy":
        while True:
            pass
    if data == "sleep":
        time.sleep(20)
    if data == "large":
        return "x" * 100000
    if data == "error":
        raise RuntimeError("fixture")
    return dict(operation=op, data=data, pid=os.getpid(), session=os.getsid(0))
'''

CHECK = '''
import os, signal, sys, threading, time
from unittest.mock import patch

sys.path.insert(0, sys.argv[1])
from scientia_x._structured_transport import run_request
from scientia_x.isolation import IsolationError

def call(data, *, operation="verify", **kw):
    opts = dict(deadline=time.monotonic()+5, memory_bytes=None,
                cpu_seconds=None, output_bytes=65536, metrics={})
    opts.update(kw)
    return run_request(dict(schema="scientia-structured-worker-v1",
                            operation=operation, data=data), **opts)

def reject(data, status, **kw):
    try:
        call(data, **kw)
    except IsolationError as exc:
        assert exc.status == status, (status, exc.status)
    else:
        raise AssertionError(status)

# Never start a child while an explicit SIGCHLD handler could reap it.
# Mock spawn to make the regression deterministic without a PID reuse race.
original = signal.getsignal(signal.SIGCHLD)
try:
    for handler in (signal.SIG_IGN, lambda *_: None):
        signal.signal(signal.SIGCHLD, handler)
        with patch("os.posix_spawn", side_effect=AssertionError("unsafe spawn")):
            reject("x", "UNSUPPORTED")
finally:
    signal.signal(signal.SIGCHLD, original)

stop = threading.Event()
thread = threading.Thread(target=stop.wait)
thread.start()
try:
    with patch("os.fork", side_effect=AssertionError("legacy fork called")):
        m = {}
        r = call({"x": 42}, metrics=m)
        assert r["data"] == {"x": 42} and r["pid"] != os.getpid()
        assert r["pid"] == r["session"] and m["cpu_us"] > 0 and m["peak_kib"] > 0
        reject("large", "RESULT_LIMIT", output_bytes=100)
        reject("sleep", "TIME_LIMIT", deadline=time.monotonic()+0.2)
        reject("busy", "CPU_LIMIT", cpu_seconds=1)
        reject("x", "MEMORY_LIMIT", memory_bytes=1)
        reject("error", "WORKER_ERROR")
        reject(float("nan"), "INVALID_EVIDENCE")
        reject("x", "INVALID_EVIDENCE", operation="eval")
finally:
    stop.set()
    thread.join()
'''


@unittest.skipUnless(sys.platform == "linux", "Linux structured worker")
class TransportTests(unittest.TestCase):
    def test_threaded_transport_and_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "scientia_x"
            package.mkdir()
            for name in ("_structured_transport.py", "_structured_entry.py"):
                shutil.copyfile(SOURCE / name, package / name)
            (package / "__init__.py").write_text("")
            (package / "api.py").write_text(DISPATCH)
            (package / "isolation.py").write_text(
                "class IsolationError(RuntimeError):\n"
                "    def __init__(self,status):\n"
                "        self.status=status\n"
                "        super().__init__(status)\n")
            subprocess.run([sys.executable, "-I", "-S", "-c", CHECK, tmp],
                           check=True, timeout=30)


if __name__ == "__main__":
    unittest.main()
