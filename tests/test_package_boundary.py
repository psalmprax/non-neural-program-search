import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_package_boundary import audit as audit_receipts, components, gate


def audit(inventory, direct, derived):
    """Provide equal fixture hashes unless a test explicitly supplies them."""
    direct, derived = copy.deepcopy(direct), copy.deepcopy(derived)
    for probe, members in ((direct, direct.get('artifacts', {}).get('fixture.whl', [])),
                           (derived, derived.get('sdist_wheel_members', []))):
        probe.setdefault('installed_wheel_python_sha256', dict.fromkeys(members, '0'*64))
        probe.setdefault('installed_wheel_native_source_sha256',
                         dict.fromkeys((m for m in members if m.endswith(('.c', '.h'))), '0'*64))
    return audit_receipts(inventory, direct, derived)


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        paths = ['src/nnps/regress.py', 'src/run18.py', 'src/a.py', 'src/b.py', 'src/c.py']
        self.inv = dict(revision='fixture', tracked_dirty=False, errors=[],
                        files=[{'path': p} for p in paths],
                        packaging={'package-dir': {'': 'src'}, 'packages': ['nnps'],
                                   'py-modules': ['a', 'b']}, local_edges=[
                            [paths[0], paths[1]], [paths[2], paths[3]], [paths[3], paths[2]]])
        members = ['nnps/regress.py', 'a.py', 'b.py']
        self.direct = dict(revision='fixture', wheel_source='checkout',
                           builds={k: {'status': 'PASS'} for k in ('wheel', 'sdist')},
                           artifacts={'fixture.whl': members}, install={'status': 'PASS'})
        self.derived = copy.deepcopy(self.direct)
        self.derived.update(wheel_source='sdist', sdist_roundtrip={'status': 'PASS'},
                            sdist_wheel_members=list(members))

    def test_exact_archive_exception_and_cycle(self):
        r = audit(self.inv, self.direct, self.derived)
        self.assertTrue(gate(r))
        self.assertEqual(r['archive_only_edges'], [('src/nnps/regress.py', 'src/run18.py')])
        self.assertEqual(r['packaged_static_cycles'], [['src/a.py', 'src/b.py']])
        self.assertEqual(r, audit(self.inv, self.direct, self.derived))

    def test_new_omission_not_covered_by_archive_exception(self):
        self.inv['local_edges'].append(['src/a.py', 'src/run18.py'])
        r = audit(self.inv, self.direct, self.derived)
        self.assertFalse(gate(r))
        self.assertEqual(r['unreviewed_omitted_edges'], [('src/a.py', 'src/run18.py')])

    def test_wheel_difference_and_unknown_file(self):
        self.derived['sdist_wheel_members'] += ['c.py', 'unknown.py']
        r = audit(self.inv, self.direct, self.derived)
        self.assertFalse(gate(r))
        self.assertEqual(r['derived_only'], ['src/c.py', 'src/unknown.py'])
        self.assertEqual(r['unmapped_wheel_sources'], ['src/unknown.py'])

    def test_spread_sources_are_counted(self):
        for scheme in ('purelib', 'platlib'):
            with self.subTest(scheme=scheme):
                self.derived['sdist_wheel_members'] = [
                    'nnps/regress.py', f'fixture.data/{scheme}/a.py', 'b.py',
                    'fixture.data/scripts/example.py', 'fixture.dist-info/example.py']
                r = audit(self.inv, self.direct, self.derived)
                self.assertEqual(r['packaged_python_sources'], 3)
                self.assertTrue(gate(r))
                self.derived['sdist_wheel_members'].append(f'fixture.data/{scheme}/extra.py')
                r = audit(self.inv, self.direct, self.derived)
                self.assertEqual(r['unmapped_wheel_sources'], ['src/extra.py'])
                self.assertFalse(gate(r))

    def test_ambiguous_installed_path_rejected(self):
        for duplicate in ('a.py', 'fixture.data/purelib/a.py', 'fixture.data/platlib/a.py'):
            with self.subTest(duplicate=duplicate):
                self.derived['sdist_wheel_members'] = ['nnps/regress.py', 'a.py', 'b.py', duplicate]
                with self.assertRaisesRegex(ValueError, 'duplicate installed Python path'):
                    audit(self.inv, self.direct, self.derived)

    def test_same_inventory_different_python_bytes_fails_gate(self):
        members = self.derived['sdist_wheel_members']
        self.derived['installed_wheel_python_sha256'] = dict.fromkeys(members, '0'*64)
        self.derived['installed_wheel_python_sha256']['a.py'] = 'f'*64
        report = audit(self.inv, self.direct, self.derived)
        self.assertEqual(report['differing_python_payloads'], ['src/a.py'])
        self.assertFalse(gate(report))
        self.derived['installed_wheel_python_sha256']['a.py'] = 'non-digest'
        with self.assertRaisesRegex(ValueError, 'malformed installed Python hash'):
            audit(self.inv, self.direct, self.derived)

    def test_c_source_payloads_and_destinations(self):
        self.direct['artifacts']['fixture.whl'] += ['kernel.c', 'domain.h']
        self.derived['sdist_wheel_members'] += ['fixture.data/purelib/kernel.c', 'other.h']
        report = audit(self.inv, self.direct, self.derived)
        self.assertEqual(report['checkout_only_native_sources'], ['src/domain.h'])
        self.assertEqual(report['sdist_only_native_sources'], ['src/other.h'])
        self.assertFalse(gate(report))
        self.derived['sdist_wheel_members'][-1] = 'domain.h'
        self.assertTrue(gate(audit(self.inv, self.direct, self.derived)))
        self.derived['installed_wheel_native_source_sha256'] = {
            'fixture.data/purelib/kernel.c': '1'*64, 'domain.h': '0'*64}
        report = audit(self.inv, self.direct, self.derived)
        self.assertEqual(report['differing_native_sources'], ['src/kernel.c'])
        self.assertFalse(gate(report))

    def test_missing_hash_receipt_cannot_pass(self):
        with self.assertRaisesRegex(ValueError, 'Python hashes required'):
            audit_receipts(self.inv, self.direct, self.derived)

    def test_wrong_revision_and_failed_roundtrip(self):
        self.derived['revision'] = 'other'
        with self.assertRaises(ValueError):
            audit(self.inv, self.direct, self.derived)
        self.derived['revision'] = 'fixture'
        self.derived['sdist_roundtrip']['status'] = 'FAIL'
        with self.assertRaises(ValueError):
            audit(self.inv, self.direct, self.derived)

    def test_dirty_and_missing_wheel(self):
        self.inv['tracked_dirty'] = True
        with self.assertRaises(ValueError):
            audit(self.inv, self.direct, self.derived)
        self.inv['tracked_dirty'] = False
        self.direct['artifacts'] = {}
        with self.assertRaises(ValueError):
            audit(self.inv, self.direct, self.derived)

    def test_declared_but_missing_from_both_wheels(self):
        self.inv['packaging']['py-modules'].append('c')
        r = audit(self.inv, self.direct, self.derived)
        self.assertFalse(gate(r))
        self.assertEqual(r['declared_missing'], ['src/c.py'])

    def test_unsupported_layout_and_failed_install(self):
        self.direct['install']['status'] = 'FAIL'
        with self.assertRaises(ValueError):
            audit(self.inv, self.direct, self.derived)
        self.direct['install']['status'] = 'PASS'
        self.inv['packaging']['packages'] = {'find': {}}
        with self.assertRaises(ValueError):
            audit(self.inv, self.direct, self.derived)

    def test_opt_in_acyclic_gate(self):
        r = audit(self.inv, self.direct, self.derived)
        self.assertTrue(gate(r))
        self.assertFalse(gate(r, require_acyclic=True))
        self.inv['local_edges'].remove(['src/b.py', 'src/a.py'])
        self.assertTrue(gate(audit(self.inv, self.direct, self.derived), require_acyclic=True))

    def test_nonrecursive_components(self):
        vertices = {str(i) for i in range(1100)}
        edges = [(str(i), str(i+1)) for i in range(1099)] + [('1099', '0')]
        self.assertEqual(components(vertices, edges), [sorted(vertices)])


if __name__ == '__main__':
    unittest.main()
