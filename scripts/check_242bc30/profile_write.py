"""Where the time goes when a continuous-inference archive writes observations.

Usage: profile_write.py SRC OBSERVATIONS
"""
import sys, cProfile, pstats, math, random, os, tempfile
sys.path.insert(0, sys.argv[1])
from scientia_x.core import EvidenceLedger
from scientia_x.continuous import CorrelatedGaussianParameterBelief, ContinuousExperiment, ContinuousInferenceArchive
low = CorrelatedGaussianParameterBelief.from_correlated_normal((-0.8, math.log(0.65)), ((0.09, 0.028), (0.028, 0.12)), particle_count=256, seed=20261209)
high = CorrelatedGaussianParameterBelief.from_correlated_normal((0.8, math.log(0.65)), ((0.09, -0.024), (-0.024, 0.12)), particle_count=256, seed=20261210)
exps = [ContinuousExperiment("wide-range", "", 1.0, {"H_LOW": low, "H_HIGH": high}),
        ContinuousExperiment("detection-limited", "", 0.7, {"H_LOW": low, "H_HIGH": high}, lower_reporting_limit=-0.4, upper_reporting_limit=0.4)]
path = os.path.join(tempfile.mkdtemp(), "p.sqlite")
ledger = EvidenceLedger(path)
archive = ContinuousInferenceArchive({"H_LOW": 0.5, "H_HIGH": 0.5}, exps, ledger=ledger)
rng = random.Random(7)
def run(n):
    for i in range(n):
        archive.observe("wide-range" if i % 2 == 0 else "detection-limited", round(rng.uniform(-1.3, 1.3), 3), observation_id=f"obs-{i}")
pr = cProfile.Profile(); pr.enable(); run(int(sys.argv[2])); pr.disable()
st = pstats.Stats(pr); st.sort_stats("cumulative")
import io; s = io.StringIO(); pstats.Stats(pr, stream=s).strip_dirs().sort_stats("cumulative").print_stats(16); print("\n".join(l[:150] for l in s.getvalue().splitlines()[4:34]))
