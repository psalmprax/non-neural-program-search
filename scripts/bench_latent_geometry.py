"""Seeded covariance-family recovery on eight sensors arranged in a cycle."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientia_x.latent_geometry import analyze


TRAIN, HELD, WIDTH = 8000, 3000, 8
EDGES = tuple((i, (i+1) % WIDTH) for i in range(WIDTH))
LOADINGS = np.linspace(.65, 1., WIDTH)
SIGNS = np.array([1., -1.] * (WIDTH//2))
TARGETS = ("independent", "local", "latent", "combined")
CONTROLS = ("shift", "two_drivers", "measured_input")


def _draw(stream, n, family, *, shifted=False):
    """All primitive sources are independent standard Gaussian draws."""
    rng = np.random.default_rng(stream)
    rows = .45 * rng.standard_normal((n, WIDTH))
    if family in ("local", "combined"):
        for i, j in EDGES:
            edge = .6 * rng.standard_normal(n)
            rows[:, i] += edge
            rows[:, j] += edge
    driver = None
    if family in ("latent", "combined", "two_drivers"):
        driver = rng.standard_normal(n)
        weights = LOADINGS * SIGNS if shifted else LOADINGS
        rows += driver[:, None] * weights
    if family == "two_drivers":
        rows += rng.standard_normal((n, 1)) * (.95 * SIGNS)
    return rows, driver


def _check_ledger(name, report):
    cost = report["cost"]
    split = 2*TRAIN//3
    measured = name == "measured_input"
    expected = dict(rows=[split, TRAIN-split, HELD], channels=WIDTH,
                    input_bytes=(TRAIN+HELD)*(WIDTH+int(measured))*8,
                    candidates=0 if measured else 4,
                    holdout_evaluations=int(bool(report["fit"])))
    if any(cost[key] != value for key, value in expected.items()):
        raise RuntimeError(f"inconsistent measurement ledger for {name}")
    if ("holdout" in report["evidence"]) != bool(cost["holdout_evaluations"]):
        raise RuntimeError(f"inconsistent holdout ledger for {name}")


def run(seed=42137):
    """Report each decision and the analyzer's CPU and wall time in microseconds."""
    streams = iter(np.random.SeedSequence(seed).spawn(11))
    reports = {}
    for family in (*TARGETS, "two_drivers"):
        train, u = _draw(next(streams), TRAIN, family)
        test, v = _draw(next(streams), HELD, family)
        reports[family] = analyze(train, test, EDGES)
        if family == "latent":
            # Reveal the exact same common drive to test measured-input veto.
            reports["measured_input"] = analyze(train, test, EDGES, shared_input=u, holdout_input=v)
        if family == "combined":
            # Keep marginal variances fixed but reverse half the loadings.
            shifted, _ = _draw(next(streams), HELD, family, shifted=True)
            reports["shift"] = analyze(train, shifted, EDGES)

    original, shifted = reports["combined"], reports["shift"]
    frozen = (bool(original["fit"]) and original["fit"] == shifted["fit"]
              and original["scores"] == shifted["scores"]
              and original["evidence"]["sha256"] != shifted["evidence"]["sha256"])
    if not frozen or shifted["reason"] != "frozen_holdout_mismatch":
        raise RuntimeError("holdout shift failed the frozen-fit control")
    if reports["measured_input"]["reason"] != "shared_input_confound":
        raise RuntimeError("measured common input was missed")
    cases = {}
    for name, result in reports.items():
        _check_ledger(name, result)
        if name in CONTROLS and result["status"] not in ("OBSTRUCTED", "UNRESOLVED"):
            raise RuntimeError(f"unexpected control acceptance for {name}")
        evidence = result["evidence"]
        cases[name] = dict(status=result["status"], family=result["family"], reason=result["reason"],
                           scores=result["scores"], holdout=evidence.get("holdout"),
                           cost=result["cost"], sha256=evidence["sha256"])
    recovered = sum(cases[k]["status"] == "VALIDATED" and cases[k]["family"] == k for k in TARGETS)
    rejected = sum(cases[k]["status"] != "VALIDATED" for k in CONTROLS)
    return dict(seed=seed, recovered=recovered, targets=len(TARGETS), rejected=rejected,
                controls=len(CONTROLS), frozen_fit=frozen, ledger_checked=True,
                cpu_us=sum(c["cost"]["cpu_us"] for c in cases.values()),
                wall_us=sum(c["cost"]["wall_us"] for c in cases.values()), cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42137)
    print(json.dumps(run(parser.parse_args().seed), sort_keys=True, allow_nan=False))
