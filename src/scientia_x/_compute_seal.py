"""Opt-in Linux post-import syscall restriction for trusted data-only workers.

This is not a general sandbox: startup code is trusted, kernel and libseccomp
are in the TCB. Refuse existing native threads and require synchronized
filter loading (TSYNC). Lazy file-backed imports may fail.
"""
import ctypes
import errno
import os
import resource


class SealUnavailable(RuntimeError):
    pass


# Default deny, not a blacklist of known escape routes. No file opens,
# socket creation, clone/fork/exec, io_uring, ptrace, or descriptor receipt.
# sendto/sendmsg operate on the retained result socket; no receiving socket
# descriptor from another process is permitted by the filter.
_ALLOWED = (
    'read', 'write', 'writev', 'close', 'fstat', 'lseek',
    'mmap', 'mprotect', 'munmap', 'mremap', 'madvise', 'brk',
    'rt_sigaction', 'rt_sigprocmask', 'rt_sigreturn', 'sigaltstack',
    'clock_gettime', 'clock_gettime64', 'gettimeofday', 'getrusage',
    'getpid', 'gettid', 'getuid', 'geteuid', 'getgid', 'getegid',
    'sched_yield', 'futex', 'futex_time64', 'nanosleep', 'clock_nanosleep',
    'restart_syscall', 'getrandom', 'sendto', 'sendmsg', 'shutdown',
    'exit', 'exit_group',
)


def install():
    """Install the local compute-only filter, or fail before dispatch."""
    try:
        lib = ctypes.CDLL('libseccomp.so.2')
        lib.seccomp_init.argtypes = [ctypes.c_uint32]
        lib.seccomp_init.restype = ctypes.c_void_p
        lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
        lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
        lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32,
                                         ctypes.c_int, ctypes.c_uint]
        lib.seccomp_rule_add.restype = ctypes.c_int
        lib.seccomp_attr_set.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint32]
        lib.seccomp_attr_set.restype = ctypes.c_int
        lib.seccomp_load.argtypes = [ctypes.c_void_p]
        lib.seccomp_load.restype = ctypes.c_int
        lib.seccomp_release.argtypes = [ctypes.c_void_p]
        if len(os.listdir('/proc/self/task')) != 1:
            raise SealUnavailable('compute seal requires one native task')
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
        context = lib.seccomp_init(0x00050000 | errno.EPERM)
        if not context:
            raise SealUnavailable('seccomp context allocation failed')
        try:
            # SCMP_FLTATR_CTL_TSYNC = 4. Fail closed if the kernel cannot
            # synchronize filters; a native-task snapshot alone is racy.
            if lib.seccomp_attr_set(context, 4, 1):
                raise SealUnavailable('seccomp thread synchronization unavailable')
            for name in _ALLOWED:
                number = lib.seccomp_syscall_resolve_name(name.encode('ascii'))
                if number >= 0 and lib.seccomp_rule_add(context, 0x7fff0000, number, 0):
                    raise SealUnavailable('seccomp rule failed')
            if lib.seccomp_load(context):
                raise SealUnavailable('seccomp load failed')
        finally:
            lib.seccomp_release(context)
    except (OSError, AttributeError) as exc:
        raise SealUnavailable('compute seal unavailable') from exc
