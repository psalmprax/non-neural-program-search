"""Run fork- and resource-sensitive test modules in clean processes, then the rest together.

Collecting unrelated modules can start native threads before pytest ordering
hooks run. Never weaken the worker's native-thread guard to accommodate CI.
"""
import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def marked(path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return any(isinstance(n, ast.Attribute) and n.attr == "fork_worker" for n in ast.walk(tree))

def main():
    sensitive = sorted(p.relative_to(ROOT) for directory in ("src","tests")
                       for p in (ROOT / directory).rglob("test_*.py") if marked(p))
    # The frozen finite-countermodel fixture uses 20 calls with a 2 s wall-
    # clock budget per call. A mixed process failed it while the unchanged
    # module passed independently; isolate the entire module, never retry or
    # alter the solver budget or any acceptance check.
    resource_sensitive = [Path("src/test_holdout_tiers.py")]
    if any(not (ROOT / p).is_file() for p in resource_sensitive):
        raise FileNotFoundError("resource-sensitive test module missing")
    resource_sensitive = [p for p in resource_sensitive if p not in sensitive]
    reports = ROOT / "suite-reports"
    reports.mkdir(exist_ok=True)
    failed = []
    def run(label, args):
        command = [sys.executable, "-m", "pytest", "-q", "-ra", *args,
                   "--junitxml="+str(reports / (label+".xml"))]
        if subprocess.run(command, cwd=ROOT).returncode:
            failed.append(label)
    for index, path in enumerate(sensitive):
        run(f"fork-{index}-{path.stem}", [str(path)])
    for index, path in enumerate(resource_sensitive):
        run(f"resource-{index}-{path.stem}", [str(path)])
    isolated = sensitive + resource_sensitive
    run("remaining", ["src/", "tests/", *["--ignore="+str(p) for p in isolated]])
    if failed:
        print("Failed test groups:", ", ".join(failed), file=sys.stderr)
    return bool(failed)

if __name__ == "__main__":
    sys.exit(main())
