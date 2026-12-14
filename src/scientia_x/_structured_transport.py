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


def _write_request(request, inp, deadline):
    """Bound the wire encoding before spawn, without a full JSON allocation.

    Inputs must be stable, already materialized JSON data. This does not
    cap upstream request construction or impose a hard parent memory limit.
    """
    encoder = json.JSONEncoder(allow_nan=False, separators=(',', ':'))
    remaining = MAX_REQUEST
    active = set()
    steps = 0
    encode_string = json.encoder.encode_basestring_ascii

    def charge(n):
        nonlocal remaining, steps
        steps += 1
        if steps % 128 == 0 and time.monotonic() >= deadline:
            raise IsolationError('TIME_LIMIT')
        remaining -= n
        if remaining < 0:
            raise IsolationError('RESOURCE_LIMIT')

    def check(value):
        # A lower bound on wire size; exact escaped string lengths computed
        # in small chunks so a single enormous scalar cannot bypass the cap.
        if isinstance(value, str):
            charge(len(value) + 2)
            # Short scalars have a fixed small worst-case allocation. The
            # actual wire cap is enforced during encoding below. Large
            # strings need an exact escaped-length preflight to avoid an
            # unbounded single encoder chunk.
            if len(value) > 8192:
                for i in range(0, len(value), 8192):
                    part = value[i:i+8192]
                    charge(len(encode_string(part)) - 2 - len(part))
        elif isinstance(value, (list, tuple, dict)):
            ident = id(value)
            if ident in active:
                raise ValueError('circular reference')
            charge(2 + max(0, len(value)-1))
            active.add(ident)
            try:
                if isinstance(value, dict):
                    for key, item in value.items():
                        charge(1)  # colon
                        check(key)
                        check(item)
                else:
                    for item in value:
                        check(item)
            finally:
                active.remove(ident)
        elif isinstance(value, int):
            # log10(2) > 0.3: a conservative decimal-length lower bound.
            charge(max(1, (value.bit_length()-1)*3//10))
        else:
            charge(1)

    try:
        if time.monotonic() >= deadline:
            raise IsolationError('TIME_LIMIT')
        check(request)
        if time.monotonic() >= deadline:
            raise IsolationError('TIME_LIMIT')
        written = 0
        for i, chunk in enumerate(encoder.iterencode(request)):
            if i % 128 == 0 and time.monotonic() >= deadline:
                raise IsolationError('TIME_LIMIT')
            data = chunk.encode('utf-8')
            written += len(data)
            if written > MAX_REQUEST:
                raise IsolationError('RESOURCE_LIMIT')
            inp.write(data)
        inp.seek(0)
        if time.monotonic() >= deadline:
            raise IsolationError('TIME_LIMIT')
    except (TypeError, ValueError, RecursionError) as exc:
        raise IsolationError('INVALID_EVIDENCE') from exc
    except MemoryError as exc:
        raise IsolationError('MEMORY_LIMIT') from exc
    except OSError as exc:
        raise IsolationError('WORKER_ERROR') from exc


def run_request(request, *, deadline, memory_bytes, cpu_seconds, output_bytes, metrics):
    if sys.platform != 'linux' or not hasattr(os, 'posix_spawn'):
        raise IsolationError('UNSUPPORTED')
    # Cleanup and wait4 accounting require exclusive ownership of the child.
    # Reject explicit handlers (including SIG_IGN) before spawning; a custom
    # reaper could otherwise release the PID before killpg/wait4. Callers must
    # also avoid concurrent waitpid(-1, ...) and signal-disposition changes.
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise IsolationError('UNSUPPORTED')
    # A finite regular-file input avoids pipe deadlock. The worker's result
    # is a single bounded datagram; never accumulate unbounded stdout.
    with tempfile.TemporaryFile() as inp, open(os.devnull, 'wb') as err:
        _write_request(request, inp, deadline)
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
            if time.monotonic() >= deadline:
                raise IsolationError('TIME_LIMIT')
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
