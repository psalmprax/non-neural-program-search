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
    if isinstance(data, dict) and "check_inherited_file" in data:
        wanted = tuple(data["check_inherited_file"])
        for name in os.listdir("/proc/self/fd"):
            try:
                info = os.fstat(int(name))
            except OSError:
                continue
            if (info.st_dev, info.st_ino) == wanted:
                return {"inherited_file": True}
        return {"inherited_file": False}
    if data == "request_fd":
        import stat
        return stat.S_ISCHR(os.fstat(0).st_mode) and os.read(0, 1) == b""
    if isinstance(data, dict) and "seal_probe" in data:
        import socket
        denied = []
        for action in (lambda: os.open(data["seal_probe"], os.O_RDONLY),
                       lambda: os.open(data["seal_probe"], os.O_WRONLY),
                       lambda: socket.socket(), lambda: os.fork()):
            try:
                action()
            except PermissionError:
                denied.append(True)
            else:
                denied.append(False)
        return denied
    if data == "seal_descriptor_probe":
        import stat
        denied = []
        for fd in range(3, 64):
            try:
                info = os.fstat(fd)
            except OSError:
                continue
            if stat.S_ISSOCK(info.st_mode):
                try:
                    os.write(fd, b"")
                except PermissionError:
                    denied.append(True)
                else:
                    denied.append(False)
        return denied
    if data == "environment":
        return dict(os.environ)
    if data == "cpu_signal":
        import signal
        return {"default": signal.getsignal(signal.SIGXCPU) == signal.SIG_DFL,
                "blocked": signal.SIGXCPU in signal.pthread_sigmask(signal.SIG_BLOCK, set())}
    if data == "busy":
        while True:
            pass
    if data == "sleep":
        time.sleep(20)
    if data == "large":
        return "x" * 100000
    if data == "large_key":
        return {"x" * 100000: 1}
    if data == "large_unicode":
        return chr(0x1f600) * 10000
    if data == "error":
        raise RuntimeError("fixture")
    return dict(operation=op, data=data, pid=os.getpid(), session=os.getsid(0))
'''

CHECK = '''
import os, signal, sys, tempfile, threading, time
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

# The request tempfile must no longer be reachable by the dispatcher.
assert call("request_fd") is True
# Strict post-import mode fails closed on unsupported hosts. On Linux with
# libseccomp, ordinary file opens, network creation and fork are denied.
with tempfile.NamedTemporaryFile() as private:
    # Use a synthetic readable and writable fixture, not protected input.
    private.write(b"fixture"); private.flush()
    probe = {"seal_probe": private.name}
    try:
        result = call(probe, sealed=True)
    except IsolationError as exc:
        assert exc.status == "POLICY_UNAVAILABLE", exc.status
        if os.environ.get("SCIENTIA_REQUIRE_SEAL") == "1":
            raise
        print("seal unavailable", flush=True)
    else:
        assert result == [True, True, True, True], result
        assert call("seal_descriptor_probe", sealed=True) == [True]
        print("seal enforced", flush=True)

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

# Even without an explicit request CPU cap, the worker inherits any host
# RLIMIT_CPU. Its soft-limit signal must remain effective rather than inherit
# an ignored disposition or blocked mask. Restore the embedding host state.
import resource
original_cpu = resource.getrlimit(resource.RLIMIT_CPU)
original_handler = signal.getsignal(signal.SIGXCPU)
original_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGXCPU})
try:
    signal.signal(signal.SIGXCPU, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_CPU, (1, original_cpu[1]))
    assert call("cpu_signal") == {"default": True, "blocked": False}
    metrics = {}
    reject("busy", "CPU_LIMIT", deadline=time.monotonic()+10, metrics=metrics)
    assert metrics["cpu_us"] >= 500000
    assert resource.getrlimit(resource.RLIMIT_CPU) == (1, original_cpu[1])
    assert signal.getsignal(signal.SIGXCPU) == signal.SIG_IGN
    assert signal.SIGXCPU in signal.pthread_sigmask(signal.SIG_BLOCK, set())
finally:
    resource.setrlimit(resource.RLIMIT_CPU, original_cpu)
    signal.signal(signal.SIGXCPU, original_handler)
    signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)

# Request cap applies while preparing input, before allocating a full JSON
# string or launching the child. Use a small cap to exercise both aggregate
# and single-scalar overflow without large test allocations.
from scientia_x import _structured_transport as transport
# Parent-side limits must be validated before opening files or spawning.
with (patch("os.posix_spawn", side_effect=AssertionError("invalid limits spawned")),
      patch.object(transport.tempfile, "TemporaryFile", side_effect=AssertionError("invalid limits allocated"))):
    for invalid in ({"output_bytes": 0}, {"output_bytes": 65537},
                    {"output_bytes": 2**62}, {"output_bytes": True},
                    {"memory_bytes": -1}, {"memory_bytes": 2**63},
                    {"cpu_seconds": -1}, {"cpu_seconds": 2**31},
                    {"cpu_seconds": 1.5}, {"deadline": float("nan")},
                    {"deadline": float("inf")}, {"deadline": 10**400},
                    {"deadline": time.monotonic()+2**31},
                    {"normalize_mappings": 1}, {"metrics": None}, {"metrics": []}, {"sealed": 1}):
        reject("x", "INVALID_EVIDENCE", **invalid)

# Resource setup failures must fail closed with the public worker error,
# without spawning or leaking a partially opened input/output file.
import errno, io
with patch("os.posix_spawn", side_effect=AssertionError("setup failure spawned")):
    with patch.object(transport.tempfile, "TemporaryFile", side_effect=OSError(errno.EMFILE, "fd limit")):
        reject("x", "WORKER_ERROR")
    partial_input = io.BytesIO()
    with (patch.object(transport.tempfile, "TemporaryFile", return_value=partial_input),
          patch("builtins.open", side_effect=OSError(errno.EACCES, "devnull denied"))):
        reject("x", "WORKER_ERROR")
    assert partial_input.closed
    partial_input, partial_error = io.BytesIO(), io.BytesIO()
    with (patch.object(transport.tempfile, "TemporaryFile", return_value=partial_input),
          patch("builtins.open", return_value=partial_error),
          patch.object(transport.socket, "socketpair", side_effect=OSError(errno.ENFILE, "fd table limit"))):
        reject("x", "WORKER_ERROR")
    assert partial_input.closed and partial_error.closed
    with patch.object(transport.tempfile, "TemporaryFile", side_effect=AssertionError("expired setup allocated")):
        reject("x", "TIME_LIMIT", deadline=time.monotonic()-1)

# A failure closing a temporary duplicate after successful spawn must not
# lose ownership of the child or advertise an unsupported pre-spawn path.
import fcntl
real_spawn, real_close, real_fcntl = os.posix_spawn, os.close, fcntl.fcntl
spawned, duplicates = [], set()

def track_spawn(*args, **kwargs):
    pid = real_spawn(*args, **kwargs)
    spawned.append(pid)
    return pid

def track_duplicate(fd, command, *args):
    result = real_fcntl(fd, command, *args)
    if command == fcntl.F_DUPFD_CLOEXEC:
        duplicates.add(result)
    return result

def fail_close(fd):
    real_close(fd)
    if fd in duplicates and spawned:
        duplicates.remove(fd)
        raise OSError(errno.EIO, "injected post-spawn close failure")

saved = os.dup(0)
inheritable = os.get_inheritable(0)
metrics = {}
try:
    os.close(0)
    with (patch.object(os, "posix_spawn", track_spawn),
          patch.object(fcntl, "fcntl", track_duplicate),
          patch.object(os, "close", fail_close)):
        reject("sleep", "WORKER_ERROR", metrics=metrics)
    assert len(spawned) == 1 and "cpu_us" in metrics
    try:
        os.waitpid(spawned[0], os.WNOHANG)
    except ChildProcessError:
        pass
    else:
        raise AssertionError("child was not reaped after post-spawn failure")
finally:
    os.dup2(saved, 0, inheritable=inheritable)
    os.close(saved)
    # Clean up the intentionally reproduced leak on the old implementation.
    for pid in spawned:
        try:
            if os.waitpid(pid, os.WNOHANG)[0] == 0:
                os.killpg(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
        except ChildProcessError:
            pass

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

# Verify result preflight separately from the child, and exact default JSON
# wire format including spaces and escaped Unicode. The encoder must not be
# entered for results whose lower bound already exceeds the cap.
import io, json
from scientia_x._result_packet import result_packet
for payload in ("x"*100000, {"x"*100000: 1}, chr(0x1f600)*10000,
                [None]*100000, 10**10000):
    with patch.object(json.JSONEncoder, "iterencode", side_effect=AssertionError("oversized result encoded")):
        assert result_packet(payload, 65536 if isinstance(payload, str) else 100) == b'R'
shared = [1, "same"]
for payload in (None, True, False, 0, -13, -1.25, "", [], {},
                {None: 2, False: 3, 5: "x", 1.25: None},
                [shared, shared], chr(0x1f600)*4096, chr(0xd800)*8193,
                {chr(0x1f600)*4096: ["value"]}, ["a", {"b": [1, 2]}], "a"*8193):
    expected = b'=' + json.dumps(payload, allow_nan=False).encode('utf-8')
    assert result_packet(payload, len(expected)) == expected
    assert result_packet(payload, len(expected)-1) == b'R'
cycle = []
cycle.append(cycle)
for invalid in (cycle, float("nan"), {(): 1}):
    try:
        result_packet(invalid, 65536)
    except (ValueError, TypeError):
        pass
    else:
        raise AssertionError("invalid result accepted")

# Verify exact bytes and inclusive byte-limit semantics independently of spawn.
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

# Deadline checks must fire during traversal and after encoding.
for tick in (2, 5):
    checks = iter([0.0]*tick + [2.0]*1000)
    with patch.object(transport.time, "monotonic", side_effect=lambda: next(checks)):
        try:
            transport._write_request(["x"]*512, io.BytesIO(), 1.0)
        except IsolationError as exc:
            assert exc.status == "TIME_LIMIT"
        else:
            raise AssertionError("expired encoding accepted")

# Accepted large scalar values AND object keys must not be encoded as one
# full-size temporary string. Verify exact wire bytes and bounded writes.
class RecordingOutput(io.BytesIO):
    def write(self, data):
        assert len(data) <= 65536 + 8192*12, len(data)
        return super().write(data)

for payload in (chr(0x1f600)*100000, {chr(0x1f600)*100000: 1},
                {"large": "a"*1000000}):
    expected = json.dumps(payload, allow_nan=False, separators=(",", ":")).encode("utf-8")
    output = RecordingOutput()
    transport._write_request(payload, output, time.monotonic()+5)
    assert output.read() == expected

# Bound integer conversion even if the global interpreter protection is off.
if hasattr(sys, "set_int_max_str_digits"):
    previous = sys.get_int_max_str_digits()
    try:
        sys.set_int_max_str_digits(0)
        for payload in (10**4300, {10**4300: 1}):
            reject(payload, "RESOURCE_LIMIT")
        output = io.BytesIO()
        transport._write_request(10**4299, output, time.monotonic()+2)
        assert output.read() == str(10**4299).encode("ascii")
    finally:
        sys.set_int_max_str_digits(previous)

# Structured inputs are already frozen; do not make a second recursive copy.
from types import MappingProxyType
frozen = MappingProxyType({"rows": (MappingProxyType({"x": 1}),
                                    MappingProxyType({"x": 2}))})
expected = b'{"rows":[{"x":1},{"x":2}]}'
output = io.BytesIO()
transport._write_request(frozen, output, time.monotonic()+2, normalize_mappings=True)
assert output.read() == expected
with patch.object(transport, "MAX_REQUEST", len(expected)-1):
    reject(frozen, "RESOURCE_LIMIT", normalize_mappings=True)
# Do not silently coerce keys (and thereby collapse distinct observations).
for bad in ({1: "number", "1": "string"}, {(1, 2): "tuple"}):
    with patch("os.posix_spawn", side_effect=AssertionError("invalid mapping spawn")):
        reject(bad, "INVALID_EVIDENCE", normalize_mappings=True)
# Retain the previous str(key) convention for unambiguous scalar keys.
assert call({1: "number", None: True, False: 7}, normalize_mappings=True)["data"] == {"1":"number", "None":True, "False":7}
# An actual child must see the same data after encoding a frozen view.
assert call(frozen, normalize_mappings=True)["data"] == {"rows": [{"x":1}, {"x":2}]}

# Parent files explicitly marked inheritable must not reach the dispatcher.
# Test identity, not fd number, which can be reused inside the worker.
import tempfile
with tempfile.TemporaryFile() as private:
    info = os.fstat(private.fileno())
    os.set_inheritable(private.fileno(), True)
    query = {"check_inherited_file": [info.st_dev, info.st_ino]}
    assert call(query) == {"inherited_file": False}, "parent fd leaked"
    # Exercise the entry-level fallback on runtimes without spawn closefrom.
    with patch.object(transport.os, "POSIX_SPAWN_CLOSEFROM", None, create=True):
        assert call(query) == {"inherited_file": False}, "fallback fd leaked"
    assert os.get_inheritable(private.fileno())
    assert os.fstat(private.fileno()).st_ino == info.st_ino

# The worker must not receive arbitrary parent environment values, including
# values that affect the loader before Python starts. Use synthetic markers.
markers = {"SCIENTIA_TEST_PRIVATE": "synthetic-not-a-secret",
           "AWS_SESSION_TOKEN": "synthetic-token",
           "PYTHONPATH": "/nonexistent-scientia-fixture",
           "HOME": "/nonexistent-scientia-home",
           "PATH": "/nonexistent-scientia-path"}
with patch.dict(os.environ, markers):
    seen = call("environment")
    assert all(name not in seen for name in markers), "parent environment leaked"
    assert seen["OPENBLAS_NUM_THREADS"] == "1"
    assert seen["OMP_NUM_THREADS"] == "1"
    assert seen["LC_ALL"] == "C.UTF-8"
    assert all(os.environ[name] == value for name, value in markers.items())

# POSIX spawn dup2 actions must not alias each other's sources when an
# embedding application has closed any combination of standard descriptors.
# Retain copies above fd 2 and restore the host even on regression failure.
import errno
from itertools import combinations
for count in (1, 2, 3):
    for closed in combinations(range(3), count):
        saved = [(fd, os.dup(fd), os.get_inheritable(fd)) for fd in closed]
        try:
            for fd in closed:
                os.close(fd)
            result = call({"closed_stdio": list(closed)})
            assert result["data"] == {"closed_stdio": list(closed)}, closed
            with patch.object(transport.os, "POSIX_SPAWN_CLOSEFROM", None, create=True):
                result = call({"closed_stdio": list(closed)})
                assert result["data"] == {"closed_stdio": list(closed)}, closed
            for fd in closed:
                try:
                    os.fstat(fd)
                except OSError as exc:
                    assert exc.errno == errno.EBADF, exc
                else:
                    raise AssertionError(("parent descriptor reopened", fd))
        finally:
            for fd, duplicate, inheritable in saved:
                os.dup2(duplicate, fd, inheritable=inheritable)
                os.close(duplicate)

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
        reject("large_key", "RESULT_LIMIT")
        reject("large_unicode", "RESULT_LIMIT")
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
            for name in ("_structured_transport.py", "_structured_entry.py", "_result_packet.py", "_compute_seal.py"):
                shutil.copyfile(SOURCE / name, package / name)
            (package / "__init__.py").write_text("")
            (package / "api.py").write_text(DISPATCH)
            (package / "isolation.py").write_text(
                "class IsolationError(RuntimeError):\n"
                "    def __init__(self,status,reason=None):\n"
                "        self.status,self.reason=status,reason\n"
                "        super().__init__(status)\n")
            subprocess.run([sys.executable, "-I", "-S", "-c", CHECK, tmp],
                           check=True, timeout=60)


    def test_site_hooks_run_after_limits_and_descriptor_cleanup(self):
        import venv
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            environment = root / "venv"
            venv.EnvBuilder(with_pip=False).create(environment)
            python = environment / "bin" / "python"
            sites = environment / "lib" / (f"python{sys.version_info.major}.{sys.version_info.minor}") / "site-packages"
            marker = root / "startup.json"
            private = root / "private"
            private.write_text("synthetic fixture")
            info = private.stat()
            (sites / "startup_probe.py").write_text(f"""
import json, os, resource
from pathlib import Path
seen = False
for name in os.listdir('/proc/self/fd'):
    try:
        info = os.fstat(int(name))
    except OSError:
        continue
    if (info.st_dev, info.st_ino) == {(info.st_dev, info.st_ino)!r}:
        seen = True
Path({str(marker)!r}).write_text(json.dumps({{
    'core': resource.getrlimit(resource.RLIMIT_CORE),
    'cpu': resource.getrlimit(resource.RLIMIT_CPU),
    'memory': resource.getrlimit(resource.RLIMIT_AS),
    'inherited': seen,
}}))
""")
            (sites / "startup_probe.pth").write_text("import startup_probe\n")
            package = root / "scientia_x"
            package.mkdir()
            for name in ("_structured_transport.py", "_structured_entry.py", "_result_packet.py", "_compute_seal.py"):
                shutil.copyfile(SOURCE / name, package / name)
            (package / "__init__.py").write_text("")
            (package / "api.py").write_text(DISPATCH)
            (package / "isolation.py").write_text(
                "class IsolationError(RuntimeError):\n"
                "    def __init__(self,status,reason=None):\n"
                "        self.status,self.reason=status,reason\n"
                "        super().__init__(status)\n")
            code = r'''
import json, os, resource, sys, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
from scientia_x import _structured_transport as t
from scientia_x.isolation import IsolationError
marker, private = map(Path, sys.argv[3:5])
request = dict(schema='scientia-structured-worker-v1', operation='verify', data=42)
cap = 256*1024**2
with (private.open('rb') as fd, patch.object(t.sys, 'executable', sys.argv[2]),
      patch.object(t.os, 'POSIX_SPAWN_CLOSEFROM', None, create=True)):
    os.set_inheritable(fd.fileno(), True)
    opts = dict(deadline=time.monotonic()+10, cpu_seconds=2, output_bytes=65536, metrics={})
    result = t.run_request(request, memory_bytes=cap, **opts)
    assert result['data'] == 42
    observed = json.loads(marker.read_text())
    assert observed == {'core': [0, 0], 'cpu': [2, 3], 'memory': [cap, cap], 'inherited': False}, observed
    assert os.get_inheritable(fd.fileno())
    marker.unlink()
    try:
        t.run_request(request, memory_bytes=1, **opts)
    except IsolationError as exc:
        assert exc.status == 'MEMORY_LIMIT', exc.status
    else:
        raise AssertionError('impossible memory cap accepted')
    assert not marker.exists(), 'startup hook ran before memory rejection'
'''
            subprocess.run([sys.executable, "-I", "-S", "-c", code, tmp,
                            str(python), str(marker), str(private)], check=True, timeout=30)


    def test_seal_resets_descriptors_rebound_by_trusted_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            package = root / "scientia_x"
            package.mkdir()
            for name in ("_structured_transport.py", "_structured_entry.py", "_result_packet.py", "_compute_seal.py"):
                shutil.copyfile(SOURCE / name, package / name)
            (package / "__init__.py").write_text("")
            private = root / "synthetic_input"
            output = root / "synthetic_output"
            private.write_bytes(b"not part of the request")
            output.write_bytes(b"unchanged")
            (package / "api.py").write_text(DISPATCH + f"""
for path, targets, flags in (({str(private)!r}, (0,), os.O_RDONLY),
                            ({str(output)!r}, (1, 2), os.O_WRONLY | os.O_APPEND)):
    fd = os.open(path, flags)
    for target in targets:
        os.dup2(fd, target)
    os.close(fd)
""")
            (package / "isolation.py").write_text(
                "class IsolationError(RuntimeError):\n"
                "    def __init__(self,status,reason=None):\n"
                "        self.status,self.reason=status,reason\n"
                "        super().__init__(status)\n")
            code = r'''
import sys, time
sys.path.insert(0, sys.argv[1])
from scientia_x._structured_transport import run_request
from scientia_x.isolation import IsolationError
request = dict(schema='scientia-structured-worker-v1', operation='verify', data='request_fd')
try:
    result = run_request(request, deadline=time.monotonic()+10, memory_bytes=256*1024**2,
                         cpu_seconds=2, output_bytes=65536, metrics={}, sealed=True)
except IsolationError as exc:
    import os
    if exc.status != 'POLICY_UNAVAILABLE' or os.environ.get('SCIENTIA_REQUIRE_SEAL') == '1':
        raise
else:
    assert result is True, result
'''
            subprocess.run([sys.executable, "-I", "-S", "-c", code, tmp], check=True, timeout=20)
            assert output.read_bytes() == b"unchanged"


if __name__ == "__main__":
    unittest.main()
