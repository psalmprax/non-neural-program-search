"""Real native-thread and fail-closed controls for the legacy worker."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import pytest

pytestmark = pytest.mark.fork_worker

ROOT = Path(__file__).resolve().parents[1] / 'src' / 'scientia_x'
NATIVE = r'''
#include <pthread.h>
static pthread_t worker;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static void *hold(void *unused) {
    (void)unused;
    pthread_mutex_lock(&lock);
    pthread_mutex_unlock(&lock);
    return 0;
}
int start(void) {
    int rc = pthread_mutex_lock(&lock);
    if (rc) return rc;
    rc = pthread_create(&worker, 0, hold, 0);
    if (rc) pthread_mutex_unlock(&lock);
    return rc;
}
int stop(void) {
    int rc = pthread_mutex_unlock(&lock);
    return rc ? rc : pthread_join(worker, 0);
}
'''
BOOT = '''
import importlib, sys, types
from unittest.mock import patch
p = types.ModuleType('_guard_fixture')
p.__path__ = [sys.argv[1]]
sys.modules[p.__name__] = p
iso = importlib.import_module('_guard_fixture.isolation')
guard = importlib.import_module('_guard_fixture._fork_guard')

def rejected():
    with patch.object(iso.os, 'fork', side_effect=AssertionError('fork called')):
        try:
            iso.run_isolated(lambda: 42, timeout=2)
        except iso.IsolationError as exc:
            assert exc.status == 'UNSUPPORTED', exc.status
            assert str(exc) == 'UNSUPPORTED' and exc.reason, (str(exc), exc.reason)
            return exc
        else:
            raise AssertionError('unsafe execution accepted')
'''


@unittest.skipUnless(sys.platform == 'linux', 'Linux worker')
class ForkGuardTests(unittest.TestCase):
    def child(self, code, *args):
        # Avoid site packages/native thread pools so baseline is controlled.
        subprocess.run([sys.executable, '-I', '-S', '-c', BOOT + code,
                        str(ROOT), *args], check=True, timeout=20)

    def test_native_thread_rejected_before_fork(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = Path(tmp) / 'worker.c'
            so = Path(tmp) / 'worker.so'
            c.write_text(NATIVE)
            subprocess.run(['gcc', '-shared', '-fPIC', '-pthread', str(c),
                            '-o', str(so)], check=True, timeout=20)
            self.child('''
import ctypes, os, threading
lib = ctypes.CDLL(sys.argv[2])
assert guard.single_native_task()
assert lib.start() == 0
try:
    assert threading.active_count() == 1
    assert len(os.listdir('/proc/self/task')) >= 2
    assert not guard.single_native_task()
    reason = rejected().reason
    assert 'native threads' in reason and 'OMP_NUM_THREADS=1' in reason, reason
finally:
    assert lib.stop() == 0
# Linux task teardown may briefly lag pthread_join; bound the wait.
import time
deadline = time.monotonic() + 2
while not guard.single_native_task() and time.monotonic() < deadline:
    time.sleep(.01)
assert guard.single_native_task()
assert iso.run_isolated(lambda: 42, timeout=2) == 42
''', str(so))

    def test_unavailable_or_inconsistent_task_inventory_rejected(self):
        self.child('''
with patch.object(guard.os, 'listdir', side_effect=PermissionError('proc denied')):
    assert not guard.single_native_task()
    assert '/proc/self/task' in rejected().reason
for tasks, expected in (([], '/proc/self/task'), (['not-a-task'], '/proc/self/task'),
                        (['1', '2'], '2 native threads')):
    with patch.object(guard.os, 'listdir', return_value=tasks):
        assert not guard.single_native_task()
        assert expected in rejected().reason, tasks
''')

    def test_existing_python_thread_rejection(self):
        self.child('''
import threading
stop = threading.Event()
t = threading.Thread(target=stop.wait)
t.start()
try:
    assert '2 Python threads' in rejected().reason
finally:
    stop.set()
    t.join()
''')


    def test_explicit_child_reapers_rejected_before_fork(self):
        self.child('''
import signal
original = signal.getsignal(signal.SIGCHLD)
try:
    for handler in (signal.SIG_IGN, lambda *_: None):
        signal.signal(signal.SIGCHLD, handler)
        assert 'SIGCHLD' in rejected().reason
finally:
    signal.signal(signal.SIGCHLD, original)
assert iso.run_isolated(lambda: 42, timeout=2) == 42
''')


    def test_core_dump_limit_without_cpu_budget(self):
        self.child('''
import resource
soft, hard = resource.getrlimit(resource.RLIMIT_CORE)
if hard != 0:
    resource.setrlimit(resource.RLIMIT_CORE, (1, hard))
before = resource.getrlimit(resource.RLIMIT_CORE)
for options in ({}, {'cpu_seconds': 1}):
    result = iso.run_isolated(lambda: resource.getrlimit(resource.RLIMIT_CORE),
                              timeout=2, **options)
    assert result == [0, 0], result
    assert resource.getrlimit(resource.RLIMIT_CORE) == before
''')


    def test_inherited_cpu_soft_limit_without_explicit_budget(self):
        self.child('''
import resource, signal
original_cpu = resource.getrlimit(resource.RLIMIT_CPU)
original_handler = signal.getsignal(signal.SIGXCPU)
original_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGXCPU})
def cpu_signal():
    return [signal.getsignal(signal.SIGXCPU) == signal.SIG_DFL,
            signal.SIGXCPU in signal.pthread_sigmask(signal.SIG_BLOCK, set())]
def busy():
    while True:
        pass
try:
    signal.signal(signal.SIGXCPU, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_CPU, (1, original_cpu[1]))
    assert iso.run_isolated(cpu_signal, timeout=5) == [True, False]
    metrics = {}
    try:
        iso.run_isolated(busy, timeout=10, metrics=metrics)
    except iso.IsolationError as exc:
        assert exc.status == 'CPU_LIMIT', exc.status
    else:
        raise AssertionError('inherited CPU limit ignored')
    assert metrics['cpu_us'] >= 500000
    assert resource.getrlimit(resource.RLIMIT_CPU) == (1, original_cpu[1])
    assert signal.getsignal(signal.SIGXCPU) == signal.SIG_IGN
    assert signal.SIGXCPU in signal.pthread_sigmask(signal.SIG_BLOCK, set())
finally:
    resource.setrlimit(resource.RLIMIT_CPU, original_cpu)
    signal.signal(signal.SIGXCPU, original_handler)
    signal.pthread_sigmask(signal.SIG_SETMASK, original_mask)
''')


    def test_result_preflight_before_legacy_encoding(self):
        self.child('''
import json
from unittest.mock import patch
# The legacy callback is trusted, but its result may exceed the packet cap.
# For these values, entering the full encoder is itself a regression.
for value in ("x"*100000, {"x"*100000: 1}, chr(0x1f600)*10000,
              [None]*100000, 10**10000):
    with patch.object(json.JSONEncoder, "iterencode", side_effect=AssertionError("oversized result encoded")):
        try:
            iso.run_isolated(lambda: value, timeout=5, output_bytes=100)
        except iso.IsolationError as exc:
            assert exc.status == "RESULT_LIMIT", exc.status
        else:
            raise AssertionError("oversized result accepted")
for value in (None, True, 0, -13, -1.25, "", [], {},
              {None: 2, False: 3, 5: "x", 1.25: None},
              chr(0x1f600)*4096, chr(0xd800)*8193, ["a", {"b": [1, 2]}]):
    wire = json.dumps(value, allow_nan=False).encode("utf-8")
    cap = len(wire) + 1
    assert iso.run_isolated(lambda: value, timeout=5, output_bytes=cap) == json.loads(wire)
    try:
        iso.run_isolated(lambda: value, timeout=5, output_bytes=cap-1)
    except iso.IsolationError as exc:
        assert exc.status == "RESULT_LIMIT", exc.status
    else:
        raise AssertionError("over-cap result accepted")
''')


    def test_effective_address_space_before_dispatch(self):
        self.child('''
import mmap, os, resource
entry = importlib.import_module('_guard_fixture._structured_entry')
original = resource.getrlimit(resource.RLIMIT_AS)
# Existing mappings can exceed a newly lowered Linux RLIMIT_AS. Exercise
# both entry paths inside real children; fresh exec itself resets mappings.
for worker in ('legacy', 'fresh'):
    for explicit in (False, True):
        pid = os.fork()
        if pid == 0:
            mapping = mmap.mmap(-1, 64*1024**2)
            with open('/proc/self/statm', 'rb') as stat:
                current = int(stat.read().split()[0])*os.sysconf('SC_PAGE_SIZE')
            cap = current - os.sysconf('SC_PAGE_SIZE')
            requested = current + 16*1024**2 if explicit else None
            try:
                resource.setrlimit(resource.RLIMIT_AS, (cap, original[1]))
                if worker == 'legacy':
                    def forbidden():
                        os._exit(74)
                    packet = iso._execute(forbidden, (), {}, requested, None, 100)
                    os._exit(71 if packet == b'M' else 73)
                entry.limits(requested or 0, 0)
                os._exit(74)
            except MemoryError:
                os._exit(71)
            except BaseException:
                os._exit(72)
        status = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        assert status == 71, (worker, explicit, status)
        assert resource.getrlimit(resource.RLIMIT_AS) == original
''')

    def test_legacy_deadline_expired_during_native_inventory(self):
        self.child('''
with (patch.object(iso.time, 'monotonic', side_effect=[10, 12]),
      patch.object(iso, 'single_native_task', return_value=True),
      patch.object(iso.os, 'fork', side_effect=AssertionError('expired worker forked'))):
    try:
        iso.run_isolated(lambda: 42, timeout=1)
    except iso.IsolationError as exc:
        assert exc.status == 'TIME_LIMIT', exc.status
    else:
        raise AssertionError('expired request accepted')
''')


if __name__ == '__main__':
    unittest.main()
