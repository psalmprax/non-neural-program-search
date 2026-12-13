"""Compare measured solver time, measurement prices and cost of failure."""

from dataclasses import dataclass
from fractions import Fraction
from math import prod, sqrt
from statistics import mean
import sys
from time import monotonic_ns, thread_time_ns

from . import diagnostic_probe
from .validation import SealedHoldout


def _geometry(problem):
    """Bucket training designs by dimension, sample scale and grid occupancy."""
    names = problem.variable_names
    points = {tuple(row[n] for n in names) for row in problem.train_x}
    grid = prod(len(set(axis)) for axis in zip(*points))
    occupancy = "full" if grid == len(points) else "dense" if 2*len(points) >= grid else "sparse"
    return len(names), len(points).bit_length(), occupancy, len(set(problem.train_y)) == 1


def _peak_kib():
    if sys.platform != "linux":
        return 0
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


@dataclass(frozen=True)
class Trial:
    strategy: str
    validated: bool
    elapsed_us: int
    queries: int
    cpu_us: int = 0
    peak_rss_kib: int = 0


@dataclass(frozen=True)
class Decision:
    order: tuple[str, ...]
    losses_us: tuple[tuple[str, float], ...] = ()
    probe_us: int = 0
    sample_count: int = 0
    matched_geometry: bool = False


class AcquisitionHistory:
    """Paired development trials only. Use a fresh instance per workload.

    One observation per task and strategy. Estimates include elapsed oracle
    time. Price is an additional per-measurement charge in equivalent us.
    Use a repeatable oracle. Each arm purchases its measurements independently.
    CPU includes supervisor thread and metered worker. Memory charges the
    worker peak plus Linux supervisor RSS high-water growth during the trial.
    risk_us prices one posterior standard deviation of the failure probability.
    """

    def __init__(self, *, price_us=0, failure_us=1_000_000, min_samples=3,
                 cpu_us_per_ms=0, memory_us_per_mib=0, risk_us=0):
        for v, lo in ((price_us, 0), (failure_us, 1), (min_samples, 2),
                      (cpu_us_per_ms, 0), (memory_us_per_mib, 0), (risk_us, 0)):
            if type(v) is not int or not lo <= v <= 10**12:
                raise ValueError("invalid calibration policy")
        self.price_us, self.failure_us, self.min_samples = price_us, failure_us, min_samples
        self.cpu_us_per_ms = cpu_us_per_ms
        self.memory_us_per_mib = memory_us_per_mib
        self.risk_us = risk_us
        self._data = {}

    def calibrate(self, portfolio, problem, development, *, strategies, budget, oracle=None):
        """Explicitly pay for each strategy on a reusable development split."""
        strategies = tuple(strategies)
        if isinstance(development, SealedHoldout) or problem.problem_id in self._data:
            raise ValueError("need a distinct development task and reusable labels")
        if (not strategies or len(set(strategies)) != len(strategies)
                or not set(strategies) <= {"sparse", "grid", "residual", "transfer", "metered"}):
            raise ValueError("invalid strategy set")
        probe = diagnostic_probe.probe()
        trials = []
        for strategy in strategies:
            peak = _peak_kib()
            cpu = thread_time_ns()
            start = monotonic_ns()
            result = portfolio.solve(problem, development, oracle=oracle, budget=budget,
                                     strategies=(strategy,))
            elapsed = max(1, (monotonic_ns() - start + 999)//1000)
            cpu = (thread_time_ns() - cpu + 999)//1000
            worker = getattr(result, "worker", None)
            trials.append(Trial(strategy, result.status == "VALIDATED", elapsed, result.queries,
                                cpu + (worker.cpu_us if worker else 0),
                                max(0, _peak_kib() - peak) + (worker.peak_rss_kib if worker else 0)))
        self._data[problem.problem_id] = (
            diagnostic_probe.feature(probe), probe["wall_us"], {r.strategy: r for r in trials},
            _geometry(problem), probe["cpu_us"])
        return tuple(trials)

    def decide(self, problem_id, counts, *, problem=None):
        """Use a diagnostic only when estimated information value covers its cost."""
        if problem_id in self._data:
            raise ValueError("evaluation task was used in calibration")
        if problem is not None and problem.problem_id != problem_id:
            raise ValueError("mismatched evaluation task")
        rows = [r for r in self._data.values() if counts.keys() <= r[2].keys()]
        if not counts or len(rows) < self.min_samples:
            return Decision(tuple(counts))
        matched = False
        if problem is not None:
            key = _geometry(problem)
            cohort = [r for r in rows if len(r) >= 4 and r[3] == key]
            if len(cohort) >= self.min_samples:
                rows, matched = cohort, True

        def losses(group):
            result = {}
            for name, count in counts.items():
                trials = [r[2][name] for r in group]
                # Split the same two prior observations across the regimes.
                # Their weighted conditional rates must recover the pooled rate.
                share = Fraction(len(group), len(rows))
                failure = (share + sum(not t.validated for t in trials)) / (len(trials) + 2*share)
                elapsed = Fraction(sum(t.elapsed_us for t in trials), len(trials))
                cpu = Fraction(sum(t.cpu_us for t in trials), 1000*len(trials))
                memory = Fraction(sum(t.peak_rss_kib for t in trials), 1024*len(trials))
                variance = failure * (1 - failure) / (len(trials) + 2*share + 1)
                risk = self.risk_us * Fraction(sqrt(variance)) if self.risk_us else 0
                result[name] = (elapsed + count * self.price_us + failure * self.failure_us
                                + cpu * self.cpu_us_per_ms + memory * self.memory_us_per_mib + risk)
            return result

        loss = losses(rows)
        groups = [[r for r in rows if r[0] == flag] for flag in (0, 1)]
        cost = 0
        samples = len(rows)
        if all(len(g) >= self.min_samples for g in groups):
            by_flag = [losses(g) for g in groups]
            conditional = sum(len(g) * min(self.failure_us, *l.values())
                              for g, l in zip(groups, by_flag)) / len(rows)
            saving = min(self.failure_us, *loss.values()) - conditional
            probe_price = mean(row[1] + Fraction(row[4] if len(row) >= 5 else 0, 1000)
                               * self.cpu_us_per_ms for row in rows)
            if saving > probe_price:
                probe = diagnostic_probe.probe()
                cost = probe["wall_us"]
                flag = diagnostic_probe.feature(probe)
                loss = by_flag[flag]
                samples = len(groups[flag])
        order = tuple(n for n in sorted(loss, key=loss.get) if loss[n] < self.failure_us)
        return Decision(order, tuple((n, float(l)) for n, l in loss.items()), cost, samples, matched)
