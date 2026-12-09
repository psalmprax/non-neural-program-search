"""Do the tests of nnps.search constrain it? Break one piece at a time and see which tests notice.

Usage: run_search_mutations.py SRC_DIR OUT.json [N,N,...]
With mutation numbers, only those run again and replace their entries in an existing OUT.json. The text report
(OUT.json with .txt) is written from OUT.json in either case.
For each mutation: copy SRC_DIR to a scratch directory (timestamps kept, so compiled libraries are not rebuilt),
change one piece of nnps/search.py or nnps/config.py, run src/test_nnps_search.py there and list the tests that
fail. A mutation that no test notices is a gap in the tests.
"""
import json, pathlib, re, shutil, subprocess, sys, tempfile

src = pathlib.Path(sys.argv[1]).resolve()
S, C = "nnps/search.py", "nnps/config.py"
MUTATIONS = {
    "0 unchanged (control)": [],
    "1 the work limit is not checked": [(S,
        "            if max_work is not None and interpreter_work + guide_work() + candidate_bound > max_work:\n",
        "            if False:\n")],
    "2 the work check leaves no room for the next candidate": [(S,
        "interpreter_work + guide_work() + candidate_bound > max_work:", "interpreter_work + guide_work() > max_work:")],
    "3 the guide's work is not counted": [(S,
        "            return scored * n_ex + (hidden_work(context) if hidden_work is not None else 0)\n",
        "            return 0\n")],
    "4 scores are not taken relative to the start state": [(S,
        "npen = self._checked(guide.score(state, task, len(nprog), context)) - root_score",
        "npen = self._checked(guide.score(state, task, len(nprog), context))")],
    "5 the line is ignored when ordering a state's children": [(S,
        "            key = (tuple(types), min(line, len(LP) - 1))\n", "            key = (tuple(types), 0)\n")],
    "6 the output-type rule ignores the line limit": [(S,
        "only = out_type if (last_type and line == MAXT - 1) else None", "only = out_type if (last_type and line == DC.MAXT - 1) else None")],
    "7 states as sets are treated as pairs": [(S,
        "            key = nvset if by_set else (vset, sig)\n", "            key = (vset, sig)\n")],
    "8 duplicate paths are not recorded": [(S,
        "                    paths[key].append(nprog)\n", "                    pass\n")],
    "9 the problem keeps the reference program": [(S,
        '        visible = {key: self.task[key] for key in ("ins", "outs", "sig", "out_type")}\n',
        "        visible = dict(self.task)\n")],
    "10 a budget stop is reported as exhausted": [(S,
        '                return finish(UNRESOLVED_BUDGET, "max_evaluations")\n', '                return finish(EXHAUSTED, "max_evaluations")\n')],
    "11 any score is accepted": [(S,
        "        if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):\n            raise",
        "        if False:\n            raise")],
    "12 the memory limit is not checked": [(S, "                if peak >= max_memory:\n", "                if False:\n")],
    "13 the CPU limit is not checked": [(S,
        "            if max_cpu is not None and time.process_time() - cpu0 >= max_cpu:\n", "            if False:\n")],
    "14 the evaluation limit is off by one": [(S,
        "            if evaluations >= max_evaluations:\n", "            if evaluations > max_evaluations:\n")],
    "15 a state model is planned for any language": [(C,
        '    if domain != "deepcoder":\n        R.append(', '    if False:\n        R.append(')],
    "16 unknown relation sets claim to run nothing": [(S,
        "            return 0 if type(relations).__name__ in _TARGET_ONLY_RELATIONS else None\n", "            return 0\n")],
    "17 a guide without a bound may run under a work limit": [(S,
        "        if bound is None and max_work is not None:\n", "        if False:\n")],
}
only = {int(x) for x in sys.argv[3].split(",")} if len(sys.argv) > 3 else None
results = json.load(open(sys.argv[2])) if only and pathlib.Path(sys.argv[2]).exists() else {}
originals = {f: (src / f).read_text() for f in (S, C)}
for name, edits in MUTATIONS.items():
    if only is not None and int(name.split()[0]) not in only:
        continue
    with tempfile.TemporaryDirectory(prefix="search-mutation-") as scratch:
        root = pathlib.Path(scratch) / "src"
        shutil.copytree(src, root, ignore=shutil.ignore_patterns("__pycache__"))
        texts = dict(originals)
        for f, old, new in edits:
            if texts[f].count(old) != 1:
                raise SystemExit(f"{name}: the text to change occurs {texts[f].count(old)} times in {f}")
            texts[f] = texts[f].replace(old, new)
        for f, text in texts.items():
            (root / f).write_text(text)
        run = subprocess.run([sys.executable, "-m", "pytest", "test_nnps_search.py", "-q", "-p", "no:cacheprovider", "--tb=no", "-rf"],
                             cwd=root, capture_output=True, text=True, timeout=1800)
        failed = sorted(set(re.findall(r"^FAILED test_nnps_search\.py::(\S+)", run.stdout, flags=re.M)))
        summary = run.stdout.strip().splitlines()[-1] if run.stdout.strip() else run.stderr[-300:]
        results[name] = {"summary": summary, "failed": failed}
        print(f"{name}\n    {summary}", flush=True)
        for test in failed:
            print(f"      {test}", flush=True)
results = {k: results[k] for k in MUTATIONS if k in results}
json.dump(results, open(sys.argv[2], "w"), indent=1)
with open(sys.argv[2][: -len(".json")] + ".txt", "w") as report:
    for name, r in results.items():
        report.write(f"{name}\n    {r['summary']}\n" + "".join(f"      {test}\n" for test in r["failed"]))
