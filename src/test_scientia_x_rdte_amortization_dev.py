"""Exercise the development-only reporter in the discovery regression suite."""

import runpy
from pathlib import Path


def test_rdte_development_amortization_synthetic_controls():
    script = Path(__file__).resolve().parents[1] / "scripts" / "rdte_amortization_dev.py"
    runpy.run_path(str(script), run_name="__main__")
