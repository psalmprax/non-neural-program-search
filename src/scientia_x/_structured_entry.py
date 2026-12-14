"""Fixed entry point for the fresh-process worker; invoked with python -I.

Apply CPU/address-space bounds before importing the numerical package.
The caller supplies data, never a module name, code, function or pickle.
"""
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
    if cpu_seconds:
        signal.signal(signal.SIGXCPU, signal.SIG_DFL)
        signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGXCPU})
        soft, hard = resource.getrlimit(resource.RLIMIT_CPU)
        limit = min(v for v in (cpu_seconds, soft, hard) if v != resource.RLIM_INFINITY)
        ceiling = limit + 1 if hard == resource.RLIM_INFINITY else min(hard, limit + 1)
        resource.setrlimit(resource.RLIMIT_CPU, (limit, ceiling))
    if memory_bytes:
        with open('/proc/self/statm', 'rb') as stat:
            current = int(stat.read().split()[0]) * os.sysconf('SC_PAGE_SIZE')
        if current > memory_bytes:
            raise MemoryError
        soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        limit = min(v for v in (memory_bytes, soft, hard) if v != resource.RLIM_INFINITY)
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
    packet = bytearray(b'=')
    for chunk in json.JSONEncoder(allow_nan=False).iterencode(result):
        data = chunk.encode('utf-8')
        if len(data) + len(packet) > output_bytes:
            return b'R'
        packet.extend(data)
    return packet


def main():
    # Keep a private noninheritable socket. Redirect regular stdout to stderr
    # before package imports so native logging cannot become a result packet.
    with socket.socket(fileno=os.dup(1)) as channel:
        os.dup2(2, 1)
        try:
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
