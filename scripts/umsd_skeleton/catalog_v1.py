"""Writes src/fixtures/umsd_skeleton_catalog_v1.json: the written-catalog stratum (CAT), the three planted triples and
the control bases of Phase 0 (docs/prereg_umsd_skeleton_miner_001.md), fixed at registration.

    python3 scripts/umsd_skeleton/catalog_v1.py

Planted members are written from one form by construction; each one's source names a publication where that shape is
standard in its field. Catalog systems were chosen without regard to the other strata, whose contents were unseen.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from systems import (dim, ot_body, ph_body, poly, poly_str, record, vf_body, vf_cdims)  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "fixtures",
                   "umsd_skeleton_catalog_v1.json")
NONE = dim()
CONC = dim(N=1, L=-3)


def vf(rid, n, eqs, *, field, source, stratum, variables, dims, results=None, note=None):
    ps = [poly(e, n) for e in eqs]
    return record(rid, "VF", n, vf_body(ps), field=field, source=source, stratum=stratum, variables=variables,
                  dims=dims, cdims=vf_cdims(ps, dims) if dims else None, results=results, note=note)


def fam(rid, n, gens, *, field, source, stratum="CAT", variables=None):
    return record(rid, "IF", n, ";".join(poly_str(poly(g, n)) for g in gens), field=field, source=source,
                  stratum=stratum, variables=variables)


def ph(rid, n, rows, *, field, source, stratum="CAT", variables=None, note=None):
    return record(rid, "PH", n, ph_body(rows), field=field, source=source, stratum=stratum, variables=variables,
                  note=note)


def ot(rid, table, *, field, source):
    return record(rid, "OT", len(table), ot_body(table), field=field, source=source, stratum="CAT")


def build():
    recs = []
    # ----------------------------------------------------------------- CAT: vector fields (4)
    recs.append(vf("CAT-VF-1", 2, [{"x1^1": 1}, {"x0^1": -4, "x1^1": "-1/2"}], field="physics",
                   source="Damped mass-spring oscillator, k/m = 4, c/m = 1/2 (Strogatz 1994, Nonlinear Dynamics and Chaos, ch. 5)",
                   stratum="CAT", variables=["x", "v"], dims=[dim(L=1), dim(L=1, T=-1)],
                   results={"equilibria": [["0", "0"]]}))
    recs.append(vf("CAT-VF-2", 2, [{"x1^1": 1}, {"x0^1": -16, "x1^1": "-1/2"}], field="electronics",
                   source="Series RLC circuit, R = 1/4 ohm, L = 1/2 H, C = 1/8 F (Horowitz and Hill 2015, The Art of Electronics, ch. 1)",
                   stratum="CAT", variables=["q", "i"], dims=[dim(I=1, T=1), dim(I=1)],
                   results={"equilibria": [["0", "0"]]}))
    recs.append(vf("CAT-VF-3", 2, [{"x0^1": -1, "x1^1": "1/10", "x0^2*x1^1": 1},
                                   {"": "1/2", "x1^1": "-1/10", "x0^2*x1^1": -1}], field="chemistry",
                   source="Sel'kov glycolysis model, a = 1/10, b = 1/2 (Sel'kov 1968, Eur. J. Biochem. 4:79)",
                   stratum="CAT", variables=["ADP", "F6P"], dims=[CONC, CONC],
                   results={"equilibria": [["1/2", "10/7"]]}))
    recs.append(vf("CAT-VF-4", 2, [{"": "1/2", "x0^1": 1, "x0^3": "-1/3", "x1^1": -1},
                                   {"": "7/125", "x0^1": "2/25", "x1^1": "-8/125"}], field="neuroscience",
                   source="FitzHugh-Nagumo model, a = 7/10, b = 4/5, epsilon = 2/25, I = 1/2 (FitzHugh 1961, Biophys. J. 1:445)",
                   stratum="CAT", variables=["v", "w"], dims=[NONE, NONE]))
    # ----------------------------------------------------------------- CAT: invariant families (4 + 4 fallback)
    recs.append(fam("CAT-IF-1", 2, [{"x0^2": 4, "x1^2": 1}], field="physics",
                    source="Energy of a mass-spring oscillator, k = 4, m = 1 (any mechanics text)", variables=["x", "v"]))
    recs.append(fam("CAT-IF-2", 3, [{"x0^1": 1, "x2^1": 1}, {"x1^1": 1, "x2^1": 2}], field="chemistry",
                    source="Atom conservation for A + 2B -> C (any kinetics text)", variables=["A", "B", "C"]))
    recs.append(fam("CAT-IF-3", 3, [{"x0^2": 1, "x1^2": 2, "x2^2": 3}, {"x0^2": 1, "x1^2": 4, "x2^2": 9}],
                    field="physics", source="Euler's free rigid body, moments 1, 2, 3: energy and angular momentum (Goldstein, Classical Mechanics, ch. 5)",
                    variables=["w1", "w2", "w3"]))
    recs.append(fam("CAT-IF-4", 2, [{"x1^2": 2, "x0^2": 2, "x0^4": 1}], field="physics",
                    source="Energy of the undamped Duffing oscillator x'' = -x - x^3 (Strogatz 1994, sec. 6.5)",
                    variables=["x", "v"]))
    recs.append(fam("CAT-IF-5", 2, [{"x1^2": 1, "x0^2": 16}], field="electronics", stratum="CAT-FALLBACK",
                    source="Energy of an LC circuit, L = 1/2 H, C = 1/8 F (any circuits text)", variables=["q", "i"]))
    recs.append(fam("CAT-IF-6", 2, [{"x0^1": 1, "x1^1": 2}], field="chemistry", stratum="CAT-FALLBACK",
                    source="Atom conservation for 2A <-> B (any kinetics text)", variables=["A", "B"]))
    recs.append(fam("CAT-IF-7", 2, [{"x0^1": 1, "x1^1": 3}], field="physics", stratum="CAT-FALLBACK",
                    source="Momentum of two particles of mass 1 and 3 (any mechanics text)", variables=["v1", "v2"]))
    recs.append(fam("CAT-IF-8", 4, [{"x0^1": 1, "x2^1": 1}, {"x1^1": 1, "x2^1": 1}, {"x0^1": 1, "x3^1": 1}],
                    field="chemistry", stratum="CAT-FALLBACK", source="Conservation for A + B -> C + D (any kinetics text)",
                    variables=["A", "B", "C", "D"]))
    # ----------------------------------------------------------------- CAT: polyhedra (6); rows a.x <= b
    recs.append(ph("CAT-PH-1", 2, [((-1, 0), 0), ((0, -1), 0), ((3, 2), 12), ((1, 0), 3)], field="social",
                   source="Two-product production plan (Hillier and Lieberman, Introduction to Operations Research, ch. 3)",
                   variables=["product1", "product2"]))
    recs.append(ph("CAT-PH-2", 3, [((-1, 0, 0), 0), ((0, -1, 0), 0), ((0, 0, -1), 0), ((1, 0, 1), 2), ((-1, 0, -1), -2),
                                   ((0, 1, 1), 3), ((0, -1, -1), -3)], field="chemistry",
                   source="Stoichiometric compatibility class of A + B <-> C with totals 2 and 3 (Feinberg 2019, Foundations of Chemical Reaction Network Theory, ch. 3)",
                   variables=["A", "B", "C"]))
    recs.append(ph("CAT-PH-3", 3, [((-1, 0, 0), 0), ((0, -1, 0), 0), ((0, 0, -1), 0), ((1, 1, 1), 1), ((0, 0, 1), "1/2")],
                   field="epidemiology", source="SIR state simplex with at most half the population removed (Keeling and Rohani 2008, Modeling Infectious Diseases, ch. 2)",
                   variables=["S", "I", "R"]))
    recs.append(ph("CAT-PH-4", 2, [((-1, 0), 0), ((1, 0), 10), ((0, -1), 2), ((0, 1), 2)], field="physics",
                   source="Phase-space box of a particle confined to 0 <= x <= 10 with |v| <= 2 (any mechanics text)",
                   variables=["x", "v"]))
    recs.append(ph("CAT-PH-5", 2, [((-1, 0), 0), ((0, -1), 0), ((1, 0), 5), ((0, 1), 12), ((2, 1), 20)],
                   field="electronics", source="Safe operating area: current <= 5, voltage <= 12, u + 2i <= 20 (datasheet-style limits)",
                   variables=["i", "u"]))
    recs.append(ph("CAT-PH-6", 2, [((-1, 0), 0), ((0, -1), 0), ((1, 2), 100)], field="ecology",
                   source="Two species sharing one resource with per-capita use 1 and 2, total 100 (Tilman 1982, Resource Competition and Community Structure)",
                   variables=["N1", "N2"]))
    # ----------------------------------------------------------------- CAT: operation tables (6)
    recs.append(ot("CAT-OT-1", [[(a + b) % 3 for b in range(3)] for a in range(3)], field="number theory",
                   source="Addition modulo 3"))
    rps = [[0, 1, 0], [1, 1, 2], [0, 2, 2]]   # rock 0, paper 1, scissors 2: the winner of each pair
    recs.append(ot("CAT-OT-2", rps, field="game theory", source="Rock-paper-scissors winner operation"))
    recs.append(ot("CAT-OT-3", [[a for _ in range(3)] for a in range(3)], field="semigroup theory",
                   source="Left-zero semigroup on three elements"))
    recs.append(ot("CAT-OT-4", [[1, 1], [0, 1]], field="logic", source="Boolean implication"))
    recs.append(ot("CAT-OT-5", [[max(a, b) for b in range(3)] for a in range(3)], field="order theory",
                   source="Join (maximum) on the chain 0 < 1 < 2"))
    recs.append(ot("CAT-OT-6", [[(a * b) % 4 for b in range(4)] for a in range(4)], field="number theory",
                   source="Multiplication modulo 4"))
    # ----------------------------------------------------------------- planted triples (named before the draw)
    sir = [{"x0^1*x1^1": "-3/10"}, {"x0^1*x1^1": "3/10", "x1^1": "-1/10"}, {"x1^1": "1/10"}]
    sir_results = {"invariants": ["1/1*x0^1|1/1*x1^1|1/1*x2^1"], "equilibria": [["1", "0", "0"], ["0", "0", "1"]]}
    planted_note = "planted: written from one form by construction; the source names a field where this shape is standard"
    recs.append(vf("PL-SIR-1", 3, sir, field="epidemiology", stratum="PLANTED", variables=["S", "I", "R"],
                   dims=[NONE, NONE, NONE], results=sir_results, note=planted_note,
                   source="SIR epidemic model (Kermack and McKendrick 1927, Proc. R. Soc. A 115:700)"))
    recs.append(vf("PL-SIR-2", 3, sir, field="chemistry", stratum="PLANTED", variables=["A", "B", "C"],
                   dims=[CONC, CONC, CONC], results=sir_results, note=planted_note,
                   source="Autocatalysis A + B -> 2B with decay B -> C under mass action (Espenson 1995, Chemical Kinetics and Reaction Mechanisms)"))
    recs.append(vf("PL-SIR-3", 3, sir, field="social", stratum="PLANTED", variables=["susceptible", "adopters", "removed"],
                   dims=[NONE, NONE, NONE], results=sir_results, note=planted_note,
                   source="Spread of ideas as an epidemic (Goffman and Newill 1964, Nature 204:225)"))
    sn = [{"": -1, "x0^2": 1}]
    sn_results = {"equilibria": [["1"], ["-1"]]}
    recs.append(vf("PL-SN-1", 1, sn, field="physics", stratum="PLANTED", variables=["x"], dims=[dim(L=1)],
                   results=sn_results, note=planted_note,
                   source="Overdamped particle in the potential V = x - x^3/3, the saddle-node normal form (Strogatz 1994, sec. 3.1)"))
    recs.append(vf("PL-SN-2", 1, sn, field="chemistry", stratum="PLANTED", variables=["X"], dims=[CONC],
                   results=sn_results, note=planted_note,
                   source="Cubic autocatalysis 2X -> 3X with constant outflow (Gray and Scott 1990, Chemical Oscillations and Instabilities)"))
    recs.append(vf("PL-SN-3", 1, sn, field="neuroscience", stratum="PLANTED", variables=["v"], dims=[NONE],
                   results=sn_results, note=planted_note,
                   source="Quadratic integrate-and-fire neuron below threshold, v' = v^2 + I, I = -1 (Ermentrout and Kopell 1986, SIAM J. Appl. Math. 46:233)"))
    poly3 = [((-1, 0), 0), ((0, -1), 0), ((1, 0), 2), ((1, 2), 4)]
    recs.append(ph("PL-PH-1", 2, poly3, field="social", stratum="PLANTED", note=planted_note, variables=["a", "b"],
                   source="Production-planning feasible region (Dantzig 1963, Linear Programming and Extensions, ch. 3)"))
    recs.append(ph("PL-PH-2", 2, poly3, field="ecology", stratum="PLANTED", note=planted_note, variables=["food1", "food2"],
                   source="Diet selection as a linear program (Belovsky 1978, Theor. Popul. Biol. 14:105)"))
    recs.append(ph("PL-PH-3", 2, poly3, field="electronics", stratum="PLANTED", note=planted_note, variables=["load1", "load2"],
                   source="Two loads under current and power limits as linear constraints (Boyd and Vandenberghe 2004, Convex Optimization, ch. 4)"))
    # ----------------------------------------------------------------- control bases (kind-shuffle twins are made at the draw)
    cb = [
        ("CB-1", [{"x1^1": 1}, {"x0^1": -9, "x1^1": "-1/5"}], ["x", "v"], [dim(L=1), dim(L=1, T=-1)], "physics"),
        ("CB-2", [{"x1^1": 1}, {"x0^1": -25, "x1^1": "-1/10"}], ["q", "i"], [dim(I=1, T=1), dim(I=1)], "electronics"),
        ("CB-3", [{"x1^1": 1}, {"x0^1": -4, "x0^3": "2/3"}], ["theta", "omega"], [NONE, dim(T=-1)], "physics"),
        ("CB-4", [{"": 1, "x0^1": -1, "x0^1*x1^1": "-1/2"}, {"x1^1": -1, "x0^1*x1^1": "1/4"}], ["c", "T"],
         [CONC, dim(K=1)], "chemistry"),
        ("CB-5", [{"x0^1": "1/2", "x0^1*x1^1": "-1/100"}, {"x0^1*x1^1": "1/50", "x1^1": "-1/3"}], ["B", "N"],
         [dim(M=1), NONE], "ecology"),
        ("CB-6", [{"x0^1": "-1/2", "x1^1": 1}, {"x1^1": "-1/5"}], ["h", "m"], [dim(K=1), dim(M=1, L=-3)], "physics"),
        ("CB-7", [{"x0^1": "-1/2", "x1^1": 1}, {"x1^1": -1}], ["v", "a"], [dim(L=1, T=-1), dim(L=1, T=-2)], "physics"),
        ("CB-8", [{"x0^1": "-1/2"}, {"x0^1": "1/10", "x1^1": "-1/5"}], ["gut", "plasma"], [dim(M=1), dim(M=1, L=-3)],
         "pharmacology"),
        ("CB-9", [{"x1^1": "1/4", "x0^1": "-1/2"}, {"x1^1": -1}], ["h", "q"], [dim(L=1), dim(L=3, T=-1)], "engineering"),
        ("CB-10", [{"x1^1": 2}, {"x0^1": "-1/3", "x1^1": "-1/4"}], ["u", "i"], [dim(M=1, L=2, T=-3, I=-1), dim(I=1)],
         "electronics"),
    ]
    for rid, eqs, names, dims, field in cb:
        recs.append(vf(rid, 2, eqs, field=field, stratum="CONTROL-BASE", variables=names, dims=dims,
                       source=f"Control base {rid}: heterogeneous dimensions, written for the kind-shuffle control"))
    return {"catalog": "UMSD-SKELETON-CATALOG-001", "version": 1, "written": "2026-12-22",
            "note": "CAT stratum, planted triples and control bases of Phase 0; fixed at registration.",
            "records": recs}


if __name__ == "__main__":
    doc = build()
    with open(OUT, "w") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    print(len(doc["records"]), "records ->", os.path.relpath(OUT))
