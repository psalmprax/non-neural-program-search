"""Linux wall-clock, CPU and address-space limits for trusted, possibly slow code.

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
import warnings
from contextlib import suppress
from ._fork_guard import native_task_count, single_native_task

_MAX_PACKET = 64 * 1024
_ERRORS = {b"M": "MEMORY_LIMIT", b"R": "RESULT_LIMIT"}
_THREAD_HINT = ("Libraries keep such threads alive: numpy's OpenBLAS starts its pool on "
                "import, and OpenMP pools (LightGBM without num_threads=1) and Z3's timer "
                "threads persist after use. Set OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=1 "
                "before Python starts, call the worker before using such libraries, or run "
                "that work in a separate process.")


class IsolationError(RuntimeError):
    """A worker request failed; ``status`` names the outcome.

    ``str(error)`` is the status alone. ``reason``, when present, says why the
    request was refused and what to change.
    """

    def __init__(self, status: str, reason: str | None = None):
        self.status = status
        self.reason = reason
        super().__init__(status)
        if reason and hasattr(self, "add_note"):  # Python 3.11+: shown in tracebacks
            self.add_note(reason)


class IsolationWarning(RuntimeWarning):
    """A request ended as UNSUPPORTED; the message says why and what to change."""


def explain_unsupported(error, stacklevel=2):
    """Warn with the reason when a request ends as UNSUPPORTED.

    Reports carry only the status, so code that turns the error into a report
    status calls this to surface the cause.
    """
    if getattr(error, "status", None) == "UNSUPPORTED" and getattr(error, "reason", None):
        warnings.warn(f"UNSUPPORTED: {error.reason}", IsolationWarning,
                      stacklevel=stacklevel + 1)


def _process_refusal():
    """Why this process cannot fork the legacy worker, or None (checked in order)."""
    if sys.platform != "linux":
        return "The fork-based worker needs Linux."
    threads = threading.active_count()
    if threads != 1:
        return (f"{threads} Python threads are running; the fork-based worker needs "
                "exactly one. Join the other threads first.")
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        return ("SIGCHLD has a handler or is ignored; the fork-based worker reaps its own "
                "child. Restore signal.SIG_DFL first.")
    return None


def _native_refusal():
    count = native_task_count()
    if count is not None and count > 1:
        return (f"The process has {count} native threads; the fork-based worker needs "
                f"exactly one. {_THREAD_HINT}")
    return ("The native thread list (/proc/self/task) could not be read or does not show "
            "the calling thread alone, so a single-threaded process could not be confirmed.")


def _execute(fn, args, kwargs, memory_bytes, cpu_seconds, output_bytes):
    import resource

    os.setsid()
    # Match the structured worker even when no CPU cap is requested.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    # An inherited CPU limit is still effective when the request does not
    # specify a tighter limit. Never inherit a disabled soft-limit signal.
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGXCPU})
    if cpu_seconds is not None:
        soft, hard = resource.getrlimit(resource.RLIMIT_CPU)
        limit = min(v for v in (cpu_seconds, soft, hard) if v != resource.RLIM_INFINITY)
        ceiling = limit + 1 if hard == resource.RLIM_INFINITY else min(hard, limit + 1)
        resource.setrlimit(resource.RLIMIT_CPU, (limit, ceiling))

    # Lowering RLIMIT_AS does not unmap existing memory. Check the effective
    # inherited/requested cap before dispatch, including without a request cap.
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    limit = min((v for v in (memory_bytes or resource.RLIM_INFINITY, soft, hard)
                 if v != resource.RLIM_INFINITY), default=resource.RLIM_INFINITY)
    if limit != resource.RLIM_INFINITY:
        with open("/proc/self/statm", "rb") as stat:
            current = int(stat.read().split()[0]) * os.sysconf("SC_PAGE_SIZE")
        if current > limit:
            return b"M"
        if memory_bytes:
            resource.setrlimit(resource.RLIMIT_AS, (limit, limit))

    # Share the fresh worker's bounded result preflight. Import only in the
    # Linux child, after setting its resource limits; no package startup or
    # entry-point execution is required by this helper.
    from ._result_packet import result_packet

    result = fn(*args, **kwargs)
    return result_packet(result, output_bytes)


def _worker(channel, fn, args, kwargs, memory_bytes, cpu_seconds, output_bytes):
    try:
        try:
            packet = _execute(fn, args, kwargs, memory_bytes, cpu_seconds, output_bytes)
        except MemoryError:
            packet = b"M"
        except BaseException:
            packet = b"E"
        channel.send(packet)
    finally:
        os._exit(0)


def run_isolated(fn, *args, timeout: float, memory_bytes: int | None = None,
                 cpu_seconds: int | None = None, output_bytes: int = _MAX_PACKET,
                 metrics: dict | None = None, **kwargs):
    """Run a trusted callback in a disposable process from single-threaded Linux.

    A native-task snapshot immediately before fork rejects known multithreaded
    or unverifiable states. Callers must also prevent concurrent native thread
    creation; the check cannot close that race. The caller must retain exclusive
    child-reaping ownership and leave SIGCHLD at its default disposition. No
    concurrent global waitpid or signal-disposition changes. No untrusted-code
    sandbox.

    timeout limits wall time. cpu_seconds caps per-process CPU. memory_bytes
    caps virtual memory per process, including inherited mappings. output_bytes
    bounds the JSON packet, including its one-byte prefix. When supplied,
    metrics receives CPU microseconds and peak resident KiB from wait4 even
    when the worker fails.
    Return string-keyed mappings and lists, or scalars. Tuples become lists.
    Side effects on Python objects remain private to the worker.
    """
    if type(timeout) not in (int, float) or not 0 < timeout <= threading.TIMEOUT_MAX:
        raise ValueError("timeout must be positive and within the platform's time range")
    if memory_bytes is not None and (type(memory_bytes) is not int or not 0 < memory_bytes < 2**63):
        raise ValueError("memory_bytes must be a positive signed 64-bit integer")
    if cpu_seconds is not None and (type(cpu_seconds) is not int or not 0 < cpu_seconds < 2**31):
        raise ValueError("cpu_seconds must be a positive signed 32-bit integer")
    if type(output_bytes) is not int or not 0 < output_bytes <= _MAX_PACKET:
        raise ValueError("output_bytes must be between 1 and 65536")
    if metrics is not None and not isinstance(metrics, dict):
        raise ValueError("metrics must be a dictionary")
    refusal = _process_refusal()
    if refusal is not None:
        raise IsolationError("UNSUPPORTED", refusal)

    deadline = time.monotonic() + timeout
    try:
        rx, tx = socket.socketpair(type=socket.SOCK_SEQPACKET)
    except OSError as exc:
        raise IsolationError("WORKER_ERROR") from exc
    with rx, tx:
        if not single_native_task():
            raise IsolationError("UNSUPPORTED", _native_refusal())
        if time.monotonic() >= deadline:
            raise IsolationError("TIME_LIMIT")
        try:
            pid = os.fork()
        except OSError as exc:
            raise IsolationError("WORKER_ERROR") from exc
        if not pid:
            rx.close()
            _worker(tx, fn, args, kwargs, memory_bytes, cpu_seconds, output_bytes)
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
            _, status, usage = os.wait4(pid, 0)
            if metrics is not None:
                metrics.update(cpu_us=round((usage.ru_utime + usage.ru_stime) * 1_000_000),
                               peak_kib=usage.ru_maxrss)
    if os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGXCPU:
        raise IsolationError("CPU_LIMIT")
    if packet[:1] != b"=" or len(packet) > output_bytes:
        raise IsolationError(_ERRORS.get(packet, "WORKER_ERROR"))
    try:
        return json.loads(packet[1:])
    except (ValueError, RecursionError) as exc:
        raise IsolationError("WORKER_ERROR") from exc
