"""Fixed entry point for the fresh-process worker; invoked with python -I -S.

Apply CPU/address-space bounds before importing the numerical package.
The caller supplies data, never a module name, code, function or pickle.
"""
import errno
import json
import os
from pathlib import Path
import resource
import signal
import socket
import sys

MAX_REQUEST = 16 * 1024**2


def limits(memory_bytes, cpu_seconds):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    # An inherited CPU limit is still effective when the request does not
    # specify a tighter limit. Never inherit a disabled soft-limit signal.
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGXCPU})
    if cpu_seconds:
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
            raise MemoryError
        if memory_bytes:
            resource.setrlimit(resource.RLIMIT_AS, (limit, limit))


def execute(memory_bytes, cpu_seconds, output_bytes, *, sealed=False, channel_fd=None):
    limits(memory_bytes, cpu_seconds)
    raw = sys.stdin.buffer.read(MAX_REQUEST + 1)
    if not raw or len(raw) > MAX_REQUEST:
        return b'I'
    request = json.loads(raw)
    del raw
    # The input is consumed; do not retain the writable request tempfile.
    fd = os.open(os.devnull, os.O_RDONLY)
    try:
        os.dup2(fd, 0)
    finally:
        os.close(fd)
    if (type(request) is not dict or set(request) != {'schema', 'operation', 'data'}
            or request['schema'] != 'scientia-structured-worker-v1'
            or request['operation'] not in ('propose', 'verify')):
        return b'I'
    # Preserve installed/venv dependency discovery, but execute trusted site
    # initialization only after limits and inherited descriptor cleanup.
    if sys.flags.no_site:
        import site
        site.main()
    # -I deliberately ignores PYTHONPATH. Import only from the fixed trusted
    # package directory containing this script (works in wheel or checkout).
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scientia_x._result_packet import result_packet
    from scientia_x.api import _structured_dispatch
    if sealed:
        from scientia_x._compute_seal import SealUnavailable, install
        if channel_fd is None:
            return b'P'
        reset_standard_descriptors()
        close_inherited_descriptors(channel_fd)
        try:
            install(channel_fd)
        except SealUnavailable:
            return b'P'
    result = _structured_dispatch(request['operation'], request['data'])
    return result_packet(result, output_bytes)


def reset_standard_descriptors():
    # Trusted site/package imports may have rebound standard descriptors.
    # Do not let the post-import seal inherit such regular files or sockets.
    fd = os.open(os.devnull, os.O_RDWR)
    try:
        for target in (0, 1, 2):
            os.dup2(fd, target)
    finally:
        if fd > 2:
            os.close(fd)


def close_inherited_descriptors(channel_fd):
    """Retain only the protocol descriptors before importing the dispatcher.

    This is also the fallback when spawn closefrom is unavailable. It runs
    in the fresh interpreter before package import, not before interpreter
    startup. Site initialization is deferred until after this cleanup.
    This is not a filesystem sandbox or a boundary against hostile installed code.
    """
    for name in os.listdir('/proc/self/fd'):
        fd = int(name)
        if fd <= 2 or fd == channel_fd:
            continue
        try:
            os.close(fd)
        except OSError as exc:
            # The directory descriptor used by listdir is already closed.
            if exc.errno != errno.EBADF:
                raise


def main():
    # Keep a private noninheritable socket. Redirect regular stdout to stderr
    # before package imports so native logging cannot become a result packet.
    with socket.socket(fileno=os.dup(1)) as channel:
        os.dup2(2, 1)
        try:
            close_inherited_descriptors(channel.fileno())
            memory, cpu, output, sealed = map(int, sys.argv[1:])
            if not (0 <= memory < 2**63 and 0 <= cpu < 2**31 and 1 <= output <= 65536 and sealed in (0, 1)):
                packet = b'I'
            else:
                packet = execute(memory, cpu, output, sealed=bool(sealed),
                                 channel_fd=channel.fileno())
        except MemoryError:
            packet = b'M'
        except (ValueError, TypeError, KeyError, RecursionError):
            packet = b'I'
        except BaseException:
            packet = b'E'
        channel.send(packet)


if __name__ == '__main__':
    main()
