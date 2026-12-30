from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from audit_codebase import inspect_file, inventory
from probe_package import wheel_members_sha256, wheel_python_sha256, members, run, probe, required_checks_pass, REQUIRED_SMOKES, SMOKE, wheel_from_sdist


class EngineeringAuditTests(unittest.TestCase):
    def test_decisions_nested_and_annotations(self):
        f=inspect_file('src/pkg/m.py','''def outer(x: int, /, *, y=0) -> int:
    if x and y:
        return 1
    def inner(z):
        return 1 if z else 2
    return sum(i for i in range(x) if i)
''')
        a,b=f['functions']
        self.assertEqual((a['decisions'],b['decisions']),(4,1))
        self.assertEqual((a['parameters'],a['annotated_parameters'],a['return_annotated']),(2,1,True))
        self.assertEqual(b['name'],'outer.inner')

    def test_relative_imports(self):
        f=inspect_file('src/pkg/sub/m.py','from .. import util\nfrom .other import X\nimport scripts.a\n')
        self.assertEqual([x['target'] for x in f['imports']],['pkg.util','pkg.sub.other.X','scripts.a'])
        self.assertIsNone(inspect_file('src/a.py','from . import bad')['imports'][0]['target'])

    def test_inventory_git_and_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def g(*a): subprocess.run(['git','-C',tmp,*a],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            g('init'); (root/'src').mkdir(); (root/'scripts').mkdir()
            (root/'src/a.py').write_text('import scripts.study\ndef f(): pass\n')
            (root/'src/b.py').write_text('def broken(\n')
            (root/'scripts/study.py').write_text('x=1\n')
            g('add','.');g('-c','user.name=Test','-c','user.email=test@example.invalid','commit','-m','fixture')
            r=inventory(root)
            self.assertFalse(r['tracked_dirty']); self.assertEqual(r['counts']['parse_errors'],1)
            self.assertEqual(r['suspicious_edges'][0]['target'],'scripts/study.py')
            self.assertEqual(r,inventory(root))
            (root/'src/a.py').write_text('x=2\n')
            self.assertTrue(inventory(root)['tracked_dirty'])

    def test_probe_status_and_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'x.whl'
            with zipfile.ZipFile(p,'w') as z: z.writestr('b',''); z.writestr('a','')
            self.assertEqual(members(p),['a','b'])
            self.assertEqual(run([sys.executable,'-c','print(1)'],tmp,None)['status'],'PASS')
            self.assertEqual(run([sys.executable,'-c','raise SystemExit(4)'],tmp,None)['returncode'],4)
            self.assertEqual(run([sys.executable,'-c','import time;time.sleep(2)'],tmp,None,timeout=.05)['status'],'TIMEOUT')

    def test_probe_blocked_build_is_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch('probe_package.subprocess.check_output',return_value='abc\n'), \
                    patch('probe_package.run',return_value={'status':'FAIL','returncode':1,'log':'fixture failure'}) as call:
                r=probe(tmp)
            self.assertEqual(call.call_count,2)
            self.assertEqual(r['revision'],'abc')
            self.assertEqual(r['install']['status'],'BLOCKED')
            self.assertEqual(r['smokes'],{})

    def test_required_smoke_gate_fails_closed(self):
        good = {'builds': {k:{'status':'PASS'} for k in ('wheel','sdist')},
                'install': {'status':'PASS'},
                'smokes': {k:{'status':'PASS'} for k in REQUIRED_SMOKES}}
        self.assertTrue(required_checks_pass(good))
        for status in ('FAIL','TIMEOUT','ERROR','BLOCKED'):
            good['smokes']['voc_dc']['status'] = status
            self.assertFalse(required_checks_pass(good))
        good['smokes'].pop('voc_dc')
        self.assertFalse(required_checks_pass(good))
        good['smokes']['voc_dc'] = {'status':'PASS'}
        good['builds'].pop('sdist')
        self.assertFalse(required_checks_pass(good))
        self.assertFalse(required_checks_pass({}))

    def test_every_required_smoke_is_enforced(self):
        compile(SMOKE, '<installed-smoke>', 'exec')
        self.assertEqual(len(REQUIRED_SMOKES), 16)
        self.assertIn('umsd.axiom_proposer_v3', REQUIRED_SMOKES)
        self.assertEqual(len(set(REQUIRED_SMOKES)), len(REQUIRED_SMOKES))
        for name in REQUIRED_SMOKES:
            report = {'builds': {k:{'status':'PASS'} for k in ('wheel','sdist')},
                      'install': {'status':'PASS'},
                      'smokes': {k:{'status':'PASS'} for k in REQUIRED_SMOKES}}
            self.assertTrue(required_checks_pass(report))
            report['smokes'][name]['status'] = 'FAIL'
            self.assertFalse(required_checks_pass(report), name)
            report['smokes'].pop(name)
            self.assertFalse(required_checks_pass(report), name)

    def test_sdist_gate_requires_archive_build_and_origin(self):
        good = {'builds': {k:{'status':'PASS'} for k in ('wheel','sdist')},
                'install': {'status':'PASS'},
                'smokes': {k:{'status':'PASS'} for k in REQUIRED_SMOKES}}
        self.assertFalse(required_checks_pass(good, from_sdist=True))
        good['wheel_source'] = 'checkout'
        good['sdist_roundtrip'] = {'status':'PASS'}
        self.assertFalse(required_checks_pass(good, from_sdist=True))
        good['wheel_source'] = 'sdist'
        self.assertTrue(required_checks_pass(good, from_sdist=True))
        good['sdist_roundtrip']['status'] = 'FAIL'
        self.assertFalse(required_checks_pass(good, from_sdist=True))

    def test_sdist_missing_output_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch('probe_package.run', return_value={'status':'PASS','returncode':0,'log':''}):
                result, wheels = wheel_from_sdist(Path(tmp)/'fixture.tar.gz', Path(tmp), {})
            self.assertEqual(result['status'], 'FAIL')
            self.assertEqual(wheels, [])

    def test_wheel_python_hash_covers_contents_and_multiple_chunks(self):
        from hashlib import sha256
        with tempfile.TemporaryDirectory() as folder:
            wheel = Path(folder) / 'fixture.whl'
            payload = b'1234567890' * 17000
            with zipfile.ZipFile(wheel, 'w') as archive:
                archive.writestr('kernel.py', payload)
                archive.writestr('ignored.txt', b'not Python')
                archive.writestr('kernel.c', payload)
                archive.writestr('dom_x.h', b'#define X 1')
            self.assertEqual(wheel_python_sha256(wheel), {'kernel.py': sha256(payload).hexdigest()})
            self.assertEqual(wheel_members_sha256(wheel, ('.c', '.h')), {
                'kernel.c': sha256(payload).hexdigest(), 'dom_x.h': sha256(b'#define X 1').hexdigest()})

    def test_sdist_probe_installs_only_derived_wheel(self):
        calls = []
        def fake(cmd, cwd, env, timeout=300):
            calls.append(cmd)
            if '--wheel' in cmd:
                p = Path(cmd[cmd.index('--outdir')+1])/'direct.whl'
                with zipfile.ZipFile(p, 'w') as z: z.writestr('direct.py','')
            if '--sdist' in cmd:
                import tarfile
                p = Path(cmd[cmd.index('--outdir')+1])/'fixture.tar.gz'
                with tarfile.open(p, 'w:gz'): pass
            if '--wheel-dir' in cmd:
                p = Path(cmd[cmd.index('--wheel-dir')+1])/'derived.whl'
                with zipfile.ZipFile(p, 'w') as z: z.writestr('derived.py','')
            return {'status':'PASS','returncode':0,'log':''}
        with tempfile.TemporaryDirectory() as tmp:
            with patch('probe_package.subprocess.check_output', return_value='abc\n'), patch('probe_package.run', side_effect=fake):
                r = probe(tmp, from_sdist=True)
        self.assertTrue(required_checks_pass(r, from_sdist=True))
        self.assertEqual(r['sdist_wheel_members'], ['derived.py'])
        self.assertEqual(list(r['installed_wheel_python_sha256']), ['derived.py'])
        installs = [c for c in calls if 'install' in c]
        self.assertEqual(len(installs), 1)
        self.assertTrue(installs[0][-1].endswith('derived.whl[core-tests]'))

    def test_probe_success_uses_separate_environment(self):
        calls=[]
        def fake(cmd,cwd,env,timeout=300):
            calls.append((cmd,Path(cwd),env))
            if '--wheel' in cmd:
                p=Path(cmd[cmd.index('--outdir')+1])/'fixture.whl'
                with zipfile.ZipFile(p,'w') as z: z.writestr('nnps/__init__.py','')
            return {'status':'PASS','returncode':0,'log':''}
        with tempfile.TemporaryDirectory() as tmp:
            with patch('probe_package.subprocess.check_output',return_value='abc\n'),patch('probe_package.run',side_effect=fake):
                r=probe(tmp)
            self.assertEqual(r['install']['status'],'PASS')
            self.assertEqual(set(r['smokes']),set(REQUIRED_SMOKES))
            self.assertTrue(all(cwd!=Path(tmp) for _,cwd,_ in calls))
            self.assertTrue(all('PYTHONPATH' not in env for _,_,env in calls))
            self.assertTrue(all('-I' in cmd for cmd,_,_ in calls[-len(REQUIRED_SMOKES):]))


if __name__=='__main__': unittest.main()
