"""Source mutation controls for the actual shared identity module."""
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'src' / 'scientia_x' / '_retention_identity.py'


class RetentionIdentityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        helper = self.root / SOURCE.name
        shutil.copyfile(SOURCE, helper)
        (self.root / 'continuation.py').write_bytes(b'continuation fixture\n')
        (self.root / 'retention_plan.py').write_bytes(b'planner fixture\n')
        spec = importlib.util.spec_from_file_location('identity_fixture', helper)
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)

    def identities(self):
        return self.mod.continuation_id(), self.mod.planner_id()

    def mutate(self, name):
        with (self.root / name).open('ab') as out:
            out.write(b'# change\n')

    def test_stable_and_domain_separated(self):
        a, b = self.identities()
        self.assertEqual(self.identities(), (a, b))
        self.assertNotEqual(a, b)
        self.assertEqual(len(bytes.fromhex(a)), 32)
        self.assertEqual(len(bytes.fromhex(b)), 32)

    def test_planner_change_only_invalidates_plan(self):
        a, b = self.identities()
        self.mutate('retention_plan.py')
        self.assertEqual(self.mod.continuation_id(), a)
        self.assertNotEqual(self.mod.planner_id(), b)

    def test_continuation_change_invalidates_both(self):
        a, b = self.identities()
        self.mutate('continuation.py')
        self.assertNotEqual(self.mod.continuation_id(), a)
        self.assertNotEqual(self.mod.planner_id(), b)

    def test_identity_helper_change_invalidates_both(self):
        a, b = self.identities()
        self.mutate(SOURCE.name)
        self.assertNotEqual(self.mod.continuation_id(), a)
        self.assertNotEqual(self.mod.planner_id(), b)

    def test_missing_source_never_generates_identity(self):
        (self.root / 'continuation.py').unlink()
        with self.assertRaises(FileNotFoundError):
            self.mod.continuation_id()
        with self.assertRaises(FileNotFoundError):
            self.mod.planner_id()


if __name__ == '__main__':
    unittest.main()
