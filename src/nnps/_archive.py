"""Preflight for historical research reproduction; not a runtime dependency loader."""
from pathlib import Path


class ArchiveUnavailable(RuntimeError):
    """The requested historical check cannot run with the available archive."""


RESULTS = {
    'chain-trees': ('results10_loop_idiom_L7_10_d600.json',),
    'chain-nn': ('results10_loop_idiom_L7_10_gnn.json',),
    'deepcoder': ('results11_3_hyb.json', 'results16_scale_3.json'),
    'deepcoder-lines': ('results16_scale_3.json',),
    'manyops': ('results9_K200_3_cold.json',),
    'seq': ('results18_regress.json',),
}


def require_archive(module_file, names=()):
    """Require the original source layout and requested result files, without importing studies."""
    module_file = Path(module_file).resolve()
    root = module_file.parents[2]
    results = root / 'results'
    if module_file != root / 'src' / 'nnps' / 'regress.py' or not results.is_dir():
        raise ArchiveUnavailable('Historical regression requires the NNPS source checkout and results directory; installed-wheel reproduction is not supported.')
    missing = sorted(name for name in set(names) if not (results / name).is_file())
    if missing:
        raise ArchiveUnavailable('Missing historical results: ' + ', '.join(missing))
    return results


def require_tasks(module_file, which):
    tasks = tuple(which)
    if not tasks or any(task not in RESULTS for task in tasks):
        raise ArchiveUnavailable('Select one or more historical checks: ' + ', '.join(RESULTS))
    return require_archive(module_file, (name for task in tasks for name in RESULTS[task]))
