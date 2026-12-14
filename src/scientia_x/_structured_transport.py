"""Bounded JSON transport to a fixed fresh-interpreter worker on Linux.

No Python callbacks or pickle cross the boundary. The installed worker is
trusted code; this is not filesystem/network sandboxing.
"""
import json
import os
from pathlib import Path
import signal
import socket
import sys
import tempfile
import time
from contextlib import suppress

from .isolation import IsolationError

MAX_REQUEST = 16 * 1024**2
ENTRY = Path(__file__).resolve().with_name('_structured_entry.py')


def run_request(request, *, deadline, memory_bytes, cpu_seconds, output_bytes, metrics):
    if sys.platform != 'linux' or not hasattr(os, 'posix_spawn'):
        raise IsolationError('UNSUPPORTED')
    # Cleanup and wait4 accounting require exclusive ownership of the child.
    # Reject explicit handlers (including SIG_IGN) before spawning; a custom
    # reaper could otherwise release the PID before killpg/wait4. Callers must
    # also avoid concurrent waitpid(-1, ...) and signal-disposition changes.
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise IsolationError('UNSUPPORTED')
    try:
        raw = json.dumps(request, allow_nan=False, separators=(',', ':')).encode('utf-8')
    except (TypeError, ValueError, RecursionError) as exc:
        raise IsolationError('INVALID_EVIDENCE') from exc
    if len(raw) > MAX_REQUEST:
        raise IsolationError('RESOURCE_LIMIT')
    if time.monotonic() >= deadline:
        raise IsolationError('TIME_LIMIT')

    # A finite regular-file input avoids pipe deadlock. The worker's result
    # is a single bounded datagram; never accumulate unbounded stdout.
    with tempfile.TemporaryFile() as inp, open(os.devnull, 'wb') as err:
        inp.write(raw)
        inp.seek(0)
        rx, tx = socket.socketpair(type=socket.SOCK_SEQPACKET)
        with rx, tx:
            actions = [
                (os.POSIX_SPAWN_DUP2, inp.fileno(), 0),
                (os.POSIX_SPAWN_DUP2, tx.fileno(), 1),
                (os.POSIX_SPAWN_DUP2, err.fileno(), 2),
            ]
            env = dict(os.environ)
            for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
                         'NUMEXPR_NUM_THREADS', 'NUMEXPR_MAX_THREADS', 'BLIS_NUM_THREADS',
                         'VECLIB_MAXIMUM_THREADS'):
                env[name] = '1'
            argv = [sys.executable, '-I', str(ENTRY),
                    str(memory_bytes or 0), str(cpu_seconds or 0), str(output_bytes)]
            try:
                pid = os.posix_spawn(sys.executable, argv, env, file_actions=actions, setsid=True)
            except (OSError, NotImplementedError, TypeError) as exc:
                raise IsolationError('UNSUPPORTED') from exc
            packet = b''
            try:
                tx.close()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                rx.settimeout(remaining)
                packet = rx.recv(output_bytes + 1)
                if time.monotonic() >= deadline:
                    raise TimeoutError
            except TimeoutError:
                raise IsolationError('TIME_LIMIT') from None
            except OSError as exc:
                raise IsolationError('WORKER_ERROR') from exc
            finally:
                # The child is session leader before interpreter startup.
                # Kill remaining group members before releasing the leader PID.
                with suppress(ProcessLookupError):
                    os.killpg(pid, signal.SIGKILL)
                with suppress(ProcessLookupError):
                    os.kill(pid, signal.SIGKILL)
                _, status, usage = os.wait4(pid, 0)
                metrics.update(cpu_us=round((usage.ru_utime + usage.ru_stime) * 1_000_000),
                               peak_kib=usage.ru_maxrss)
            if os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGXCPU:
                raise IsolationError('CPU_LIMIT')
            if packet[:1] != b'=' or len(packet) > output_bytes:
                raise IsolationError({b'M': 'MEMORY_LIMIT', b'R': 'RESULT_LIMIT',
                                      b'I': 'INVALID_EVIDENCE'}.get(packet, 'WORKER_ERROR'))
            try:
                return json.loads(packet[1:])
            except (ValueError, RecursionError) as exc:
                raise IsolationError('WORKER_ERROR') from exc
