"""Seeded paired transfer benchmark with a separate offline replay command.

The target generator is independent of the source library. Solvers get an
opaque task ID, training rows and a sealed evaluation handle. This synthetic
suite is public. It does not establish performance on private external data.
"""

import argparse
from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
import json
from math import exp, isfinite, sin
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from time import monotonic

from scientia_x import (
    DiscoveryBudget, DiscoveryProblem, Evidence, OperationMemory,
    SealedHoldout, discover, replay,
)
from scientia_x.isolation import run_isolated


BUDGET = DiscoveryBudget(max_queries=0, max_models=32, max_seconds=10, cpu_seconds=8,
                         memory_bytes=4 * 1024**3)
ARMS = ("cold", "warm", "gplearn")
GP_POPULATION, GP_GENERATIONS = 256, 10


def sources(directory):
    """Prove two geometric features before generating any target data."""
    memory = OperationMemory(Path(directory) / "operations.sqlite")
    size = ("var", "side")
    area = ("mul", size, size)
    volume = ("mul", area, size)
    memory.record("area", area, variables=("side",), domain="geometry",
                  reference=("add", area, ("const", 0)))
    memory.record("volume", volume, variables=("side",), domain="geometry",
                  reference=("mul", size, area))
    return memory


def cases(seed):
    rng = Random(seed)
    functions = dict(
        quadratic=lambda x: x*x + x,
        saturation=lambda x: x/(2+x),
        oscillation=sin,
        growth=exp,
        chirp=lambda x: sin(x**2),
        bell=lambda x: exp(-x**2),
        quartic=lambda x: x**4,
        cusp=abs,
        negative=lambda x: rng.uniform(-1, 1),
        noisy=lambda x: x + rng.uniform(-0.02, 0.02)*(1+abs(x)),
    )
    for family, f in functions.items():
        key = f"{rng.getrandbits(64):016x}"
        amplitude, shift = rng.uniform(0.7, 1.4), rng.uniform(-1, 1)

        # Include exact targets in the baseline's primitive grammar. Random
        # affine coefficients otherwise require near-exact constant fitting.
        if family in ("quadratic", "oscillation", "cusp"):
            amplitude, shift = 1.0, 0.0

        def sample(n):
            xs = [rng.uniform(-1.5, 1.5) for _ in range(n)]
            return DiscoveryProblem(key, ("x",), tuple({"x": x} for x in xs),
                                    tuple(amplitude*f(x) + shift for x in xs))

        train, calibration, test = sample(36), sample(40), sample(64)
        noisy = family == "noisy"
        yield family, train, Evidence(test, 0.15 if noisy else 1e-7, calibration if noisy else None)


def _gp(train, inputs, seed):
    from gplearn.genetic import SymbolicRegressor

    estimator = SymbolicRegressor(
        population_size=GP_POPULATION, generations=GP_GENERATIONS, tournament_size=5, random_state=seed,
        function_set=("add", "sub", "mul", "div", "sin", "cos", "abs"),
        init_depth=(1, 3), n_jobs=1,
    )
    estimator.fit([[row["x"]] for row in train.train_x], list(train.train_y))
    return estimator.predict([[row["x"]] for row in inputs]).tolist()


def _grade(predictions, evidence):
    labels = evidence.holdout.train_y
    if len(predictions) != len(labels) or not all(map(isfinite, predictions)):
        raise ValueError("invalid predictions")
    error = max(abs(p-y) for p, y in zip(predictions, labels))
    return "VALIDATED" if error <= evidence.tolerance else "VALIDATION_FAILED"


def run(seed):
    results = []
    with TemporaryDirectory() as directory:
        library = sources(directory)
        for family, train, evidence in cases(seed):
            for arm in ARMS:
                row = dict(case=family, arm=arm)
                with SealedHoldout(evidence.holdout) as grader:
                    if arm == "gplearn":
                        metrics = {}
                        start = monotonic()
                        predictions = run_isolated(
                            _gp, train, grader.train_x, seed, timeout=BUDGET.max_seconds,
                            memory_bytes=BUDGET.memory_bytes, cpu_seconds=BUDGET.cpu_seconds,
                            metrics=metrics)
                        receipt = grader.submit(predictions, exact=False,
                                                timeout=BUDGET.max_seconds - (monotonic() - start))
                        status = "VALIDATED" if receipt.max_error <= evidence.tolerance else "VALIDATION_FAILED"
                        row.update(metrics, status=status, predictions=predictions, queries=0,
                                   wall_us=int((monotonic() - start)*1e6))
                    else:
                        result = discover(
                            train, BUDGET, Evidence(grader, evidence.tolerance, evidence.calibration),
                            options={"folds": 3, "seed": seed},
                            library=library if arm == "warm" else None)
                        row.update(status=result.status, queries=result.queries, cpu_us=result.cpu_us,
                                   wall_us=result.wall_us, peak_kib=result.peak_kib,
                                   certificate=result.certificate, digest=result.digest)
                results.append(row)
    return dict(schema=1, seed=seed, budget=asdict(BUDGET), rows=results,
                gplearn=version("gplearn"), gp_population=GP_POPULATION, gp_generations=GP_GENERATIONS)


def calibration_study(seed, trials=64):
    """Measure marginal coverage across independent calibration sets.

    Use one prediction per held-out label, with no duplication across arms.
    Include every trial in the estimate or fail the entire study.
    """
    rng = Random(seed)
    rates, widths = [], []
    for trial in range(trials):
        slope = rng.uniform(0.7, 1.4)
        offset = rng.uniform(-1, 1)

        def sample(n):
            xs = [rng.uniform(-1.5, 1.5) for _ in range(n)]
            ys = tuple(offset + slope*(x + rng.uniform(-0.02, 0.02)*(1+abs(x))) for x in xs)
            return DiscoveryProblem(f"coverage-{trial}", ("x",), tuple({"x": x} for x in xs), ys)

        training, calibration, test = sample(36), sample(40), sample(64)
        evidence = Evidence(test, 0.25, calibration, alpha=0.1)
        result = discover(training, BUDGET, evidence,
                          options={"seed": seed, "folds": 3, "max_models": 5})
        if result.status != "VALIDATED":
            raise ValueError(f"incomplete calibration study, trial {trial} {result.status}")
        bands = result.validation["intervals"]
        if len(bands) != len(test.train_y):
            raise ValueError("incomplete prediction intervals")
        rates.append(sum(lo <= y <= hi for (lo, hi), y in zip(bands, test.train_y))/len(bands))
        widths.extend(hi-lo for lo, hi in bands)
    return dict(coverage=sum(rates)/trials, coverage_rows=len(widths), coverage_trials=trials,
                mean_width=sum(widths)/len(widths), coverage_range=[min(rates), max(rates)])


def verify(report):
    """Regenerate evidence and the library, then recheck every accepted model."""
    if report["schema"] != 1 or report["budget"] != asdict(BUDGET):
        raise ValueError("unexpected benchmark schema or budget")
    rows = []
    wins = losses = replayed = 0
    coverage = []
    tasks = list(cases(report["seed"]))
    if len(report["rows"]) != len(tasks) * len(ARMS):
        raise ValueError("incomplete trial set")
    with TemporaryDirectory() as directory:
        library = sources(directory)
        for family, train, evidence in tasks:
            solved = {}
            for arm in ARMS:
                row = dict(report["rows"][len(rows)])
                if (row["arm"], row["case"]) != (arm, family) or row["queries"]:
                    raise ValueError("unpaired trial")
                if row["status"] not in ("VALIDATED", "VALIDATION_FAILED"):
                    raise ValueError(f"{family} {arm} failed with {row['status']}")
                solved[arm] = row["status"] == "VALIDATED"
                if arm == "gplearn":
                    if _grade(row.pop("predictions"), evidence) != row["status"]:
                        raise ValueError("baseline grading drift")
                else:
                    cert, digest = row.pop("certificate"), row.pop("digest")
                    if solved[arm]:
                        if not replay(train, evidence, cert, digest,
                                      library=library if arm == "warm" else None):
                            raise ValueError(f"replay failed for {family} {arm}")
                        replayed += 1
                        if evidence.calibration:
                            intervals = json.loads(cert)["validation"]["intervals"]
                            coverage.extend(lo <= y <= hi for (lo, hi), y in
                                            zip(intervals, evidence.holdout.train_y))
                    elif cert is not None or digest is not None:
                        raise ValueError("rejected trial exposed a certificate")
                rows.append(row)
            wins += solved["warm"] and not solved["cold"]
            losses += solved["cold"] and not solved["warm"]
            if family == "negative" and any(solved.values()):
                raise ValueError("negative control validated")
    if len(coverage) != 128:
        raise ValueError("missing calibrated observations")
    return dict(schema=1, cases=len(tasks), rows=rows, seed=report["seed"],
                warm_wins=wins, cold_wins=losses, replayed=replayed,
                paired_coverage=sum(coverage)/len(coverage), **calibration_study(report['seed']),
                validated={arm: sum(r["arm"] == arm and r["status"] == "VALIDATED"
                                    for r in rows) for arm in ARMS})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "replay"))
    parser.add_argument("path", type=Path)
    parser.add_argument("--seed", type=int, default=2749)
    parser.add_argument("--digest")
    args = parser.parse_args()
    if args.command == "run":
        data = json.dumps(run(args.seed), sort_keys=True, allow_nan=False).encode()
        args.path.write_bytes(data)
        print(sha256(data).hexdigest())
    else:
        data = args.path.read_bytes()
        if sha256(data).hexdigest() != args.digest:
            parser.error("supply the original digest with --digest")
        print(json.dumps(verify(json.loads(data)), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
