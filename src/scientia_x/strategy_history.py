"""Compare measured solver time, measurement prices and cost of failure."""

from dataclasses import dataclass
from fractions import Fraction
from statistics import mean
from time import monotonic_ns

from . import diagnostic_probe
from .validation import SealedHoldout


@dataclass(frozen=True)
class Trial:
    strategy: str
    validated: bool
    elapsed_us: int
    queries: int


@dataclass(frozen=True)
class Decision:
    order: tuple[str, ...]
    losses_us: tuple[tuple[str, float], ...] = ()
    probe_us: int = 0


class AcquisitionHistory:
    """Paired development trials only. Use a fresh instance per workload.

    One observation per task and strategy. Estimates include elapsed oracle
    time. Price is an additional per-measurement charge in equivalent us.
    Use a repeatable oracle. Each arm purchases its measurements independently.
    """

    def __init__(self, *, price_us=0, failure_us=1_000_000, min_samples=3):
        for v, lo in ((price_us, 0), (failure_us, 1), (min_samples, 2)):
            if type(v) is not int or not lo <= v <= 10**12:
                raise ValueError("invalid calibration policy")
        self.price_us, self.failure_us, self.min_samples = price_us, failure_us, min_samples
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
            start = monotonic_ns()
            result = portfolio.solve(problem, development, oracle=oracle, budget=budget,
                                     strategies=(strategy,))
            elapsed = max(1, (monotonic_ns() - start + 999)//1000)
            trials.append(Trial(strategy, result.status == "VALIDATED", elapsed, result.queries))
        self._data[problem.problem_id] = (
            diagnostic_probe.feature(probe), probe["wall_us"], {r.strategy: r for r in trials})
        return tuple(trials)

    def decide(self, problem_id, counts):
        """Use a diagnostic only when estimated information value covers its cost."""
        if problem_id in self._data:
            raise ValueError("evaluation task was used in calibration")
        rows = [r for r in self._data.values() if counts.keys() <= r[2].keys()]
        if not counts or len(rows) < self.min_samples:
            return Decision(tuple(counts))

        def losses(group):
            result = {}
            for name, count in counts.items():
                trials = [r[2][name] for r in group]
                # Split the same two prior observations across the regimes.
                # Their weighted conditional rates must recover the pooled rate.
                share = Fraction(len(group), len(rows))
                failure = (share + sum(not t.validated for t in trials)) / (len(trials) + 2*share)
                elapsed = Fraction(sum(t.elapsed_us for t in trials), len(trials))
                result[name] = elapsed + count * self.price_us + failure * self.failure_us
            return result

        loss = losses(rows)
        groups = [[r for r in rows if r[0] == flag] for flag in (0, 1)]
        cost = 0
        if all(len(g) >= self.min_samples for g in groups):
            by_flag = [losses(g) for g in groups]
            conditional = sum(len(g) * min(self.failure_us, *l.values())
                              for g, l in zip(groups, by_flag)) / len(rows)
            saving = min(self.failure_us, *loss.values()) - conditional
            if saving > mean(row[1] for row in rows):
                probe = diagnostic_probe.probe()
                cost = probe["wall_us"]
                loss = by_flag[diagnostic_probe.feature(probe)]
        order = tuple(n for n in sorted(loss, key=loss.get) if loss[n] < self.failure_us)
        return Decision(order, tuple((n, float(l)) for n, l in loss.items()), cost)
