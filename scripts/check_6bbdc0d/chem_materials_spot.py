"""Numeric spot checks of the chemistry / materials helpers against textbook values."""
import sys, json, math, itertools
import numpy as np
SRC = sys.argv[1]
sys.path.insert(0, SRC)
out = {}

# 1. monoisotopic masses used for MS/MS matching vs RDKit's table
from rdkit import Chem
import molecular_discovery as md
pt = Chem.GetPeriodicTable()
diffs = {el: abs(m - pt.GetMostCommonIsotopeMass(el)) for el, m in md._ATOMIC_MASS.items()}
out["atomic_mass_table"] = {"elements": len(diffs), "max_abs_diff_da": max(diffs.values()),
                            "worst": max(diffs, key=diffs.get), "proton_mass": md._PROTON_MASS}

# 2. isotope envelope of glucose C6H12O6 [M+H]+
import spectral_physics as sp
env = sp.isotope_envelope({"C": 6, "H": 12, "O": 6}, charge=1, max_peaks=40)
peaks = env["peaks"]
m0 = min(p["mz"] for p in peaks)
by_nominal = {}
for p in peaks:
    by_nominal[round(p["mz"] - m0)] = by_nominal.get(round(p["mz"] - m0), 0.0) + p["relative_intensity"]
ratio = by_nominal.get(1, 0) / by_nominal[0]
# independent: abundances from RDKit, first-order formula
def ab(el, mass_number):
    return pt.GetAbundanceForIsotope(el, mass_number) / 100.0
exp_ratio = 6 * ab("C", 13) / ab("C", 12) + 12 * ab("H", 2) / ab("H", 1) + 6 * ab("O", 17) / ab("O", 16)
glucose_mono = 6 * 12.0 + 12 * 1.00782503223 + 6 * 15.99491461957
out["glucose_envelope"] = {"monoisotopic_mz_module": m0, "monoisotopic_mz_expected": glucose_mono + 1.007276466621,
                           "M+1_over_M_module": ratio, "M+1_over_M_expected": exp_ratio,
                           "complete": env["complete"]}

# 3. RRKM rate vs a direct state count (no Beyer-Swinehart): small frequency set
import cid_physics as cp
react = [3000.0, 1500.0, 1200.0, 900.0, 600.0, 400.0]
ts = [2900.0, 1400.0, 1000.0, 700.0, 300.0, -500.0]   # one imaginary mode
E, E0, w = 3.0, 1.2, 0.01
k_mod = cp.rrkm_microcanonical_rate(E, E0, react, ts, bin_width_eV=w)
CM1_PER_EV = 8065.543937
h_eVs = 4.135667696e-15


def direct_levels(freqs, emax):
    """all harmonic energy levels (eV) below emax by explicit enumeration"""
    q = [f / CM1_PER_EV for f in freqs]
    levels = []
    def rec(i, e):
        if i == len(q):
            levels.append(e); return
        n = 0
        while e + n * q[i] <= emax + 1e-12:
            rec(i + 1, e + n * q[i]); n += 1
    rec(0, 0.0)
    return np.array(levels)


lr = direct_levels(react, E + 0.2)
lt = direct_levels([f for f in ts if f > 0], E - E0)
N_ts = int((lt <= E - E0).sum())
win = 0.1   # density of states from a 0.1 eV window centred on E
rho = ((lr > E - win / 2) & (lr <= E + win / 2)).sum() / win
k_direct = N_ts / (h_eVs * rho)
out["rrkm"] = {"k_module_per_s": k_mod, "k_direct_count_per_s": k_direct, "ratio": k_mod / k_direct,
               "N_ts": N_ts, "rho_per_eV": float(rho)}

# 4. materials descriptors: silicon and rock salt
import materials_features as mf
a = 5.431
si_frac = [[0, 0, 0], [0, .5, .5], [.5, 0, .5], [.5, .5, 0], [.25, .25, .25], [.25, .75, .75], [.75, .25, .75], [.75, .75, .25]]
si = {"species": ["Si"] * 8, "lattice": (np.eye(3) * a).tolist(), "fractional_positions": si_frac}
v = dict(zip(mf._FEATURES, mf.structure_features(si)))
out["silicon"] = {"density_module": v["density_g_cm3"], "density_expected": 2.329,
                  "nearest_neighbor_module": v["mean_nearest_neighbor"], "nn_expected": a * math.sqrt(3) / 4,
                  "coordination_module": v["mean_coordination"], "coordination_expected": 4}
a = 5.640
na = [[0, 0, 0], [0, .5, .5], [.5, 0, .5], [.5, .5, 0]]
cl = [[.5, 0, 0], [0, .5, 0], [0, 0, .5], [.5, .5, .5]]
nacl = {"species": ["Na"] * 4 + ["Cl"] * 4, "lattice": (np.eye(3) * a).tolist(), "fractional_positions": na + cl}
v = dict(zip(mf._FEATURES, mf.structure_features(nacl)))
out["rock_salt"] = {"density_module": v["density_g_cm3"], "density_expected": 2.165,
                    "nearest_neighbor_module": v["mean_nearest_neighbor"], "nn_expected": a / 2,
                    "coordination_module": v["mean_coordination"], "coordination_expected": 6}
print(json.dumps(out, indent=1))
json.dump(out, open(sys.argv[2], "w"), indent=1)
