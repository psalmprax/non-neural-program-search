"""Linux native-task check for the trusted legacy fork worker.

This is a fail-closed snapshot, not an atomic guarantee against another
thread starting before fork. It does not make arbitrary callbacks safe.
"""
import os
import threading


def single_native_task() -> bool:
    """Require exactly the calling native thread in the process task list."""
    try:
        tasks = os.listdir('/proc/self/task')
        return (threading.active_count() == 1
                and tasks == [str(threading.get_native_id())])
    except (OSError, RuntimeError):
        return False


def native_task_count():
    """Native threads in the process task list, or None when it cannot be read.

    For explaining a refusal only; the guard decision is single_native_task().
    """
    try:
        return len(os.listdir('/proc/self/task'))
    except OSError:
        return None
