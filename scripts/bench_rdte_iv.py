"""RDTE IV offline comparison. Scores concern prediction, never microscopic identity."""

import argparse
import json
from pathlib import Path
import resource
from time import monotonic_ns, process_time_ns

import numpy as np
from scipy.interpolate import PchipInterpolator

from bench_latent_geometry import run as geometry
from transition_challenges import suite
from scientia_x import DiscoveryProblem
from scientia_x.hidden_structure import assess, fit_transition, replay
from scientia_x.science import fit_science
from scientia_x.witness_data import load, provenance
from scientia_x.witness_models import suggest_measurement, transfer


def _start():
    return process_time_ns(), monotonic_ns()


def _cost(start):
    return dict(cpu_us=(process_time_ns()-start[0])//1000, wall_us=(monotonic_ns()-start[1])//1000)


def _score(training, test):
    clock = _start()
    r = assess(training, test)
    execution = _cost(clock)
    clock = _start()
    if not replay(training, test, r, r["digest"]):
        raise RuntimeError("non-reproducible transition report")
    return dict(result=r, discovery=execution, replay=_cost(clock))


def _synthetic(seed):
    cases = []
    for label, training, test, knot in suite(seed):
        scored = _score(training, test)
        r = scored["result"]
        if r["status"] == "UNRESOLVED_BUDGET":
            raise RuntimeError("incomplete synthetic case")
        accepted = r["status"] == "VALIDATED"
        error = None
        if accepted and knot is not None:
            error = abs(knot-r["proposal"]["knot"])/(training[-1][0]-training[0][0])
        cases.append(dict(case=label, truth=knot, relative_error=error, accepted=accepted, **scored))
    return dict(seed=seed, cases=cases, targets=sum(c["truth"] is not None for c in cases),
                recovered=sum(c["relative_error"] is not None and c["relative_error"] <= .05 for c in cases),
                controls=sum(c["truth"] is None for c in cases),
                false_positives=sum(c["accepted"] and c["truth"] is None for c in cases))


def _curves(rows):
    # Endpoints stay in training. Each interior point is evaluated once.
    folds = []
    for fold in range(5):
        testing = set(range(fold, len(rows), 5)) - {0, len(rows)-1}
        train = tuple(r for i, r in enumerate(rows) if i not in testing)
        test = tuple(r for i, r in enumerate(rows) if i in testing)
        result = _score(train, test)
        x, y, _ = np.array(test).T
        a, b, _ = np.array(train).T
        baseline = {}
        for name, interpolator in (
                ("linear", lambda: np.interp(x, a, b)),
                ("pchip", lambda: PchipInterpolator(a, b)(x))):
            start = _start()
            prediction = interpolator()
            baseline[name] = dict(mae=float(np.mean(abs(prediction-y))), **_cost(start))
        start = _start()
        problem = DiscoveryProblem("susceptibility", ("T",), tuple(dict(T=t/1000) for t in a), tuple(b))
        model = fit_science(problem)
        if model is None:
            raise RuntimeError("science baseline abstained")
        prediction = [model.predict(dict(T=t/1000)) for t in x]
        baseline["science"] = dict(mae=float(np.mean(abs(prediction-y))), **_cost(start))
        folds.append(dict(count=len(test), baseline=baseline, **result))
    n = sum(f["count"] for f in folds)
    success = sum(f["result"]["status"] == "VALIDATED" for f in folds)
    scores = {k: sum(f["count"]*f["baseline"][k]["mae"] for f in folds)/n
              for k in ("science", "linear", "pchip")}
    if all("mae" in f["result"] for f in folds):
        for k in ("smooth", "joined"):
            scores[k] = sum(f["count"]*f["result"]["mae"][k] for f in folds)/n
    return dict(rows=len(rows), scored=n, sampled_peak=max(rows, key=lambda r: r[1])[0],
                validated_folds=success, prediction_mae=scores, folds=folds)


def _witness(rows):
    start = _start()
    samples = ("sample1", "sample3_scaled")
    curves = {key: _curves(rows[key]) for key in samples}
    # Transfer is directional. No re-estimation, including amplitude, is
    # allowed on the destination. The published third sample is already scaled.
    cross = {}
    for src, dst in (samples, samples[::-1]):
        result = transfer(rows[src], rows[dst])
        if result["digest"] != transfer(rows[src], rows[dst])["digest"]:
            raise RuntimeError("whole-trace transfer failed replay")
        # Score one offer in each gap using the mean reported uncertainty
        # of its endpoints and identical assumed unit costs.
        offers = [((a[0]+b[0])/2, (a[2]+b[2])/2, 1) for a, b in zip(rows[src], rows[src][1:])]
        cross[src] = dict(destination=dst, next_offer=suggest_measurement(result["proposal"], offers),
                          result=result)
    power = {k: fit_transition(v, mode="slope") for k, v in rows.items() if k.startswith("power")}
    return dict(curves=curves, frozen_transfer=cross, noise_power=power, cost=_cost(start))


def run(directory, seeds=(42137, 26099, 77841)):
    start = _start()
    if not 1 <= len(seeds) <= 8 or len(set(seeds)) != len(seeds):
        raise ValueError("use one to eight distinct seeds")
    witness = _witness(load(directory))
    simulated = [_synthetic(s) for s in seeds]
    latent = [geometry(s) for s in seeds]
    return dict(schema=1, provenance=provenance(), witness=witness,
                simulation=simulated, geometry=latent, cost=_cost(start),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parents[1]/"data"/"rdte_iv")
    parser.add_argument("--seeds", nargs="+", type=int, default=[42137, 26099, 77841])
    args = parser.parse_args()
    print(json.dumps(run(args.data, args.seeds), sort_keys=True, allow_nan=False))
