#!/usr/bin/env python3
"""Exercise fail-closed branches of the UMSD-GEN transitive Lean field audit.

The positive nested-helper assertion is compiled by GenReferenceChecks.lean.
This script adds two intentionally failing scratch modules: one declares an
incorrect expected field set; the other references an opaque local axiom. Both
must be rejected for the expected reason. Scratch modules are not committed,
imported by the package, or promoted as proof artifacts.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

CASES = (
    (
        "field-set-mismatch",
        """import UmsdLean.GenReferenceChecks

#umsd_assert_candidate_fields_transitive
  UMSDGenVerification.group_left_cancel_through_helper_two =>
  [law_AX_LEFT_UNIT_b623173513]
""",
        "transitive candidate field dependency mismatch",
    ),
    (
        "opaque-local-helper",
        """import UmsdLean.GenReferenceChecks

namespace UMSDGenVerification
axiom scratch_opaque_helper : True
theorem scratch_opaque_root : True := scratch_opaque_helper
end UMSDGenVerification

#umsd_assert_candidate_fields_transitive
  UMSDGenVerification.scratch_opaque_root => []
""",
        "refuses local declaration without an inspectable value",
    ),
)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="umsd-field-audit-") as directory:
        for name, source, expected_diagnostic in CASES:
            source_path = Path(directory) / f"{name}.lean"
            source_path.write_text(source, encoding="utf-8")
            try:
                result = subprocess.run(
                    ["lake", "env", "lean", str(source_path)],
                    cwd=PROJECT_ROOT,
                    capture_output=True,
                    text=True,
                    timeout=120,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise SystemExit(f"{name}: Lean audit test could not run: {exc}") from exc

            combined = result.stdout + result.stderr
            if result.returncode == 0:
                raise SystemExit(f"{name}: expected Lean compilation to fail closed")
            if expected_diagnostic not in combined:
                raise SystemExit(
                    f"{name}: expected diagnostic {expected_diagnostic!r} was absent\n{combined}"
                )
            print(f"PASS {name}: rejected as expected")

    print("Both transitive field-audit negative controls passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
