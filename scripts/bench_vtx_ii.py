"""Run VTX-II controls or assess separately pinned, prespecified measurements."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientia_x import vtx, vtx_alternatives
from scientia_x._vtx_physics import predict


# ITT effect sizes and marginal 95% CIs at month 24, all from one trial.
_CALERIE = "https://pmc.ncbi.nlm.nih.gov/articles/mid/NIHMS1860504/"
_MARKERS = {
    "PC PhenoAge": (0.05, -0.11, 0.20),
    "PC GrimAge": (0.05, -0.07, 0.17),
    "DunedinPACE": (-0.25, -0.41, -0.09),
}
_SCALES = {"clock": 1e-16, "force": 1e-8, "energy": 1.0}


def marker(name):
    value, low, high = _MARKERS[name]
    endpoint = f"CALERIE intervention minus control, {name}, month 24"
    plan = dict(schema=vtx.SCHEMA, kind="aging", origin="published", unit="Cohen_d",
                study="CALERIE-ITT", endpoint=endpoint, direction=-1, minimum=0.1,
                margin=0.05, labs=["CALERIE"])
    rows = [dict(lab="CALERIE", source=_CALERIE, cohort="CALERIE", endpoint=endpoint,
                 estimate=value, lower95=low, upper95=high)]
    return plan, rows


def _reading(kind, expected, extra):
    """Simulated SI signals. Construct observations independently of predict()."""
    if kind == "clock":
        return dict(observed_fraction=expected+extra, height_m=0, g_m_s2=9.80665,
                    speed_m_s=0, reference_speed_m_s=0, delta_B_T=expected/1e-10,
                    sensitivity_per_T=1e-10, delta_E_V_m=0, sensitivity_per_V_m=0)
    if kind == "force":
        return dict(observed_N=expected+extra, power_W=0, reflectance=0, beam_sign=1,
                    dipole_A_m2=0.01, gradient_T_m=expected/0.01, fluid_density_kg_m3=0,
                    volume_m3=0, g_m_s2=9.80665, background_N=0)
    # A two-second window. Supply energy is 20 J. Heat loss is 2 J.
    # An additional output can be supplied by a drop in stored energy.
    return dict(time_s=[0, 1, 2], input_W=[10]*3, heat_in_W=[0]*3, heat_out_W=[1]*3,
                output_W=[9 + (expected+extra)/2]*3, stored_J=[20, 20-expected/2, 20-expected])


def example(kind, case="injection"):
    if kind == "aging":
        return marker("DunedinPACE")
    scale = _SCALES[kind]
    plan = dict(schema=vtx.SCHEMA, study="simulation-" + kind, kind=kind,
                origin="synthetic", unit=vtx.UNITS[kind], direction=1,
                endpoint="positive corrected active minus sham contrast",
                minimum=scale, margin=0.2*scale, labs=["A", "B"])
    records = []
    for i, lab in enumerate(plan["labs"]):
        expected = 0 if case == "null" else (2+i)*scale
        extra = {"injection": 1.5, "artifact": 0, "null": 0, "borderline": 1,
                 "bad_sham": 2, "bad_calibration": 2, "disagreement": 2*i}[case] * scale
        bias = scale if case == "bad_sham" else 0
        # Give each null run a distinct physical baseline.
        offset = 0.05*scale*i
        records.append(dict(lab=lab, source="fixture-" + lab, calibration="check-" + lab,
                            blinded=True, randomized=True, complete=True,
                            active=_reading(kind, expected+offset, extra),
                            sham=_reading(kind, offset, bias),
                            active_bound=0.04*scale, sham_bound=0.04*scale,
                            check=dict(reference=2*scale, bound=0.01*scale,
                                       observed=(4 if case == "bad_calibration" else 2)*scale)))
        if kind == "clock":
            records[-1]["swap"] = dict(reversed_residual=-(extra-bias), bound=0.08*scale)
    return plan, records


def published():
    # Cross-check an independent NIST height measurement without estimating
    # a fitted gravity coefficient or using the pilot gradient as input.
    observed, unc = 4.1e-17, 1.6e-17
    observation = dict(_reading("clock", 0, observed), height_m=0.33)
    gravity = predict("clock", observation)["expected"]
    clock = dict(source="https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=905055#page=3",
                 observed=observed, expected=gravity, uncertainty=unc,
                 difference_in_uncertainties=(observed-gravity)/unc)
    # Scale checks only. The reported noise range is not a confidence interval.
    force = dict(source="https://link.springer.com/article/10.1007/s12567-021-00385-1",
                 noise_range_nN=[10, 30], max_cavity_power_W=11,
                 photon_benchmark_nN=11e9/299_792_458)
    # Counterfactual calibration swap using published QUV factors.
    energy = dict(source="https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=24093#page=8",
                  factors_J_per_mV=[15.23, 15.87], hypothetical_swap_bias=15.87/15.23-1)
    markers = {}
    for name in _MARKERS:
        plan, records = marker(name)
        markers[name] = vtx.assess(plan, records, expected_plan_digest=vtx.pin(plan))
    return dict(clock=clock, force=force, energy=energy, aging=markers)


def benchmark():
    controls = {}
    for kind in _SCALES:
        controls[kind] = {}
        for case in ("null", "artifact", "injection", "borderline", "bad_sham",
                     "bad_calibration", "disagreement"):
            plan, records = example(kind, case)
            commitment = vtx.pin(plan)
            report = vtx.assess(plan, records, expected_plan_digest=commitment)
            if not vtx.verify(plan, records, report, expected_plan_digest=commitment,
                              expected_report_digest=vtx.digest(report)):
                raise RuntimeError("control replay failed")
            controls[kind][case] = report["endpoint_status"]
    alternatives = vtx_alternatives.run()
    if not alternatives["replayed"]:
        raise RuntimeError("alternative explanation replay failed")
    return dict(schema=vtx.SCHEMA, synthetic_controls=controls, published=published(),
                synthetic_alternatives=alternatives, site_measurements=0,
                site_mechanisms={claim: "UNRESOLVED" for claim in (
                    "time manipulation", "antigravity", "cellular rejuvenation", "excess energy")})


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON field")
    return result


def _read(path):
    with path.open("rb") as f:
        data = f.read(16_777_217)
    if len(data) > 16_777_216:
        raise ValueError("expected at most 16 MiB per file")
    return json.loads(data, object_pairs_hook=_unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("benchmark")
    ex = commands.add_parser("example")
    ex.add_argument("kind", choices=vtx.UNITS)
    ex.add_argument("directory", type=Path)
    for name in ("pin", "assess", "verify"):
        command = commands.add_parser(name)
        command.add_argument("plan", type=Path)
        if name != "pin":
            command.add_argument("records", type=Path)
            command.add_argument("--plan-digest", required=True)
        if name == "verify":
            command.add_argument("report", type=Path)
            command.add_argument("--report-digest", required=True)
    args = parser.parse_args()
    try:
        if args.action == "benchmark":
            output = benchmark()
        elif args.action == "example":
            plan, records = example(args.kind)
            args.directory.mkdir()
            for filename, obj in (("plan.json", plan), ("records.json", records)):
                (args.directory / filename).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
            output = {"plan_digest": vtx.pin(plan)}
        else:
            plan = _read(args.plan)
            if args.action == "pin":
                print(vtx.pin(plan))
                return
            records = _read(args.records)
            if args.action == "verify":
                if not vtx.verify(plan, records, _read(args.report),
                                  expected_plan_digest=args.plan_digest,
                                  expected_report_digest=args.report_digest):
                    raise ValueError("verification failed")
                output = {"verified": True}
            else:
                output = vtx.assess(plan, records, expected_plan_digest=args.plan_digest)
                print(vtx.digest(output), file=sys.stderr)
        print(json.dumps(output, sort_keys=True, indent=2, allow_nan=False))
    except (ValueError, RecursionError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
