"""Field-by-field comparison of stored and reloaded state in a continuous-inference ledger.

Usage: replay_fields.py SRC WORKDIR
SRC is the src directory of the commit to examine. Written for pull request head 242bc30, whose replay failed with
"continuous posterior replay mismatch at event 3"; it also runs on the repaired code.

The script repeats the failing test's scenario (two observations, one per experiment). For every observation event
it compares
  A  the state the writing process held after the event,
  B  the state stored in the event (for the repaired code, which records only the posterior and the new weights,
     the state rebuilt from them and from the state before),
  C  that state after it has been loaded with from_dict and written out again with to_dict,
and three fingerprints: the one recorded in the event, and those of B and C recomputed here.
"""
import sys, os, json, math, hashlib, struct
sys.path.insert(0, sys.argv[1])
from scientia_x import (ContinuousExperiment, ContinuousInferenceArchive, CorrelatedGaussianParameterBelief, EvidenceLedger)

def make_experiments(n=256):
    low = CorrelatedGaussianParameterBelief.from_correlated_normal((-0.8, math.log(0.65)), ((0.09, 0.028), (0.028, 0.12)), particle_count=n, seed=101)
    high = CorrelatedGaussianParameterBelief.from_correlated_normal((0.8, math.log(0.65)), ((0.09, -0.024), (-0.024, 0.12)), particle_count=n, seed=202)
    wide = ContinuousExperiment("wide", "Uncensored scalar Gaussian observation", 1.0, {"H_LOW": low, "H_HIGH": high})
    limited = ContinuousExperiment("limited", "Exact only inside the instrument's detection range", 0.7, {"H_LOW": low, "H_HIGH": high},
                                   lower_reporting_limit=-0.4, upper_reporting_limit=0.4)
    return wide, limited

def state_of(archive):
    return {"posterior": dict(archive._posterior), "experiments": {k: v.to_dict() for k, v in sorted(archive._experiments.items())}}

def digest_like_archive(state):
    payload = {"posterior": state["posterior"], "experiments": [state["experiments"][k] for k in sorted(state["experiments"])]}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()

def differences(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            yield (path, f"keys {sorted(set(a) ^ set(b))}", None); return
        for k in a: yield from differences(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            yield (path, f"length {len(a)} vs {len(b)}", None); return
        for i, (x, y) in enumerate(zip(a, b)): yield from differences(x, y, f"{path}[{i}]")
    elif a != b or type(a) is not type(b):
        yield (path, a, b)

def ulps(x, y):
    return abs(struct.unpack("<q", struct.pack("<d", x))[0] - struct.unpack("<q", struct.pack("<d", y))[0])

def summarise(label, a, b):
    diffs = list(differences(a, b))
    if not diffs:
        print(f"    {label}: identical"); return
    by_field = {}
    for path, x, y in diffs:
        field = path.split("[")[0]
        by_field.setdefault(field, []).append((path, x, y))
    print(f"    {label}: {len(diffs)} values differ")
    for field, rows in by_field.items():
        numeric = [(p, x, y) for p, x, y in rows if isinstance(x, float) and isinstance(y, float)]
        worst = max((ulps(x, y) for _, x, y in numeric), default=None)
        p, x, y = rows[0]
        print(f"      {field}: {len(rows)} values, largest gap {worst} units in the last place; first: {p} {x!r} vs {y!r}")

path = os.path.join(sys.argv[2], "diag.sqlite3")
if os.path.exists(path): os.remove(path)
prior = {"H_LOW": 0.5, "H_HIGH": 0.5}
ledger = EvidenceLedger(path)
archive = ContinuousInferenceArchive(prior, make_experiments(), ledger=ledger)
live = {}
archive.observe("wide", 0.15, observation_id="exact-001"); live[2] = state_of(archive)
archive.observe("limited", 1.2, observation_id="censored-001"); live[3] = state_of(archive)
events = ledger.events
ledger.close()

previous = {"posterior": dict(prior), "experiments": {e.experiment_id: e.to_dict() for e in make_experiments()}}
for event in events:
    payload = json.loads(json.dumps(event.payload, default=lambda o: dict(o) if hasattr(o, "keys") else list(o)))
    print(f"event {event.sequence}: {event.event_type}")
    if "state_after" not in payload:
        continue
    A = live[event.sequence]
    recorded = payload["state_after"]
    if "experiments" in recorded:                    # 242bc30: the whole experiment map in every event
        B = recorded
    else:                                            # repaired code: the posterior and the new weights only
        # Everything else follows from the state before and the measurement. The summary numbers are not
        # recorded, so the ones shown for B are those the loader computes.
        experiment_id = payload["experiment_id"]
        experiment = json.loads(json.dumps(previous["experiments"][experiment_id]))
        for hypothesis_id, belief in experiment["likelihood_beliefs"].items():
            belief["weights"] = recorded["weights"][hypothesis_id]
            belief["conditioning_history"] = belief["conditioning_history"] + [payload["measurement"]]
        experiment = ContinuousExperiment.from_dict(experiment).to_dict()
        for hypothesis_id, belief in experiment["likelihood_beliefs"].items():
            assert belief["weights"] == recorded["weights"][hypothesis_id], "loading changed the recorded weights"
        B = {"posterior": recorded["posterior"], "experiments": dict(previous["experiments"])}
        B["experiments"][experiment_id] = experiment
    previous = B
    C = {"posterior": B["posterior"], "experiments": {k: ContinuousExperiment.from_dict(v).to_dict() for k, v in B["experiments"].items()}}
    print(f"    experiment observed: {payload['experiment_id']}")
    summarise("A (writer's state) against B (state from the event)", A, B)
    summarise("B against C (B loaded and written out again)", B, C)
    for exp_id, exp in B["experiments"].items():
        for hyp, belief in exp["likelihood_beliefs"].items():
            total = math.fsum(belief["weights"])
            print(f"      stored weights of {exp_id}/{hyp}: sum = {total!r}  (1.0 exactly: {total == 1.0}; history length {len(belief['conditioning_history'])})")
    print(f"    fingerprint recorded in the event : {payload['state_digest_after'][:16]}")
    print(f"    fingerprint of A                  : {digest_like_archive(A)[:16]}")
    print(f"    fingerprint of B                  : {digest_like_archive(B)[:16]}")
    print(f"    fingerprint of C                  : {digest_like_archive(C)[:16]}")
