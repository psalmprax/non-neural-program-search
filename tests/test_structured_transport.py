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

# Request cap applies while preparing input, before allocating a full JSON
# string or launching the child. Use a small cap to exercise both aggregate
# and single-scalar overflow without large test allocations.
from scientia_x import _structured_transport as transport
with (patch.object(transport, "MAX_REQUEST", 128),
      patch("os.posix_spawn", side_effect=AssertionError("oversized spawn")),
      patch("json.dumps", side_effect=AssertionError("unbounded serialization"))):
    reject("x" * 1000, "RESOURCE_LIMIT")
    reject(["x"] * 1000, "RESOURCE_LIMIT")
    reject(chr(0x1f600) * 100, "RESOURCE_LIMIT")
    reject("x", "TIME_LIMIT", deadline=time.monotonic()-1)
    cycle = []
    cycle.append(cycle)
    reject(cycle, "INVALID_EVIDENCE")

# Verify exact bytes and inclusive byte-limit semantics independently of spawn.
import io, json
payload = {"unicode": chr(0x1f600), "nested": [True, None, -1.25, {"a": 7}],
           "escaped": chr(34) + chr(92) + chr(10), 123: (1, 2)}
expected = json.dumps(payload, allow_nan=False, separators=(",", ":")).encode("utf-8")
for cap in (len(expected), len(expected)-1):
    with patch.object(transport, "MAX_REQUEST", cap):
        output = io.BytesIO()
        try:
            transport._write_request(payload, output, time.monotonic()+2)
        except IsolationError as exc:
            assert cap == len(expected)-1 and exc.status == "RESOURCE_LIMIT"
        else:
            assert cap == len(expected) and output.read() == expected

# Exercise the long-scalar preflight and the inclusive cap around escaped
# chunk boundaries. Aliased containers are valid; only active cycles fail.
shared = [1, "repeat"]
for payload in (chr(0x1f600)*8193, chr(10)*8193, "a"*8193,
                chr(0xd800)*8192, [shared, shared],
                {None: 1, False: 2, 1.25: 3}):
    expected = json.dumps(payload, allow_nan=False, separators=(",", ":")).encode("utf-8")
    for cap in (len(expected), len(expected)-1):
        with patch.object(transport, "MAX_REQUEST", cap):
            output = io.BytesIO()
            try:
                transport._write_request(payload, output, time.monotonic()+2)
            except IsolationError as exc:
                assert cap == len(expected)-1 and exc.status == "RESOURCE_LIMIT"
            else:
                assert cap == len(expected) and output.read() == expected

# Periodic deadline checks must fire during both preflight and encoding.
for tick in (2, 9):
    checks = iter([0.0]*tick + [2.0]*1000)
    with patch.object(transport.time, "monotonic", side_effect=lambda: next(checks)):
        try:
            transport._write_request(["x"]*512, io.BytesIO(), 1.0)
        except IsolationError as exc:
            assert exc.status == "TIME_LIMIT"
        else:
            raise AssertionError("expired encoding accepted")

stop = threading.Event()
thread = threading.Thread(target=stop.wait)
thread.start()
try:
    with patch("os.fork", side_effect=AssertionError("legacy fork called")):
        m = {}
        r = call({"x": 42}, metrics=m)
        assert r["data"] == {"x": 42} and r["pid"] != os.getpid()
        complex_data = {"unicode": chr(0x1f600) + chr(0x00e9), "nested": [True, None, -1.25, {"a": 7}], "escapes": chr(34) + chr(92) + chr(10)}
        assert call(complex_data)["data"] == complex_data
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
