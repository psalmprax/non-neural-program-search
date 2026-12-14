"""Historical preflight tests without invoking expensive archived studies."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('archive_fixture', Path(__file__).resolve().parents[1] / 'src/nnps/_archive.py')
archive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)


class ArchiveBoundaryTests(unittest.TestCase):
    def test_installed_layout_is_rejected_even_with_results_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'results').mkdir()
            with self.assertRaisesRegex(archive.ArchiveUnavailable, 'source checkout'):
                archive.require_tasks(root / 'site-packages/nnps/regress.py', ['seq'])

    def test_checkout_and_selected_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'src/nnps/regress.py'
            results = root / 'results'
            results.mkdir()
            with self.assertRaisesRegex(archive.ArchiveUnavailable, 'results18_regress.json'):
                archive.require_tasks(source, ['seq'])
            (results / 'results18_regress.json').write_text('{}')
            self.assertEqual(archive.require_tasks(source, ['seq']), results)
            with self.assertRaisesRegex(archive.ArchiveUnavailable, 'results11_3_hyb.json'):
                archive.require_tasks(source, ['deepcoder'])

    def test_no_tasks_or_unknown_never_claim_success(self):
        for tasks in ([], ['unknown'], ['seq', 'unknown']):
            with self.assertRaisesRegex(archive.ArchiveUnavailable, 'Select one or more'):
                archive.require_tasks('/tmp/src/nnps/regress.py', tasks)


if __name__ == '__main__':
    unittest.main()
