import numpy as np
import pytest

from umsd.raw_weak_discovery import discover_raw


def test_holdout_overlap_and_copy():
    x = np.arange(100.0)
    for validation in (x.copy(), x[2:], x[::-1]):
        with pytest.raises(ValueError, match="independent"):
            discover_raw((x, x + 1, x + 2), validation, dt=0.1, method="weak_gated")
