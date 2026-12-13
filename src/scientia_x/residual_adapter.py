"""Adapt the persistent Linux fused worker to the portfolio's exact AST grammar."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from time import monotonic

from . import metered_fused, resumable_catalog as catalog
from .cost_profiles import workload
from .deep_residual import evaluate
from .discovery import _integer
from .physical_fused import _tools
from .proposers import DiscoveryProblem, Expression


@dataclass(frozen=True)
class ResidualReceipt:
    status: str
    mode: str
    work_used: int = 0
    catalog_work: int = 0
    cpu_us: int = 0
    wall_us: int = 0
    peak_rss_kib: int = 0
    program: Expression | None = None


def _named(expr, names):
    if expr[0] == "var":
        return ("var", names[expr[1]])
    if expr[0] == "const":
        return expr
    return (expr[0], _named(expr[1], names), _named(expr[2], names))


def _prepare(path, width, ceiling, budget):
    # advance() rewrites even a finished database, changing the catalog file
    # digest bound to each worker ledger. Serialize writers and freeze on completion.
    import fcntl

    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with catalog.database(path) as db:
            if catalog.load(db, width, ceiling)[0] > ceiling:
                return True, 0
        result = catalog.advance(path, width, ceiling, budget=budget)
        return result["complete"], result["attempts"]


class ResidualEngine:
    """One bounded, resumable call per proposal, using trusted local SQLite files.

    Work counts catalog construction and search actions. CPU, wall and peak RSS
    are measured for the worker only. Supervisor and catalog overhead are outside
    the OS envelope. Every subsequent call reuses the task ledger and catalog.
    """

    def __init__(self, directory, *, size=7, mode="auto", cpu=5,
                 wall_ms=10_000, memory_bytes=512 * 1024**2):
        if type(size) is not int or size not in (3, 5, 7, 9, 11):
            raise ValueError("invalid residual size")
        if mode not in ("auto", "compact", "ordinary"):
            raise ValueError("invalid residual mode")
        for value, lo, hi in ((cpu, 1, 3600), (wall_ms, 1, 3_600_000),
                              (memory_bytes, 64 * 1024**2, 16 * 1024**3)):
            if type(value) is not int or not lo <= value <= hi:
                raise ValueError("invalid worker resource bound")
        self.directory = Path(directory).resolve()
        self.size, self.mode = size, mode
        self.cpu, self.wall_ms, self.memory_bytes = cpu, wall_ms, memory_bytes

    def propose(self, problem: DiscoveryProblem, *, work_limit: int,
                wall_ms: int | None = None) -> ResidualReceipt:
        if type(work_limit) is not int or work_limit < 0:
            raise ValueError("expected nonnegative work limit")
        if wall_ms is not None and (type(wall_ms) is not int or wall_ms < 0):
            raise ValueError("expected nonnegative wall allowance")
        mode = "compact" if self.mode == "auto" else self.mode
        if not work_limit:
            return ResidualReceipt("LIMIT", mode)
        if wall_ms == 0:
            return ResidualReceipt("TIME_LIMIT", mode)
        start = monotonic()
        names = problem.variable_names
        if len(names) > 2 or len(problem.train_x) > 64:
            return ResidualReceipt("UNSUPPORTED", mode)
        try:
            rows = tuple(tuple(_integer(r[n]) for n in names) for r in problem.train_x)
            targets = (tuple(map(_integer, problem.train_y)),)
            rows, targets, task = workload(rows, targets, self.size)
            _tools()
        except (ValueError, RuntimeError):
            return ResidualReceipt("UNSUPPORTED", mode)

        self.directory.mkdir(parents=True, exist_ok=True)
        width, ceiling = len(names), self.size - 2
        key = f"{catalog.fingerprint()}-{width}-{ceiling}"
        path = self.directory / f"catalog-{key}.db"
        allowance = min(work_limit, 200_000)
        try:
            ready, built = _prepare(path, width, ceiling, allowance)
        except BlockingIOError:
            return ResidualReceipt("BUSY", mode)
        if not ready or built == allowance:
            return ResidualReceipt("LIMIT", mode, built, built)
        wall = self.wall_ms
        if wall_ms is not None:
            wall = min(wall, wall_ms - int((monotonic() - start) * 1000))
            if wall <= 0:
                return ResidualReceipt("TIME_LIMIT", mode, built, built)

        identity = sha256(catalog.encoded((key, task, self.mode, self.memory_bytes))).hexdigest()
        result = metered_fused.advance(
            self.directory / f"task-{identity}.db", path, rows, targets, self.size,
            budget=allowance - built, lifetime=2_000_000, mode=self.mode,
            cpu_lifetime_us=3_600_000_000, wall_lifetime_us=3_600_000_000,
            cpu=self.cpu, wall_ms=wall, memory=self.memory_bytes)
        measured = result.get("measured", {})
        status = result["status"]
        # An unknown worker outcome retains the entire requested reservation.
        unused = status in ("PHYSICAL_RESERVATION_LIMIT", "ENVELOPE_OVERRUN") and not measured
        used = built + result.get("attempts", 0 if unused else allowance - built)
        program = None
        if result["complete"]:
            fits, = result["fits"]
            status = "NO_FIT" if not fits else "AMBIGUOUS"
            if len(fits) == 1:
                expr, nodes = catalog.thaw(fits[0], width)
                if nodes > self.size or tuple(evaluate(expr, r) for r in rows) != targets[0]:
                    raise catalog.CheckpointError("worker fit failed replay")
                program = _named(expr, names)
                status = "CONSISTENT"
        return ResidualReceipt(status, mode, used, built, measured.get("cpu_us", 0),
                               measured.get("wall_us", 0), measured.get("peak_rss_kib", 0), program)
