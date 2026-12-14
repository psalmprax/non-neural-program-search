"""Fixed entry point for the fresh-process worker; invoked with python -I.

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


def execute(memory_bytes, cpu_seconds, output_bytes):
    limits(memory_bytes, cpu_seconds)
    raw = sys.stdin.buffer.read(MAX_REQUEST + 1)
    if not raw or len(raw) > MAX_REQUEST:
        return b'I'
    request = json.loads(raw)
    if (type(request) is not dict or set(request) != {'schema', 'operation', 'data'}
            or request['schema'] != 'scientia-structured-worker-v1'
            or request['operation'] not in ('propose', 'verify')):
        return b'I'
    # -I deliberately ignores PYTHONPATH. Import only from the fixed trusted
    # package directory containing this script (works in wheel or checkout).
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scientia_x.api import _structured_dispatch
    result = _structured_dispatch(request['operation'], request['data'])
    return result_packet(result, output_bytes)


def result_packet(result, output_bytes):
    """Preflight stable JSON results before creating large encoder chunks.

    This bounds serialization scratch space, not the dispatcher allocation
    of the original result. Preserve the existing default JSON wire format.
    """
    remaining = output_bytes - 1  # protocol tag
    active = set()
    encode_string = json.encoder.encode_basestring_ascii

    class ResultLimit(Exception):
        pass

    def charge(size):
        nonlocal remaining
        remaining -= size
        if remaining < 0:
            raise ResultLimit

    def check(value):
        if isinstance(value, str):
            charge(len(value) + 2)
            # Exact escaped length, with at most 8192 source characters in
            # each temporary encoding. Avoid a large allocation on overflow.
            for i in range(0, len(value), 8192):
                part = value[i:i+8192]
                charge(len(encode_string(part)) - 2 - len(part))
        elif isinstance(value, (list, tuple, dict)):
            ident = id(value)
            if ident in active:
                raise ValueError('circular result')
            charge(2 + 2 * max(0, len(value)-1))
            active.add(ident)
            try:
                if isinstance(value, dict):
                    for key, item in value.items():
                        charge(2)  # default colon separator
                        if not isinstance(key, (str, int, float)) and key is not None:
                            raise TypeError('invalid result key')
                        if not isinstance(key, str):
                            charge(2)  # scalar keys are quoted
                        check(key)
                        check(item)
                else:
                    for item in value:
                        check(item)
            finally:
                active.remove(ident)
        elif value is True:
            charge(4)
        elif value is False:
            charge(5)
        elif value is None:
            charge(4)
        elif isinstance(value, int):
            # Conservative decimal-length bound before integer conversion.
            charge(max(1, (int.bit_length(value)-1)*3//10))
        elif isinstance(value, float):
            charge(1)
        else:
            raise TypeError('invalid result value')

    try:
        check(result)
    except ResultLimit:
        return b'R'
    packet = bytearray(b'=')
    for chunk in json.JSONEncoder(allow_nan=False).iterencode(result):
        data = chunk.encode('utf-8')
        if len(data) + len(packet) > output_bytes:
            return b'R'
        packet.extend(data)
    return packet


def close_inherited_descriptors(channel_fd):
    """Retain only the protocol descriptors before importing the dispatcher.

    This is also the fallback when spawn closefrom is unavailable. It runs
    in the fresh interpreter before package import, not before interpreter
    startup. This is not a filesystem sandbox or a boundary against hostile
    installed startup code.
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
            memory, cpu, output = map(int, sys.argv[1:])
            if not (0 <= memory < 2**63 and 0 <= cpu < 2**31 and 1 <= output <= 65536):
                packet = b'I'
            else:
                packet = execute(memory, cpu, output)
        except MemoryError:
            packet = b'M'
        except (ValueError, TypeError, KeyError, RecursionError):
            packet = b'I'
        except BaseException:
            packet = b'E'
        channel.send(packet)


if __name__ == '__main__':
    main()
