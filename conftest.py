"""Session setup for every pytest run in this repository.

The fork-based SCIENTIA-X worker refuses to fork a process with more than one
native thread (scientia_x.isolation, GOV-09). Two measures keep the tests that
use it independent of test order and of the machine's core count:

1. BLAS thread pools are pinned to one thread here, before any test module is
   imported: numpy's OpenBLAS otherwise starts its pool on import, so on a
   multi-core machine collection alone would make the process multi-threaded.
   This overrides the caller's environment on purpose.
2. Other libraries start threads while tests run and keep them: OpenMP pools
   (LightGBM without num_threads=1, or with an explicit thread count) and Z3's
   timer threads, which environment settings cannot stop. So a test module
   that runs code through that worker declares

       pytestmark = pytest.mark.fork_worker

   and CI runs each marked module in a fresh interpreter using
   scripts/run_isolated_suite.py. Ordering here is only a best-effort local
   convenience: importing an unrelated module can start threads during
   collection. A worker refusal must never be treated as successful.
"""
import os

for _name in ("OPENBLAS_NUM_THREADS", "GOTO_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[_name] = "1"


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "fork_worker: runs code through the fork-based SCIENTIA-X worker, which needs a "
        "single-threaded process; such tests run before all others (see conftest.py)")


def pytest_collection_modifyitems(session, config, items):
    first = [item for item in items if item.get_closest_marker("fork_worker")]
    if first:
        items[:] = first + [item for item in items if not item.get_closest_marker("fork_worker")]
