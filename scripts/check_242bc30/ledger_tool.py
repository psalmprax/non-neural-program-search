"""Write or reopen a continuous-inference ledger with whichever source tree is given.

Usage: ledger_tool.py SRC record|replay LEDGER.sqlite [steps]
record: registration, then `steps` state events: observations on two experiments (exact and censored) with a
        rejuvenation after every sixth observation.
replay: rebuild the same model and reopen the ledger; print the fingerprint or the refusal.
GLIBC_TUNABLES, set by the caller, chooses which CPU-specific maths routines glibc uses.
"""
import sys, math, json, random
sys.path.insert(0, sys.argv[1])
from scientia_x.core import EvidenceLedger
from scientia_x.continuous import CorrelatedGaussianParameterBelief, ContinuousExperiment, ContinuousInferenceArchive

def model(n=256):
    low = CorrelatedGaussianParameterBelief.from_correlated_normal((-0.8, math.log(0.65)), ((0.09, 0.028), (0.028, 0.12)), particle_count=n, seed=20261209)
    high = CorrelatedGaussianParameterBelief.from_correlated_normal((0.8, math.log(0.65)), ((0.09, -0.024), (-0.024, 0.12)), particle_count=n, seed=20261210)
    wide = ContinuousExperiment("wide-range", "no censoring", 1.0, {"H_LOW": low, "H_HIGH": high})
    limited = ContinuousExperiment("detection-limited", "exact inside [-0.4, 0.4]", 0.7, {"H_LOW": low, "H_HIGH": high},
                                   lower_reporting_limit=-0.4, upper_reporting_limit=0.4)
    return {"H_LOW": 0.5, "H_HIGH": 0.5}, [wide, limited]

mode, path = sys.argv[2], sys.argv[3]
steps = int(sys.argv[4]) if len(sys.argv) > 4 else 2
prior, experiments = model()
try:
    ledger = EvidenceLedger(path)
    archive = ContinuousInferenceArchive(prior, experiments, ledger=ledger)
    if mode == "record":
        rng = random.Random(7)                       # Mersenne Twister doubles: the same on every platform
        for i in range(steps):
            which = "wide-range" if i % 2 == 0 else "detection-limited"
            archive.observe(which, round(rng.uniform(-1.3, 1.3), 3), observation_id=f"obs-{i}")
            if i % 6 == 5 and hasattr(archive, "rejuvenate_experiment"):
                archive.rejuvenate_experiment(which, seed=100 + i, moves_per_particle=4, proposal_scale=0.3)
    events = ledger.events
    versions = sorted({e.payload.get("schema_version") for e in events[1:]}) if len(events) > 1 else []
    size = sum(len(json.dumps(e.to_dict())) for e in events)
    print(json.dumps({"mode": mode, "result": "ok", "events": len(events), "state_event_schema_versions": versions,
                      "state_digest": archive.state_digest[:16], "posterior_H_HIGH": repr(archive.posterior["H_HIGH"]),
                      "ledger_json_bytes": size}))
    ledger.close()
except Exception as exc:
    print(json.dumps({"mode": mode, "result": "REFUSED", "error": f"{type(exc).__name__}: {str(exc)[:330]}"}))
