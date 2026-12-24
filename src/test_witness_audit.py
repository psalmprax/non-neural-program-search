"""Regression cases for previously tolerated drift in learned orders."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "scripts"), *sys.path]):
    from audit_witness_search import check_replay


class WitnessAuditTests(unittest.TestCase):
    def test_strict_even_on_one_changed_learned_row(self):
        row = dict(seed=1, split="test", digest="p", verdict="ok", survivors=2,
                   arms={"adaptive": dict(checks=10000, prefix=[1, 2, 0], search_ns=30)})
        saved = [deepcopy(row) for _ in range(144)]
        report = dict(result_sha256="work", survivors_sha256="sets")
        fresh = deepcopy(saved)
        arm = fresh[0]["arms"]["adaptive"]
        arm.update(search_ns=90, prefix=(1, 2, 0))
        check_replay(saved, fresh, report, "work", "sets")
        for field, value in (("checks", 10001), ("prefix", (2, 1, 0))):
            with patch.dict(arm, {field: value}), self.assertRaisesRegex(ArithmeticError, "drift"):
                check_replay(saved, fresh, report, "work", "sets")
        with self.assertRaisesRegex(ArithmeticError, "survivor identities"):
            check_replay(saved, fresh, report, "work", "different")
        with self.assertRaisesRegex(ArithmeticError, "work digest"):
            check_replay(saved, fresh, report, "other", "sets")
