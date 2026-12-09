"""A tight particle cloud and an observation far from it: large log terms with weights that stay spread out.
How far apart are the writer's weights and weights recomputed under one-unit-in-the-last-place noise?"""
import sys, math, json
sys.path.insert(0, sys.argv[1])
import scientia_x.continuous as C
from scientia_x import ContinuousExperiment, ContinuousInferenceArchive, CorrelatedGaussianParameterBelief, EvidenceLedger

def tight(center, seed):
    return CorrelatedGaussianParameterBelief.from_correlated_normal((center, 0.0), ((1e-10, 0.0), (0.0, 1e-10)), particle_count=64, seed=seed)
def experiments():
    return [ContinuousExperiment("wide", "tight cloud", 1.0, {"H_LOW": tight(0.0, 1), "H_HIGH": tight(0.3, 2)})]
def run(value):
    ledger = EvidenceLedger()
    archive = ContinuousInferenceArchive({"H_LOW": 0.5, "H_HIGH": 0.5}, experiments(), ledger=ledger)
    snap = archive.observe("wide", value, observation_id="far")
    out = (dict(archive.posterior), {h: b.weights for h, b in archive.experiments["wide"].likelihood_beliefs.items()}, snap.log_evidence,
           {h: b.effective_sample_size for h, b in archive.experiments["wide"].likelihood_beliefs.items()})
    ledger.close()
    return out
original = C._measurement_log_likelihood
def noisy(m, mean, ls):
    v = original(m, mean, ls)
    return math.nextafter(v, math.inf if int(abs(mean) * 1e9) % 2 == 0 else -math.inf) if math.isfinite(v) else v
for value in (5.0, 100.0, 1000.0, 30000.0):
    C._measurement_log_likelihood = original
    post_a, w_a, logev, ess = run(value)
    C._measurement_log_likelihood = noisy
    post_b, w_b, _, _ = run(value)
    tv = {h: 0.5 * math.fsum(abs(x - y) for x, y in zip(w_a[h], w_b[h])) for h in w_a}
    rel = {h: (abs(post_a[h] - post_b[h]) / max(post_a[h], post_b[h]) if max(post_a[h], post_b[h]) > 0 else 0.0) for h in post_a}
    print(json.dumps({"observation": value, "log_evidence": round(logev, 1), "effective_sample_size": {h: round(v, 1) for h, v in ess.items()},
                      "weights_total_variation": {h: float(f"{v:.2e}") for h, v in tv.items()},
                      "posterior": {h: float(f"{v:.3e}") for h, v in post_a.items()},
                      "posterior_relative_difference": {h: float(f"{v:.2e}") for h, v in rel.items()},
                      "scaled_tolerance": float(f"{C.REPLAY_TOLERANCE * (1 + abs(logev)):.2e}")}))
