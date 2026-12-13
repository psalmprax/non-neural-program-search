"""VTX-18. Can proved device responses explain synthetic readout residuals?

All settings and readings are dimensionless signed integers. A successful
fit establishes compatibility with these examples. Causation is untested.
"""

from itertools import product
from random import Random

from .api import Evidence
from .portfolio import DiscoveryBudget
from .proposers import DiscoveryProblem
from .representation_evolution import evolve, verify_evolution
from .self_improvement import Generation, Task


def _dataset(seed):
    rng = Random(seed)
    names = ("field", "gain")
    # Sample without replacement in every quadrant, across all splits.
    pools = [[(i*x, j*y) for x, y in product(range(1, 13), repeat=2)]
             for i, j in product((-1, 1), repeat=2)]
    for pool in pools:
        rng.shuffle(pool)

    def task(label, readout, reference=None, *, shift=0):
        def split(tag, count, offset):
            points = [pool.pop() for pool in pools for _ in range(count)]
            rows = tuple(dict(zip(names, p)) for p in points)
            targets = tuple(readout(*p) + offset for p in points)
            return DiscoveryProblem(f"{label}-{tag}", names, rows, targets)

        return Task(split("train", 3, 0), Evidence(split("test", 2, shift), reference=reference))

    def response(field, gain):
        return 2*(field**2 + gain) - 3

    def pickup(field, gain):
        return response(field, gain)*gain + 4

    field, gain = ("var", "field"), ("var", "gain")
    nonlinear = ("add", ("mul", field, field), gain)
    response_ref = ("sub", ("mul", ("const", 2), nonlinear), ("const", 3))
    pickup_ref = ("add", ("mul", response_ref, gain), ("const", 4))
    rounds = (
        Generation((task("device", response, response_ref),),
                   (task("promotion-1", lambda f, g: (response(f, g)*g)**2 + 9),)),
        Generation((task("readout", pickup, pickup_ref),),
                   (task("promotion-2", lambda f, g: (pickup(f, g)*f)**2 + 3),)),
    )
    # Withhold audit references. The shift violates a frozen, otherwise
    # cold-solvable calibration on every held-out point of the last case.
    def interference(f, g):
        return 5*f*g + 7

    audit = (
        task("interference", interference),
        task("gain-coupling", lambda f, g: 7*response(f, g)*g - 5),
        task("field-coupling", lambda f, g: 11 - 3*pickup(f, g)*f),
        task("readout-residual", lambda f, g: 2*(pickup(f, g) + g)**2 - 7),
        task("shift", interference, shift=1),
    )
    return rounds, audit


def _arm(result):
    statuses = {row["task"].removesuffix("-train"): row["status"] for row in result["rows"]}
    control = statuses.pop("shift")
    return dict(solved=sum(s == "VALIDATED" for s in statuses.values()), total=len(statuses),
                statuses=statuses, anomaly_control=control,
                coordinate_trials=result["coordinate_trials"])


def run(seed=18, verify=True):
    """Run two bounded generations and optionally reconstruct every decision."""
    if type(seed) is not int or type(verify) is not bool:
        raise ValueError("expected an integer seed and boolean verify")
    data = _dataset(seed)
    experiment = evolve(*data, budget=DiscoveryBudget(max_queries=0, transfer_attempts=64))
    replayed = (verify_evolution(experiment.archive, experiment.digest, *_dataset(seed))
                if verify else None)
    audit = experiment.audit
    arms = {key: _arm(audit[key]) for key in ("baseline", "memory_only", "routing_only", "final")}
    arms["fixed_edits"] = _arm(audit["fixed_edits"]["baseline"])
    return dict(seed=seed, replayed=replayed, arms=arms,
                promoted=sum(step["promoted"] for step in experiment.history),
                proved_sources=len(experiment.policy.sources),
                curve=[point["solved"] for point in audit["curve"]])
