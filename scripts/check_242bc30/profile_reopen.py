"""Where the time goes when a continuous-inference ledger is reopened.

Usage: profile_reopen.py SRC LEDGER.sqlite
The ledger must have been written by ledger_tool.py: the same model is rebuilt here. Times under the profiler
are several times the plain ones; the shares are what matters.
"""
import sys, cProfile, pstats, math, io
sys.path.insert(0, sys.argv[1])
from scientia_x.core import EvidenceLedger
from scientia_x.continuous import CorrelatedGaussianParameterBelief, ContinuousExperiment, ContinuousInferenceArchive

low = CorrelatedGaussianParameterBelief.from_correlated_normal((-0.8, math.log(0.65)), ((0.09, 0.028), (0.028, 0.12)), particle_count=256, seed=20261209)
high = CorrelatedGaussianParameterBelief.from_correlated_normal((0.8, math.log(0.65)), ((0.09, -0.024), (-0.024, 0.12)), particle_count=256, seed=20261210)
experiments = [ContinuousExperiment("wide-range", "no censoring", 1.0, {"H_LOW": low, "H_HIGH": high}),
               ContinuousExperiment("detection-limited", "exact inside [-0.4, 0.4]", 0.7, {"H_LOW": low, "H_HIGH": high},
                                    lower_reporting_limit=-0.4, upper_reporting_limit=0.4)]
ledger = EvidenceLedger(sys.argv[2])
profile = cProfile.Profile()
profile.enable()
archive = ContinuousInferenceArchive({"H_LOW": 0.5, "H_HIGH": 0.5}, experiments, ledger=ledger)
profile.disable()
kinds = {}
for event in ledger.events:
    kinds[event.event_type.rsplit(".", 1)[-1]] = kinds.get(event.event_type.rsplit(".", 1)[-1], 0) + 1
print("events:", ", ".join(f"{count} {kind}" for kind, count in sorted(kinds.items())))
print("fingerprint after reopening:", archive.state_digest[:16])
text = io.StringIO()
pstats.Stats(profile, stream=text).strip_dirs().sort_stats("cumulative").print_stats(22)
print("\n".join(line[:150] for line in text.getvalue().splitlines()[2:36]))
