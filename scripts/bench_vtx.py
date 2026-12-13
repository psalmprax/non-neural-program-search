"""VTX pilot. Keep algebra, synthetic controls and external measurements separate."""

import argparse
from dataclasses import replace
import json
from math import pi, sqrt
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, rdte, replay
from scientia_x.representation_evolution import Policy
from scientia_x.stochastic_acquisition import Model, plan
from scientia_x.verification import verify_polynomial_equivalence


C = 299_792_458
G = 6.67430e-11
# Diameter and height in feet. The two sources disagree about the envelope.
GEOMETRIES = {"national_register": (43, 33), "huntington": (55, 38)}


def algebra():
    """Certificate of implication and a dimensionally consistent wrong alternative."""
    energy, frequency, period, h = (("var", n) for n in "EfTh")
    product = ("mul", energy, period)
    residual = ("add", ("mul", period, ("sub", energy, ("mul", h, frequency))),
                ("mul", h, ("sub", ("mul", frequency, period), ("const", 1))))

    def check(rhs):
        return verify_polynomial_equivalence(("sub", product, rhs), residual,
                                             variables=tuple("EfTh"))

    result = check(h)
    # Exponents in length, mass, time. No other base dimensions enter.
    dims = {"E": (2, 1, -2), "T": (0, 0, 1), "f": (0, 0, -1), "h": (2, 1, -1)}
    def units(factors):
        return tuple(map(sum, zip(*(dims[x] for x in factors))))

    return dict(identity=result.status, certificate=result.certificate_digest,
                dimensional_check=(units("fT") == (0, 0, 0) and units("hf") == dims["E"]
                                   and units("ET") == dims["h"]),
                doubled_h_control=check(("mul", ("const", 2), h)).status,
                # One physical period contains one cycle, two periods contain two.
                same_oscillator=[dict(hz=2, period_s=0.5, elapsed_s=t, cycles=2*t) for t in (1, 2)])


def field_energy():
    """In vacuum, 2u/epsilon_0 = E^2 + (cB)^2 in squared electric-field units."""
    names = ("electric", "scaled_magnetic")

    def samples(tag, points, delta=0):
        rows = tuple(dict(zip(names, pt)) for pt in points)
        return DiscoveryProblem(tag, names, rows, tuple(a*a+b*b+delta for a, b in points))

    training = samples("vacuum", rdte.design(2))
    x, z = (("var", name) for name in names)
    reference = ("add", ("mul", x, x), ("mul", z, z))
    points = ((-5, 6), (0, 7), (4, -4), (7, 0), (3, 5))
    evidence = Evidence(samples("held-out", points), reference=reference)
    policy, budget = Policy(), DiscoveryBudget(max_queries=0)
    result = policy.solve(training, budget, evidence)
    if result.status != "VALIDATED" or not replay(training, evidence, result.certificate, result.digest):
        raise RuntimeError(f"field-energy fit or replay failed ({result.status})")
    transformation = result.candidate["parameters"]["transformation"]
    # Negative control is a separate run. No retry or learning from a failed grade.
    control = policy.solve(training, budget, Evidence(samples("offset", points, 1)))
    return dict(training=len(training.train_x), heldout=len(points), status=result.status,
                strategy=result.candidate["strategy"], formula=result.candidate["formula"],
                proof=result.validation["proof"], replayed=True, power=transformation["power"],
                direction=transformation["direction"], offset_control=control.status)


def clock_control():
    """Compare two published corrected summaries separately in the authors' sign convention.

    Bothwell et al., arXiv:2109.12238, pages 5–6. No raw-data reanalysis.
    """
    prediction = -9.80665e-3 / C**2  # fractional shift per mm, standard gravity
    measurements = (("intra_cloud", -9.8e-20, 2.3e-20), ("two_regions", -1.28e-19, 0.27e-19))
    return dict(predicted_per_mm=prediction, source="https://arxiv.org/pdf/2109.12238",
                comparisons=[dict(method=name, measured_per_mm=value, uncertainty_per_mm=unc,
                                  residual_in_uncertainties=(value-prediction)/unc)
                             for name, value, unc in measurements])


def diagnostics(cost):
    """Toy decision between a device-specific shift and a common readout shift.

    The ordinary test follows the device, the compact test follows the readout.
    A swap labels the affected component with assumed 90 percent accuracy.
    """
    rows = []
    for device in (True, False):
        proxies = [(cost, "device", 9 if device else 1), (cost, "readout", 1 if device else 9)]
        rows.append((1, [(1, device, 1)], [(1, not device, 1)], proxies))
    decision = plan(Model(rows, failure_penalty=100), jobs=1, proxies=1)
    return {k: decision[k] for k in ("status", "action", "expected_loss", "no_proxy_loss",
                                      "proxy_option_value")}


def wave_balance():
    """Energy derivative for the normalized coupled oscillator in apedp_wave."""
    x, z, v, w, a, b, d = (("var", n) for n in "xzvwabd")

    def channel(q, other, velocity, drive):
        gradient = ("sub", ("mul", ("const", 2), q), other)
        acceleration = ("sub", ("sub", drive, gradient), ("mul", d, velocity))
        return ("add", ("mul", velocity, acceleration), ("mul", gradient, velocity))

    derivative = ("add", channel(x, z, v, a), channel(z, x, w, b))
    power = ("add", ("mul", a, v), ("mul", b, w))
    loss = ("mul", d, ("add", ("mul", v, v), ("mul", w, w)))
    check = verify_polynomial_equivalence(derivative, ("sub", power, loss),
                                          variables=tuple("xzvwabd"))
    return dict(power_balance=check.status, proof=check.certificate_digest,
                ignoring_dissipation=verify_polynomial_equivalence(
                    derivative, power, variables=tuple("xzvwabd")).status)


def apedp_wave():
    """Optional APEDP dependency. A two-node damped wave surrogate with fixed ends."""
    from apedp_dyn import Parameter, enumerate_coupled, fit_candidate, prune_admissible, select_by_train_loss
    from apedp_dyn.problems import coupled
    from apedp_dyn.problems.base import finalize

    base = coupled.spec()
    if tuple(p.name for p in base.parameters) != ("k1", "k2", "kc", "c1", "c2", "g1", "g2"):
        raise ValueError("unexpected APEDP coupled benchmark schema")
    springs = tuple(Parameter(k, "1/second**2", 1.) for k in ("k1", "k2", "kc"))
    problem = finalize(replace(base, problem_id="WAVE-2", name="damped-wave",
                               parameters=springs + base.parameters[3:]))
    candidates = enumerate_coupled(required=("u", "x", "v"), optional=("xr",), max_terms=4)
    fits = [fit_candidate(problem, spec.candidate) for spec in prune_admissible(problem, candidates)
            if len(set(spec.candidate.term_sets())) == 1]
    winner = select_by_train_loss(fits)

    def label(fit):
        return "coupled" if "xr" in fit.candidate.term_sets()[0] else "uncoupled"

    return dict(selected=label(winner),
                models={label(f): dict(train_loss=float(f.train_loss), holdout_rmse=float(f.holdout_rmse),
                                       passed=bool(f.provenance["gate4_status"]["passed"])) for f in fits})


def mode(radius, height, resolution, *, dome=True, sound_speed=343.0):
    """First nonconstant axisymmetric pressure mode in an ideal rigid shell.

    Finite volumes on the meridian, weighted by annular radius. Omitting flux
    across the boundary imposes zero normal velocity. No floors or openings.
    """
    import numpy as np
    from scipy.sparse import coo_matrix, diags
    from scipy.sparse.linalg import eigsh

    if not (0 < radius <= height and 8 <= resolution <= 128 and height/radius <= 5):
        raise ValueError("unsupported shell")
    nz = round(resolution*height/radius)
    dr, dz = radius/resolution, height/nz
    cells = {}
    for i in range(resolution):
        for j in range(nz):
            above = max(0, (j+0.5)*dz - (height-radius))
            if not dome or ((i+0.5)*dr)**2 + above**2 <= radius**2:
                cells[i, j] = len(cells)
    mass, edges = [], []
    for (i, j), a in cells.items():
        r = (i+0.5)*dr
        mass.append(r*dr*dz)
        for neighbor, weight in (((i+1, j), (i+1)*dz), ((i, j+1), r*dr/dz)):
            if neighbor in cells:
                b = cells[neighbor]
                edges.extend(((a, a, weight), (b, b, weight), (a, b, -weight), (b, a, -weight)))
    row, col, values = zip(*edges)
    stiffness = coo_matrix((values, (row, col)), shape=(len(cells),)*2).tocsc()
    inverse = diags(1/np.sqrt(mass))
    operator = inverse @ stiffness @ inverse
    spectrum = sorted(eigsh(operator, k=2, sigma=-0.1/height**2, which="LM",
                            v0=np.linspace(1., 2., len(cells)), return_eigenvectors=False))
    if abs(spectrum[0])*height**2 > 1e-7 or spectrum[1] <= 0:
        raise ArithmeticError("invalid acoustic spectrum")
    return sound_speed*sqrt(spectrum[1])/(2*pi)


def geometry():
    results = {}
    for name, (diameter_ft, height_ft) in GEOMETRIES.items():
        radius, height = diameter_ft*0.3048/2, height_ft*0.3048
        coarse, fine = (mode(radius, height, n) for n in (32, 64))
        cylinder = mode(radius, height, 32, dome=False)
        results[name] = dict(diameter_ft=diameter_ft, height_ft=height_ft,
                             coarse_hz=coarse, fine_hz=fine, relative_grid_change=abs(coarse/fine-1),
                             cylinder_relative_error=abs(cylinder/(343/(2*height))-1))
    return results


def run(*, with_apedp=False, with_geometry=False):
    return dict(
        scope="Mathematical and conventional controls. No observations of the Integratron.",
        photon=algebra(), published_clock_control=clock_control(),
        synthetic_field=field_energy(), synthetic_balance=wave_balance(),
        conventional_scales=dict(absorbed_force_N_per_W=1/C, einstein_source_per_J_m3_m_inverse2=8*pi*G/C**4),
        declared_planner=dict(low_cost=diagnostics(5), high_cost=diagnostics(60)),
        acoustic_surrogate=geometry() if with_geometry else None,
        synthetic_apedp=apedp_wave() if with_apedp else None,
        site_claims={k: "UNRESOLVED_NO_SITE_DATA" for k in (
            "time_manipulation", "antigravity", "cellular_rejuvenation", "net_energy_gain")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apedp", action="store_true", help="run the external apedp_dyn wave control")
    parser.add_argument("--geometry", action="store_true", help="run the SciPy acoustic model")
    args = parser.parse_args()
    print(json.dumps(run(with_apedp=args.apedp, with_geometry=args.geometry),
                     sort_keys=True, indent=2, allow_nan=False))
