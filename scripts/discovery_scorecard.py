"""Generate an offline discovery scorecard from pytest and paired benchmark runs."""

import argparse
from html import escape
import json
import sys
from pathlib import Path
import xml.etree.ElementTree as ET


ARMS = ("cold", "warm", "gplearn")
METRICS = ("wall_us", "cpu_us", "peak_kib", "queries")
CHECKS = {
    "Correctness": ("api.grid_random_integer_polynomial",),
    "Verification": ("api.counterexample_is_reused_before_one_use_grading",
                     "api.separate_proof_validation_and_training_rejection"),
    "Safety": ("isolation_resources.cpu_limit_stops_busy_worker_and_records_usage",
               "isolation_resources.packet_limit_and_metrics_on_success_and_failure",
               "api.measured_oracle_queries_survive_timeout_and_replay"),
    "Discovery": tuple("domains." + name for name in (
        "rational_recovers_fractional_samples_and_rejects_poles",
        "recurrence_requires_identifiable_lags", "ode_recovers_logistic_derivative_with_two_attempts",
        "piecewise_recovers_discontinuity_from_unsorted_rows",
        "modular_combines_noninvertible_differences",
        "bitvector_rotation_requires_unique_solution_and_valid_words",
        "inequality_separates_and_abstains_on_xor", "optimization_counts_all_feasible_evaluations",
        "sparse_tensor_respects_axis_partition_and_sparsity")),
    "Transfer": ("operation_memory.invent_shared_offset_from_distinct_subexpressions",
                 "api_science.verified_operation_transfer_requires_the_library_at_replay"),
    "Uncertainty": ("api_science.normalized_intervals_use_only_calibration_labels_and_replay",
                    "science.scale_tracks_noise_using_training_residuals"),
    "Performance": ("history.resource_prices_and_uncertainty_can_trigger_abstention",),
    "Reliability": ("operation_memory.corrupt_rows_are_never_loaded",),
    "Extensibility": ("api.domain_and_registered_fitter_share_verification",),
    "Reproduction": ("api.certificate_mutation_and_wrong_label_commitment",
                     "operation_memory.save_only_proofs_and_restore_into_search"),
}


def regressions(paths):
    """Combine disjoint JUnit reports; any failed/skipped variant blocks its key."""
    if isinstance(paths, (str, Path)):
        paths = [paths]
    paths = [Path(p).resolve() for p in paths]
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("need distinct JUnit reports")
    passed, blocked = set(), set()
    total = failed = skipped = 0
    reported = False
    for path in paths:
        root = ET.parse(path).getroot()
        cases = root.findall(".//testcase")
        if root.tag not in ("testsuite", "testsuites") or not cases:
            raise ValueError(f"empty or invalid JUnit report: {path}")
        total += len(cases)
        for case in cases:
            module = case.get("classname", "").split(".")[-1].removeprefix("test_scientia_x_")
            name = case.get("name", "").split("[")[0].removeprefix("test_")
            bad = case.find("failure") is not None or case.find("error") is not None
            skip = case.find("skipped") is not None
            failed += bad
            skipped += skip
            (blocked if bad or skip else passed).add(f"{module}.{name}")
        reported |= any(int(s.get(k, 0)) for s in root.iter() if s.tag in ("testsuite", "testsuites")
                        for k in ("failures", "errors"))
    return passed - blocked, dict(total=total, failed=failed, skipped=skipped,
                                  reported_failure=reported)

def scorecard(junit, result):
    passed, tests = regressions(junit)
    if (result["schema"] != 1 or type(result["schema"]) is not int or result["cases"] != 10
            or type(result["coverage"]) not in (int, float) or not 0 <= result["coverage"] <= 1
            or any(type(result[k]) is not int for k in ("cases", "warm_wins", "cold_wins", "replayed"))):
        raise ValueError("invalid summary")
    rows = result["rows"]
    pairs = {}
    for r in rows:
        key = r["case"], r["arm"]
        if (not isinstance(r["case"], str) or not r["case"] or r["arm"] not in ARMS
                or key in pairs or r["status"] not in ("VALIDATED", "VALIDATION_FAILED")
                or any(type(r[k]) is not int or r[k] < 0 for k in METRICS)):
            raise ValueError("invalid or duplicate trial")
        pairs[key] = r["status"] == "VALIDATED"
    names = {case for case, _ in pairs}
    complete = len(names) == 10 and len(pairs) == 30
    wins = {}
    for arm, other in (("warm", "cold"), ("cold", "warm")):
        wins[arm] = sum(pairs.get((n, arm), False) and pairs.get((n, other)) is False for n in names)
    profile = {}
    for arm in ARMS:
        group = [r for r in rows if r["arm"] == arm]
        profile[arm] = dict(validated=sum(r["status"] == "VALIDATED" for r in group),
                            runs=len(group), cpu_us=sum(r["cpu_us"] for r in group),
                            wall_us=sum(r["wall_us"] for r in group),
                            max_wall_us=max((r["wall_us"] for r in group), default=0),
                            peak_kib=max((r["peak_kib"] for r in group), default=0),
                            queries=sum(r["queries"] for r in group))

    cold, warm = profile["cold"]["validated"], profile["warm"]["validated"]
    rejected = not any(pairs.get(("negative", arm)) for arm in ("cold", "warm"))
    checks = {
        "Correctness": (min(cold, warm) >= 8 and rejected,
                        f"Cold {cold}/10 ≥ 8, warm {warm}/10 ≥ 8. Both reject any negative control"),
        "Safety": (all(r["queries"] == 0 for r in rows), "Zero queries across all trials"),
        "Transfer": (complete and all(wins[a] == result[a + "_wins"] for a in wins),
                     f"Paired wins must match the summary (warm {wins['warm']}, cold {wins['cold']}). "
                     "Verified operation reuse must pass the library replay test"),
        "Uncertainty": (0.86 <= result["coverage"] <= 0.96 and result["coverage_trials"] == 64
                        and result["coverage_rows"] == 4096 and 0 < result["mean_width"] <= 0.2,
                        f"Coverage {result['coverage']:.2%} within 86–96% at nominal 90%, "
                        "64 independent splits of 64 rows, mean width ≤ 0.2"),
        "Performance": (all(1 <= r["wall_us"] <= 10_000_000 for r in rows),
                        "Each trial takes 1 µs to 10 seconds"),
        "Reliability": (complete and not tests["failed"] and not tests["reported_failure"],
                        "No regression failures or errors and 10 runs per arm"),
        "Reproduction": (result["replayed"] == cold + warm,
                         f"Replayed {result['replayed']} of {cold + warm} validated cold and warm runs"),
    }
    gates = []
    for name, required in CHECKS.items():
        ok, requirement = checks.get(name, (True, "Required regression tests pass"))
        missing = sorted(set(required) - passed)
        gates.append(dict(name=name, passed=ok and not missing, requirement=requirement,
                          required_tests=required, missing_or_failed=missing))
    return dict(schema=1, passed=all(g["passed"] for g in gates), gates=gates, tests=tests,
                profile=profile, coverage=result["coverage"], replayed=result["replayed"], wins=wins,
                coverage_trials=result["coverage_trials"], coverage_rows=result["coverage_rows"],
                mean_width=result["mean_width"],
                trials=[{k: r[k] for k in ("case", "arm", "status", *METRICS)} for r in rows])


def dashboard(card):
    def table(headers, rows):
        head = "".join(f"<th>{h}</th>" for h in headers)
        body = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row) + "</tr>"
                       for row in rows)
        return f"<div><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"

    tests = card["tests"]
    status = "PASS" if card["passed"] else "FAIL"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Discovery scorecard</title>
<style>body{{max-width:70rem;margin:2rem auto;font:16px/1.5 system-ui;color:#172d42;padding:1rem}}
div{{overflow:auto}}table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
th,td{{text-align:left;padding:.45rem;border-bottom:1px solid #c7d4d7}}th{{background:#e2f4ef}}
tr:hover{{background:#f5f7fa}}td:last-child{{overflow-wrap:anywhere}}</style>
<h1>Discovery scorecard · {status}</h1>
<p>{tests['total']} regression tests · {tests['failed']} failed · {tests['skipped']} skipped</p>
<h2>Gates</h2>""" + table(("Gate", "Outcome", "Requirement", "Missing or failed tests"),
        ((g["name"], "PASS" if g["passed"] else "FAIL", g["requirement"],
          ", ".join(g["missing_or_failed"])) for g in card["gates"])) + """
<h2>Resource profile</h2><p>CPU and wall time are totals. Peak memory is the maximum reported.
The gplearn baseline has no accuracy threshold.</p>""" + table(
        ("Arm", "Validated", "Runs", "CPU µs", "Wall µs", "Max wall µs", "Peak KiB", "Queries"),
        ((arm, *profile.values()) for arm, profile in card["profile"].items())) + """
<h2>Trials</h2>""" + table(("Case", "Arm", "Outcome", "Wall µs", "CPU µs", "Peak KiB", "Queries"),
                             (r.values() for r in card["trials"])) + "</html>"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--junit", required=True, action="append", type=Path,
                        help="JUnit report; repeat for each separately executed suite")
    for arg in ("results", "output"):
        parser.add_argument("--" + arg, required=True, type=Path)
    args = parser.parse_args()
    try:
        card = scorecard(args.junit, json.loads(args.results.read_text(encoding="utf-8")))
    except (OSError, ET.ParseError, KeyError, TypeError, ValueError) as exc:
        parser.error(f"invalid scorecard inputs ({exc})")
    args.output.with_suffix(".json").write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")
    args.output.with_suffix(".html").write_text(dashboard(card), encoding="utf-8")
    if not card["passed"]:
        for gate in card["gates"]:
            if not gate["passed"]:
                print(f"FAIL {gate['name']}: {gate['requirement']}; "
                      f"missing or failed: {gate['missing_or_failed']}", file=sys.stderr)
    return int(not card["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
