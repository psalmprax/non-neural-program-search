"""Linux wall-clock and address-space limits for trusted, possibly slow code.

Fork preserves local callbacks. Only a bounded JSON value crosses back.
The worker inherits the caller's permissions, so use trusted callables.
"""

from __future__ import annotations

import json
import os
import signal
import socket
import sys
import threading
import time
from contextlib import suppress

_MAX_PACKET = 64 * 1024
_ERRORS = {b"M": "MEMORY_LIMIT", b"R": "RESULT_LIMIT"}


class IsolationError(RuntimeError):
    def __init__(self, status: str):
        self.status = status
        super().__init__(status)


def _execute(fn, args, kwargs, memory_bytes):
    os.setsid()
    if memory_bytes is not None:
        import resource

        with open("/proc/self/statm", "rb") as stat:
            current = int(stat.read().split()[0]) * os.sysconf("SC_PAGE_SIZE")
        if current > memory_bytes:
            return b"M"
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        limit = min(v for v in (memory_bytes, soft, hard) if v != resource.RLIM_INFINITY)
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))

    result = fn(*args, **kwargs)
    packet = bytearray(b"=")
    for chunk in json.JSONEncoder(allow_nan=False).iterencode(result):
        data = chunk.encode("utf-8")
        if len(data) + len(packet) > _MAX_PACKET:
            return b"R"
        packet.extend(data)
    return packet


def _worker(channel, fn, args, kwargs, memory_bytes):
    try:
        try:
            packet = _execute(fn, args, kwargs, memory_bytes)
        except MemoryError:
            packet = b"M"
        except BaseException:
            packet = b"E"
        channel.send(packet)
    finally:
        os._exit(0)


def run_isolated(fn, *args, timeout: float, memory_bytes: int | None = None, **kwargs):
    """Run a trusted callback in a disposable process from single-threaded Linux.

    timeout is in seconds. memory_bytes caps total virtual memory per process,
    including inherited mappings. The result must fit a 64 KiB JSON packet.
    Return string-keyed mappings and lists, or scalars. Tuples become lists.
    Side effects on Python objects remain private to the worker.
    """
    if type(timeout) not in (int, float) or not 0 < timeout <= threading.TIMEOUT_MAX:
        raise ValueError("timeout must be positive and within the platform's time range")
    if memory_bytes is not None and (type(memory_bytes) is not int or not 0 < memory_bytes < 2**63):
        raise ValueError("memory_bytes must be a positive signed 64-bit integer")
    if (sys.platform != "linux" or threading.active_count() != 1
            or signal.getsignal(signal.SIGCHLD) == signal.SIG_IGN):
        raise IsolationError("UNSUPPORTED")

    deadline = time.monotonic() + timeout
    try:
        rx, tx = socket.socketpair(type=socket.SOCK_SEQPACKET)
    except OSError as exc:
        raise IsolationError("WORKER_ERROR") from exc
    with rx, tx:
        try:
            pid = os.fork()
        except OSError as exc:
            raise IsolationError("WORKER_ERROR") from exc
        if not pid:
            rx.close()
            _worker(tx, fn, args, kwargs, memory_bytes)
        try:
            tx.close()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            rx.settimeout(remaining)
            packet = rx.recv(_MAX_PACKET + 1)
            if time.monotonic() >= deadline:
                raise TimeoutError
        except TimeoutError:
            raise IsolationError("TIME_LIMIT") from None
        except OSError as exc:
            raise IsolationError("WORKER_ERROR") from exc
        finally:
            # Stop the leader even if startup timed out before setsid. Reap
            # only after group cleanup to prevent PID reuse during shutdown.
            with suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
            with suppress(ProcessLookupError):
                os.killpg(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
    if packet[:1] != b"=" or len(packet) > _MAX_PACKET:
        raise IsolationError(_ERRORS.get(packet, "WORKER_ERROR"))
    try:
        return json.loads(packet[1:])
    except (ValueError, RecursionError) as exc:
        raise IsolationError("WORKER_ERROR") from exc
