"""Bounded JSON transport to a fixed fresh-interpreter worker on Linux.

No Python callbacks or pickle cross the boundary. The installed worker is
trusted code; this is not filesystem/network sandboxing.
"""
import json
import math
import os
from pathlib import Path
import signal
import socket
import sys
import tempfile
import time
from contextlib import ExitStack, suppress
from types import MappingProxyType

from .isolation import IsolationError

MAX_REQUEST = 16 * 1024**2
ENTRY = Path(__file__).resolve().with_name('_structured_entry.py')


def _write_request(request, inp, deadline, *, normalize_mappings=False):
    """Stream stable JSON data with bounded string chunks and a wire cap.

    In normalized mode, frozen mappings can be streamed without recursively
    copying them. Built-in scalar keys use the prior str(key) convention,
    but ambiguous normalized keys and unsupported key types are rejected.
    This is not a hard bound on total parent memory.
    Integer conversion is limited to 4300 decimal digits, even when the
    interpreter's own decimal conversion protection is disabled.
    """
    encode_string = json.encoder.encode_basestring_ascii
    buffer = bytearray()
    written = steps = 0
    active = set()

    def tick():
        nonlocal steps
        steps += 1
        if steps % 128 == 0 and time.monotonic() >= deadline:
            raise IsolationError('TIME_LIMIT')

    def emit(chunk):
        nonlocal written
        written += len(chunk)
        if written > MAX_REQUEST:
            raise IsolationError('RESOURCE_LIMIT')
        buffer.extend(chunk)
        if len(buffer) >= 65536:
            inp.write(buffer)
            buffer.clear()

    def string(value):
        if len(value) + 2 > MAX_REQUEST - written:
            raise IsolationError('RESOURCE_LIMIT')
        if len(value) <= 8192:
            emit(encode_string(value).encode('ascii'))
            return
        emit(b'"')
        for start in range(0, len(value), 8192):
            tick()
            emit(encode_string(value[start:start+8192])[1:-1].encode('ascii'))
        emit(b'"')

    def number(value):
        if isinstance(value, int):
            if int.bit_length(value) > 14285:
                raise IsolationError('RESOURCE_LIMIT')
            result = int.__repr__(value)
            if len(result.lstrip('-')) > 4300:
                raise IsolationError('RESOURCE_LIMIT')
            return result
        result = float.__repr__(value)
        if result in ('nan', 'inf', '-inf'):
            raise ValueError('nonfinite number')
        return result

    def key_string(key):
        if isinstance(key, str):
            string(key)
        elif key is True:
            emit(b'"true"')
        elif key is False:
            emit(b'"false"')
        elif key is None:
            emit(b'"null"')
        elif isinstance(key, (int, float)):
            string(number(key))
        else:
            raise TypeError('invalid JSON key')

    def encode(value):
        tick()
        if isinstance(value, str):
            string(value)
        elif value is True:
            emit(b'true')
        elif value is False:
            emit(b'false')
        elif value is None:
            emit(b'null')
        elif isinstance(value, (int, float)):
            emit(number(value).encode('ascii'))
        elif isinstance(value, (list, tuple, dict)) or (
                normalize_mappings and type(value) is MappingProxyType):
            ident = id(value)
            if ident in active:
                raise ValueError('circular reference')
            if 2 + max(0, len(value)-1) > MAX_REQUEST - written:
                raise IsolationError('RESOURCE_LIMIT')
            active.add(ident)
            try:
                if isinstance(value, dict) or type(value) is MappingProxyType:
                    emit(b'{')
                    converted = set() if normalize_mappings else None
                    for i, (key, item) in enumerate(value.items()):
                        if i:
                            emit(b',')
                        if normalize_mappings and type(key) is not str:
                            if type(key) is int:
                                normalized = number(key)
                            elif key is None or type(key) in (bool, float):
                                normalized = str(key)
                            else:
                                raise ValueError('unsupported structured mapping key')
                            if normalized in value or normalized in converted:
                                raise ValueError('ambiguous structured mapping key')
                            converted.add(normalized)
                            key = normalized
                        key_string(key)
                        emit(b':')
                        encode(item)
                    emit(b'}')
                else:
                    emit(b'[')
                    for i, item in enumerate(value):
                        if i:
                            emit(b',')
                        encode(item)
                    emit(b']')
            finally:
                active.remove(ident)
        else:
            raise TypeError('invalid JSON value')

    try:
        if time.monotonic() >= deadline:
            raise IsolationError('TIME_LIMIT')
        encode(request)
        inp.write(buffer)
        inp.seek(0)
        if time.monotonic() >= deadline:
            raise IsolationError('TIME_LIMIT')
    except (TypeError, ValueError, RecursionError) as exc:
        raise IsolationError('INVALID_EVIDENCE') from exc
    except MemoryError as exc:
        raise IsolationError('MEMORY_LIMIT') from exc
    except OSError as exc:
        raise IsolationError('WORKER_ERROR') from exc


def run_request(request, *, deadline, memory_bytes, cpu_seconds, output_bytes, metrics,
                normalize_mappings=False, sealed=False):
    if sys.platform != 'linux' or not hasattr(os, 'posix_spawn'):
        raise IsolationError('UNSUPPORTED', 'The fresh-interpreter worker needs Linux with os.posix_spawn.')
    # Validate the parent receive allocation and the worker argv before any
    # resources are opened. The entry validates the same protocol limits.
    if (type(output_bytes) is not int or not 1 <= output_bytes <= 65536
            or (memory_bytes is not None and (type(memory_bytes) is not int
                or not 0 <= memory_bytes < 2**63))
            or (cpu_seconds is not None and (type(cpu_seconds) is not int
                or not 0 <= cpu_seconds < 2**31))
            or type(deadline) not in (int, float)
            or not -1e15 <= deadline <= 1e15 or not math.isfinite(deadline)
            or deadline - time.monotonic() > 2**31-1
            or type(sealed) is not bool
            or type(normalize_mappings) is not bool
            or not isinstance(metrics, dict)):
        raise IsolationError('INVALID_EVIDENCE')
    # Cleanup and wait4 accounting require exclusive ownership of the child.
    # Reject explicit handlers (including SIG_IGN) before spawning; a custom
    # reaper could otherwise release the PID before killpg/wait4. Callers must
    # also avoid concurrent waitpid(-1, ...) and signal-disposition changes.
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise IsolationError('UNSUPPORTED', 'SIGCHLD has a handler or is ignored; the fresh-interpreter '
                                            'worker reaps its own child. Restore signal.SIG_DFL first.')
    import fcntl  # Linux-only; keep module import portable.

    # A finite regular-file input avoids pipe deadlock. The worker's result
    # is a single bounded datagram; never accumulate unbounded stdout.
    if time.monotonic() >= deadline:
        raise IsolationError('TIME_LIMIT')
    with ExitStack() as channels:
        try:
            inp = channels.enter_context(tempfile.TemporaryFile())
            err = channels.enter_context(open(os.devnull, 'wb'))
            _write_request(request, inp, deadline, normalize_mappings=normalize_mappings)
            rx, tx = socket.socketpair(type=socket.SOCK_SEQPACKET)
        except OSError as exc:
            raise IsolationError('WORKER_ERROR') from exc
        with rx, tx:
            # Start from an explicit environment, not a blacklist of known
            # secrets. Loader, Python and native-library configuration from
            # the parent must not be inherited. No filesystem/network sandbox.
            env = {'LC_ALL': 'C.UTF-8'}
            for name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
                         'NUMEXPR_NUM_THREADS', 'NUMEXPR_MAX_THREADS', 'BLIS_NUM_THREADS',
                         'VECLIB_MAXIMUM_THREADS'):
                env[name] = '1'
            # Defer installed site hooks until after entry-level resource limits
            # and descriptor cleanup; -I alone still executes .pth files.
            argv = [sys.executable, '-I', '-S', str(ENTRY),
                    str(memory_bytes or 0), str(cpu_seconds or 0), str(output_bytes),
                    str(int(sealed))]
            if time.monotonic() >= deadline:
                raise IsolationError('TIME_LIMIT')
            pid = None
            try:
                try:
                    # A host may have closed fd 0, 1 or 2. In that case the
                    # temporary file, socket or devnull can occupy a target of
                    # another dup2 action. Move only such sources above 2 before
                    # building the ordered child actions. Never reopen or change
                    # the parent's original standard descriptors permanently.
                    with ExitStack() as copies:
                        actions = []
                        for source, target in ((inp.fileno(), 0), (tx.fileno(), 1),
                                               (err.fileno(), 2)):
                            if source <= 2:
                                source = fcntl.fcntl(source, fcntl.F_DUPFD_CLOEXEC, 3)
                                copies.callback(os.close, source)
                            actions.append((os.POSIX_SPAWN_DUP2, source, target))
                        # Close inherited descriptors before exec where available.
                        # The entry also closes extras before dispatch.
                        closefrom = getattr(os, 'POSIX_SPAWN_CLOSEFROM', None)
                        if closefrom is not None:
                            actions.append((closefrom, 3))
                        if time.monotonic() >= deadline:
                            raise IsolationError('TIME_LIMIT')
                        pid = os.posix_spawn(sys.executable, argv, env,
                                             file_actions=actions, setsid=True)
                except (OSError, NotImplementedError, TypeError) as exc:
                    raise IsolationError('WORKER_ERROR' if pid is not None else 'UNSUPPORTED') from exc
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
                if pid is not None:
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
                                      b'I': 'INVALID_EVIDENCE', b'P': 'POLICY_UNAVAILABLE'}.get(packet, 'WORKER_ERROR'))
            try:
                return json.loads(packet[1:])
            except (ValueError, RecursionError) as exc:
                raise IsolationError('WORKER_ERROR') from exc
