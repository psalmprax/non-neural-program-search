import signal
import sys

import pytest

from scientia_x.isolation import IsolationError, run_isolated


pytestmark = [pytest.mark.skipif(sys.platform != "linux", reason="Linux worker"),
              pytest.mark.fork_worker]  # needs a single-threaded process; see conftest.py


def test_cpu_limit_stops_busy_worker_and_records_usage():
    import resource

    def busy():
        while True:
            pass

    before = resource.getrlimit(resource.RLIMIT_CPU)
    stats = {}
    with pytest.raises(IsolationError, match="CPU_LIMIT"):
        run_isolated(busy, timeout=10, cpu_seconds=1, metrics=stats)
    assert stats["cpu_us"] >= 900_000 and stats["peak_kib"] > 0
    assert resource.getrlimit(resource.RLIMIT_CPU) == before


def test_packet_limit_and_metrics_on_success_and_failure():
    stats = {"id": 5}
    assert run_isolated(lambda: 123, timeout=2, output_bytes=4, metrics=stats) == 123
    assert stats["id"] == 5 and stats["cpu_us"] >= 0 and stats["peak_kib"] > 0
    for fn, status in ((lambda: 123, "RESULT_LIMIT"), (signal.pause, "TIME_LIMIT")):
        stats.clear()
        with pytest.raises(IsolationError, match=status):
            run_isolated(fn, timeout=0.25, output_bytes=3, metrics=stats)
        assert stats["cpu_us"] >= 0 and stats["peak_kib"] > 0


@pytest.mark.parametrize("options", [
    dict(cpu_seconds=True), dict(cpu_seconds=0), dict(cpu_seconds=1.5),
    dict(output_bytes=65537), dict(output_bytes=0), dict(output_bytes=False),
    dict(metrics=[]),
])
def test_invalid_resource_controls(options):
    with pytest.raises(ValueError):
        run_isolated(lambda: 0, timeout=1, **options)
