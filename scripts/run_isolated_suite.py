"""Run fork-sensitive test modules in clean processes, then the rest together.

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
    run("remaining", ["src/", "tests/", *["--ignore="+str(p) for p in sensitive]])
    if failed:
        print("Failed test groups:", ", ".join(failed), file=sys.stderr)
    return bool(failed)

if __name__ == "__main__":
    sys.exit(main())
