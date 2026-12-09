"""Do the ledger tests notice when its change-aware verification is broken? One breakage at a time.

Usage: run_ledger_mutations.py SRC_DIR OUT.json
"""
import sys, json, shutil, subprocess, pathlib, tempfile, re
src = pathlib.Path(sys.argv[1])
MUTATIONS = {
    "0 unchanged (control)": [],
    "1 commits by other connections are not noticed": [(
        "        return int(data_version), int(schema_version), int(self._connection.total_changes)\n",
        "        return 0, int(schema_version), int(self._connection.total_changes)\n")],
    "2 rows changed through the ledger's own connection are not noticed": [(
        "        return int(data_version), int(schema_version), int(self._connection.total_changes)\n",
        "        return int(data_version), int(schema_version), 0\n"), (
        "                    and after == (verified[0], verified[1], verified[2] + 1)\n",
        "                    and after == (verified[0], verified[1], verified[2])\n")],
    "3 changes of schema are not noticed": [(
        "        return int(data_version), int(schema_version), int(self._connection.total_changes)\n",
        "        return int(data_version), 0, int(self._connection.total_changes)\n")],
    "4 an append keeps the ledger marked verified whatever else changed": [(
        "                    if verified is not None\n                    and after == (verified[0], verified[1], verified[2] + 1)\n                    else None\n",
        "                    if verified is not None\n                    else None\n")],
    "5 a refused append leaves the ledger marked verified": [(
        "            except Exception:\n                self._verified_marker = None\n                if self._connection.in_transaction:",
        "            except Exception:\n                if self._connection.in_transaction:")],
    "6 verify() answers from the marker instead of reading the events": [(
        "            self._verified_marker = None\n            marker = self._change_marker()\n",
        "            marker = self._change_marker()\n            if self._verified_marker == marker:\n                return True\n            self._verified_marker = None\n")],
    "7 reading and appending always check everything (no saving)": [(
        "            if (\n                self._verified_marker is not None\n                and self._change_marker() == self._verified_marker\n            ):\n                return True\n            return self.verify()\n",
        "            return self.verify()\n")],
}
original = (src / "scientia_x" / "core.py").read_text()
tests = ["test_scientia_x.py", "test_scientia_x_continuous.py", "test_scientia_x_memory.py"]
results = {}
for name, edits in MUTATIONS.items():
    with tempfile.TemporaryDirectory(prefix="ledger-mutation-") as scratch:
        scratch = pathlib.Path(scratch)
        shutil.copytree(src / "scientia_x", scratch / "scientia_x", ignore=shutil.ignore_patterns("__pycache__"))
        for test in tests:
            shutil.copy(src / test, scratch / test)
        text = original
        for old, new in edits:
            if text.count(old) != 1:
                raise SystemExit(f"{name}: the text to change occurs {text.count(old)} times")
            text = text.replace(old, new)
        (scratch / "scientia_x" / "core.py").write_text(text)
        (scratch / "conftest.py").write_text("import scientia_x, pathlib\nassert pathlib.Path(scientia_x.__file__).resolve().parent.parent == pathlib.Path(__file__).resolve().parent, scientia_x.__file__\n")
        run = subprocess.run([sys.executable, "-m", "pytest", *tests, "-q", "-p", "no:cacheprovider", "--tb=no", "-rf"],
                             cwd=scratch, capture_output=True, text=True, timeout=1800)
        failed = sorted(set(re.findall(r"^FAILED (\S+)", run.stdout, flags=re.M)))
        summary = run.stdout.strip().splitlines()[-1] if run.stdout.strip() else run.stderr[-300:]
        results[name] = {"summary": summary, "failed": failed}
        print(f"{name}\n    {summary}")
        for test in failed[:12]:
            print(f"      {test}")
json.dump(results, open(sys.argv[2], "w"), indent=1)
