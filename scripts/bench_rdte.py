"""Seeded exact-coordinate recovery beyond the AXIOM-X direction catalogue.

All solvers receive the same 12 observations. The dense cubic basis has 20
coefficients, so the dense baseline cannot identify a unique unrestricted fit.
CPU includes fitting and verification. Generation time is excluded.
"""

import argparse
from itertools import product
import json
from pathlib import Path
from random import Random
import sys
from time import process_time_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientia_x import axiom_quotient as quotient
from scientia_x import rdte


_AXES = tuple(
    tuple(d if i == j else 0 for j in range(3)) for i in range(3) for d in (1, 2, 3)
)
DESIGN = ((0, 0, 0), *_AXES, (1, 1, 1), (-1, 2, 3))
EVALUATION = tuple((i + 5, j + 7, k + 9) for i, j, k in product(range(4), repeat=3)
                   if i + j + k <= 3)
OUTCOMES = {"EVALUATION_MATCH": "matches", "ABSTAIN": "abstentions",
            "TRAINING_MISMATCH": "mismatches", "EVALUATION_MISMATCH": "mismatches"}


def _targets(seed):
    rng = Random(seed)
    for _ in range(50):
        while True:
            raw = tuple(rng.randint(-9, 9) for _ in range(3))
            direction = quotient.canonical(raw)
            if direction and direction not in quotient.DIRECTIONS:
                break
        # Preserve the pilot's raw polynomial while naming a primitive direction.
        scale = next(a // b for a, b in zip(raw, direction) if b)
        coefficients = [rng.randint(-9, 9) for _ in range(3)] + [rng.choice((-7, -5, 2, 3))]
        yield direction, tuple(c * scale**i for i, c in enumerate(coefficients))


def _rows(points, direction, coefficients, control):
    a, b, c, d = coefficients
    for point in points:
        x, y, z = point
        t = sum(v*p for v, p in zip(direction, point))
        # The control agrees on every axis and fails on the mixed probes.
        yield point, a + t*(b + t*(c + t*d)) + (x*y*z if control else 0)


def run(seed=13981):
    targets = tuple(_targets(seed))
    arms = {}
    for arm in ("dense", "direct_ridge", "rdte"):
        counts = {prefix + kind: 0 for prefix in ("", "control_") for kind in OUTCOMES.values()}
        elapsed = 0
        for direction, coefficients in targets:
            for control in (False, True):
                training = tuple(_rows(DESIGN, direction, coefficients, control))
                evaluation = tuple(_rows(EVALUATION, direction, coefficients, control))
                start = process_time_ns()
                if arm == "rdte":
                    report = rdte.recover(training)
                    outcome = rdte.verify(report, training, evaluation)
                else:
                    report = quotient.solve(training, arm)
                    outcome = quotient.verify(report, training, evaluation)
                elapsed += process_time_ns() - start
                if report["status"] not in {"CONSISTENT", "INCONSISTENT", "AMBIGUOUS"}:
                    raise RuntimeError(f"{arm} did not complete the trial ({report['status']})")
                counts[("control_" if control else "") + OUTCOMES[outcome]] += 1
        arms[arm] = dict(counts, cpu_us=elapsed // 1000)
    return dict(seed=seed, targets=len(targets), controls=len(targets), arms=arms,
                measurements=len(DESIGN), heldout=len(EVALUATION),
                catalogue_size=len(quotient.DIRECTIONS), dense_terms=len(quotient.MONOMIALS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=13981)
    print(json.dumps(run(parser.parse_args().seed), sort_keys=True))
