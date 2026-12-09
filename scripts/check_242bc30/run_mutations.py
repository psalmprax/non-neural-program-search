"""Do the replay tests constrain the implementation? Break one check at a time and see which tests notice.

Usage: run_mutations.py SRC_DIR OUT.json
For each mutation: copy scientia_x and the test file to a scratch directory, change one piece of continuous.py,
run the test file there and list the tests that fail. A mutation that no test notices is a gap in the tests.
"""
import sys, json, shutil, subprocess, pathlib, tempfile, re

src = pathlib.Path(sys.argv[1])
MUTATIONS = {
    "0 unchanged (control)": [],
    "1 loading renormalises weights again (the cause at 242bc30)": [(
        "        if abs(math.fsum(given) - 1.0) <= _NORMALISED_WEIGHT_TOLERANCE:\n            object.__setattr__(belief, \"weights\", given)\n        elif require_normalised:\n",
        "        if abs(math.fsum(given) - 1.0) > _NORMALISED_WEIGHT_TOLERANCE and require_normalised:\n")],
    "2 observation replay skips the numerical comparison": [(
        "            difference = (\n                _probability_replay_difference(posterior, recorded_posterior, tolerance)\n                or _experiment_replay_difference(experiment, recorded_experiment, tolerance)\n            )\n",
        "            difference = None\n")],
    "3 a registration need not be in canonical form": [(
        "    if _canonical(restored.to_dict()) != _canonical(value):\n        raise LedgerIntegrityError(f\"{label} is not in canonical form\")\n",
        "    pass\n")],
    "4 observation replay skips the fingerprint check": [(
        "            if expected_digest != self._digest_of(posterior, experiments_after):\n                raise LedgerIntegrityError(\n                    f\"continuous posterior replay mismatch at event {event.sequence}: \"\n                    \"the recorded fingerprint does not belong to the recorded state\"\n                )\n",
        "            pass\n")],
    "5 observation replay continues from its own recomputation, not the record": [(
        "            posterior, experiment = recorded_posterior, recorded_experiment\n",
        "            pass\n")],
    "6 rejuvenation replay trusts the recorded state": [(
        "            difference = (\n                None if _numerically_equivalent(diagnostics, recorded_diagnostics)\n                else \"the diagnostics differ\"\n            ) or _experiment_replay_difference(updated_experiment, recorded_experiment, tolerance)\n",
        "            difference = None\n")],
    "7 unexpected or missing event fields are ignored": [(
        "    present = set(payload)\n    if present != set(expected):\n",
        "    present = set(expected)\n    if present != set(expected):\n")],
    "8 registration accepts any model with the same names": [(
        "        if _probability_replay_difference(self._initial, restored_prior, REPLAY_TOLERANCE):\n            raise different\n        for experiment_id, experiment in self._initial_experiments.items():\n            if _experiment_replay_difference(\n                experiment, restored_experiments[experiment_id], REPLAY_TOLERANCE\n            ):\n                raise different\n",
        "        pass\n")],
    "9 registration keeps the caller's numbers instead of the record": [(
        "        self._initial = restored_prior\n        self._initial_experiments = dict(sorted(restored_experiments.items()))\n        self._posterior = dict(restored_prior)\n        self._experiments = dict(self._initial_experiments)\n",
        "        pass\n")],
    "10 nothing is checked before writing": [(
        "        if rebuilt != experiment:\n            raise ContinuousInferenceError(\n                \"refusing to record a state that would not replay: \"\n                \"the experiment is not rebuilt equal to itself from its weights\"",
        "        if False:\n            raise ContinuousInferenceError(\n                \"refusing to record a state that would not replay: \"\n                \"the experiment is not rebuilt equal to itself from its weights\""), (
        "        if rebuilt != experiment:\n            raise ContinuousInferenceError(\n                \"refusing to record a state that would not replay: \"\n                \"the experiment is not rebuilt equal to itself from its particles\"",
        "        if False:\n            raise ContinuousInferenceError(\n                \"refusing to record a state that would not replay: \"\n                \"the experiment is not rebuilt equal to itself from its particles\"")],
    "11 tolerance loosened to 1e-3": [("REPLAY_TOLERANCE = 1e-12\n", "REPLAY_TOLERANCE = 1e-3\n")],
    "12 tolerance tightened to 1e-17": [("REPLAY_TOLERANCE = 1e-12\n", "REPLAY_TOLERANCE = 1e-17\n")],
    "13 fingerprint-only observations are accepted without their fingerprint": [(
        "            experiments_after[experiment_id] = experiment\n            if expected_digest != self._digest_of(posterior, experiments_after):\n                raise LedgerIntegrityError(\n                    f\"continuous posterior replay mismatch at event {event.sequence}: \"\n                    + _FINGERPRINT_ONLY_MISMATCH\n                )\n",
        "            experiments_after[experiment_id] = experiment\n")],
    "14 writer records events in the old fingerprint-only form": [(
        "            \"schema_version\": CONTINUOUS_SNAPSHOT_SCHEMA_VERSION,\n            \"observation_id\": observation_id,",
        "            \"schema_version\": CONTINUOUS_SCHEMA_VERSION,\n            \"observation_id\": observation_id,"), (
        "            # Only the numbers this observation computed are recorded; the\n            # fingerprint above still covers the whole state.\n            \"state_after\": {\n                \"posterior\": dict(posterior_after),\n                \"weights\": self._weights_record(experiment_after),\n            },\n",
        "")],
    "15 recorded weights need not sum to one": [(
        "                belief.conditioning_history,\n                require_normalised=True,\n            )\n        except ContinuousInferenceError as exc:\n            raise LedgerIntegrityError(f\"{label} is invalid: {exc}\") from exc\n    return ContinuousExperiment(\n        experiment.experiment_id,\n        experiment.description,\n        experiment.cost,\n        rebuilt,\n        experiment.lower_reporting_limit,\n        experiment.upper_reporting_limit,\n    )\n\n\ndef _experiment_with_recorded_particles(",
        "                belief.conditioning_history,\n                require_normalised=False,\n            )\n        except ContinuousInferenceError as exc:\n            raise LedgerIntegrityError(f\"{label} is invalid: {exc}\") from exc\n    return ContinuousExperiment(\n        experiment.experiment_id,\n        experiment.description,\n        experiment.cost,\n        rebuilt,\n        experiment.lower_reporting_limit,\n        experiment.upper_reporting_limit,\n    )\n\n\ndef _experiment_with_recorded_particles(")],
    "16 tolerance does not grow with the size of the log terms": [(
        "        return REPLAY_TOLERANCE * (1.0 + log_magnitude)\n",
        "        return REPLAY_TOLERANCE\n")],
    "17 the shape of a state record is not checked": [(
        "    if not isinstance(value, Mapping) or set(value) != expected:\n        raise LedgerIntegrityError(f\"{label} is malformed\")\n    return value\n",
        "    if not isinstance(value, Mapping):\n        raise LedgerIntegrityError(f\"{label} is malformed\")\n    return value\n")],
    "18 the whole-experiment form of the unmerged commits is not recognised": [(
        "    if isinstance(value, Mapping) and \"experiment\" in value:\n",
        "    if False:\n")],
}
results = {}
original = (src / "scientia_x" / "continuous.py").read_text()
for name, edits in MUTATIONS.items():
    with tempfile.TemporaryDirectory(prefix="mutation-") as scratch:
        scratch = pathlib.Path(scratch)
        shutil.copytree(src / "scientia_x", scratch / "scientia_x", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(src / "test_scientia_x_continuous.py", scratch / "test_scientia_x_continuous.py")
        text = original
        for old, new in edits:
            if text.count(old) != 1:
                raise SystemExit(f"{name}: the text to change occurs {text.count(old)} times")
            text = text.replace(old, new)
        (scratch / "scientia_x" / "continuous.py").write_text(text)
        (scratch / "conftest.py").write_text("import scientia_x, pathlib\nassert pathlib.Path(scientia_x.__file__).resolve().parent.parent == pathlib.Path(__file__).resolve().parent, scientia_x.__file__\n")
        run = subprocess.run([sys.executable, "-m", "pytest", "test_scientia_x_continuous.py", "-q", "-p", "no:cacheprovider", "--tb=no", "-rf"],
                             cwd=scratch, capture_output=True, text=True, timeout=900)
        failed = sorted(set(re.findall(r"^FAILED test_scientia_x_continuous\.py::(\S+)", run.stdout, flags=re.M)))
        summary = run.stdout.strip().splitlines()[-1] if run.stdout.strip() else run.stderr[-300:]
        results[name] = {"summary": summary, "failed": failed}
        print(f"{name}\n    {summary}")
        for test in failed[:40]:
            print(f"      {test}")
json.dump(results, open(sys.argv[2], "w"), indent=1)
