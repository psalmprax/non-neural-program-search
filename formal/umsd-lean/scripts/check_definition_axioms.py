#!/usr/bin/env python3
"""The `#print axioms` audit for admitted definitions (docs/umsd_definition_discovery_v0.1.md, section 7).

Copied from psalmprax/science, scripts/check_lean_checked.py at commit 01c5f7610724f0f98629cb8b72bf054661f50d66
(SHA-256 49bfb01a2654b750352db6631ddd6db205ec67e3f3f9acd832fbdba6fd64b996; MIT licence, Copyright (c) 2026 APEDP
Contributors, whose notice is reproduced at the end of this file), with its list of permitted axioms unchanged and its
forbidden patterns extended (`admit`, attributes before `axiom`). Adapted to this repository: it audits one generated definitions module and its audit file
instead of science's lean_checked/ project, and it audits every `def` as well as every `theorem`.

Two layers:

1. Static, always run, no Lean needed. The module may not contain ``sorry``, declare an ``axiom``, or use
   ``native_decide``, ``unsafe``, ``opaque`` or ``implemented_by``. Every ``def`` and ``theorem`` it declares must be
   listed in the audit file.
2. With Lean (required with ``--require-lean``, as in CI, after ``lake build``): ``#print axioms`` for every
   declaration may name only Lean's own three axioms -- ``propext``, ``Quot.sound``, ``Classical.choice`` -- never
   ``sorryAx`` and never an axiom of the project's own.

    python3 formal/umsd-lean/scripts/check_definition_axioms.py --module UmsdLean/GeneratedDevDefinitions.lean \\
        --audit UmsdLean/DevDefinitionsAudit.lean [--require-lean]      (paths relative to formal/umsd-lean)
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
STANDARD_AXIOMS = frozenset({"propext", "Quot.sound", "Classical.choice"})
FORBIDDEN = {
    "sorry": re.compile(r"\b(?:sorry|admit)\b"),
    "axiom declaration": re.compile(r"^\s*(?:@\[[^\]]*\]\s*)*(?:private\s+|protected\s+)?axiom\s", re.M),
    "native_decide": re.compile(r"\bnative_decide\b"),
    "unsafe": re.compile(r"^\s*(?:private\s+|protected\s+)?unsafe\s", re.M),
    "opaque": re.compile(r"^\s*(?:private\s+|protected\s+)?opaque\s", re.M),
    "implemented_by": re.compile(r"implemented_by"),
}
_MOD = r"^\s*(?:@\[[^\]]*\]\s*)*(?:(?:private|protected|noncomputable|partial|local|scoped)\s+)*"
_DECLARATION = re.compile(_MOD + r"(?:theorem|def|lemma|abbrev|instance)\s+([A-Za-z_][\w.']*)", re.M)
_COMMENT = re.compile(r"/-.*?-/", re.S)
_LINE_COMMENT = re.compile(r"--.*$", re.M)
_AXIOM_LINE = re.compile(r"^'([^']+)' (does not depend on any axioms|depends on axioms: \[(.*)\])$")


def _code(text: str) -> str:
    """Source with comments removed, so prose may mention the forbidden words."""
    return _LINE_COMMENT.sub("", _COMMENT.sub("", text))


def static_check(module: Path, audit: Path) -> tuple[list[str], list[str]]:
    """Return (problems, declarations in the module)."""
    problems: list[str] = []
    code = _code(module.read_text(encoding="utf-8"))
    for label, pattern in FORBIDDEN.items():
        if pattern.search(code):
            problems.append(f"{module.name}: contains {label}")
    declared = _DECLARATION.findall(code)
    audited = {name.split(".")[-1] for name in re.findall(r"#print axioms\s+([\w.']+)", _code(audit.read_text()))}
    missing = sorted(name for name in declared if name.split(".")[-1] not in audited)
    if missing:
        problems.append(f"declarations not listed in {audit.name}: {', '.join(missing)}")
    if len(declared) != len(set(declared)):
        problems.append("duplicate declaration names; the audit matches by name")
    if not declared:
        problems.append(f"{module.name} declares nothing: an empty audit proves nothing")
    return problems, declared


def kernel_check(audit: Path) -> tuple[list[str], dict[str, list[str]], str]:
    """Read each declaration's axioms from the audit file. Needs ``lake`` and a built project."""
    problems: list[str] = []
    lean, lake = shutil.which("lean"), shutil.which("lake")
    if lean is None or lake is None:
        return ["lake/lean not found on PATH"], {}, ""
    version = subprocess.run(  # noqa: S603 - fixed argv (shutil.which result), no shell
        [lean, "--version"], capture_output=True, text=True, check=False
    ).stdout.strip()
    run = subprocess.run(  # noqa: S603 - fixed argv (shutil.which result), no shell
        [lake, "env", "lean", str(audit)], cwd=PROJECT, capture_output=True, text=True, check=False
    )
    if run.returncode != 0:
        return [f"{audit.name} failed:\n{run.stdout[-2000:]}{run.stderr[-2000:]}"], {}, version
    axioms: dict[str, list[str]] = {}
    for line in run.stdout.splitlines():
        match = _AXIOM_LINE.match(line.strip())
        if not match:
            continue
        used = [a.strip() for a in (match.group(3) or "").split(",") if a.strip()]
        axioms[match.group(1)] = sorted(used)
        foreign = sorted(set(used) - STANDARD_AXIOMS)
        if foreign:
            problems.append(f"{match.group(1)} depends on {', '.join(foreign)}")
    return problems, axioms, version


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--module", required=True, type=Path, help="generated definitions module")
    parser.add_argument("--audit", required=True, type=Path, help="its #print axioms audit file")
    parser.add_argument("--require-lean", action="store_true", help="fail if lake is not available")
    args = parser.parse_args()
    module = args.module if args.module.is_absolute() else PROJECT / args.module
    audit = args.audit if args.audit.is_absolute() else PROJECT / args.audit
    problems, declared = static_check(module, audit)
    print(f"static: {len(declared)} declarations in {module.name}, {len(problems)} problem(s)")
    if shutil.which("lake") is None or shutil.which("lean") is None:
        if args.require_lean:
            problems.append("lake/lean not found on PATH")
        else:
            print("kernel: skipped (lake not on PATH); the static layer alone does not check a proof")
    else:
        kernel_problems, axioms, version = kernel_check(audit)
        problems.extend(kernel_problems)
        if not kernel_problems and len(axioms) != len(declared):
            problems.append(f"audit covered {len(axioms)} declarations, the module declares {len(declared)}")
        print(f"kernel: {version}; {len(axioms)} declarations checked, "
              f"{sum(1 for v in axioms.values() if not v)} with no axioms at all")
    for problem in problems:
        print(f"PROBLEM: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())

# Upstream licence (psalmprax/science):
#
#   MIT License
#
#   Copyright (c) 2026 APEDP Contributors
#
#   Permission is hereby granted, free of charge, to any person obtaining a copy
#   of this software and associated documentation files (the "Software"), to deal
#   in the Software without restriction, including without limitation the rights
#   to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
#   copies of the Software, and to permit persons to whom the Software is
#   furnished to do so, subject to the following conditions:
#
#   The above copyright notice and this permission notice shall be included in all
#   copies or substantial portions of the Software.
#
#   THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
#   IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
#   FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
#   AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
#   LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
#   OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
#   SOFTWARE.
