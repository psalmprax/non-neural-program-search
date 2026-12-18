"""Exercise the real setuptools hook on a small package, not the NNPS engine."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from probe_package import wheel_from_sdist
NATIVE = ('xe.c', 'dom_b64.h', 'dom_bv.h', 'dom_dc.h', 'dom_il.h',
          'dom_qphase.h', 'dom_st.h', 'sx.c', 'cmx.c',
          'ctxmix.c', 'treeval.c', 'relkern.c')


# The fixture builds with this interpreter's setuptools and wheel. Skip locally
# when either is missing; CI installs both, so there a missing one must fail.
MISSING = [m for m in ('setuptools', 'wheel') if importlib.util.find_spec(m) is None]


class NativePackagingTests(unittest.TestCase):
    @unittest.skipIf(MISSING and not os.environ.get('CI'),
                     f"needs {', '.join(MISSING)} in this interpreter")
    def test_sdist_round_trip_wheel_and_installed_native_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            project = work / 'project'
            project.mkdir()
            for name in ('setup.py', 'MANIFEST.in'):
                shutil.copyfile(ROOT / name, project / name)
            (project / 'pyproject.toml').write_text('''[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"
[project]
name = "nnps-packaging-fixture"
version = "0.1"
[tool.setuptools]
package-dir = {"" = "src"}
py-modules = ["fixture_engine"]
''')
            src = project / 'src'
            src.mkdir()
            (src / 'fixture_engine.py').write_text('''from pathlib import Path
HERE = Path(__file__).parent
''')
            for name in NATIVE:
                (src / name).write_text('/* fixture: ' + name + ' */\n')
            # build from the sdist rather than from the original checkout
            def command(cwd, *args):
                env = {k:v for k,v in os.environ.items() if k not in ('PYTHONPATH', 'PYTHONHOME')}
                p = subprocess.run([sys.executable, *args], cwd=cwd, env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, timeout=120)
                self.assertEqual(p.returncode, 0, p.stdout)
            command(project, 'setup.py', 'sdist')
            archive, = (project / 'dist').glob('*.tar.gz')
            extracted = work / 'extracted'
            with tarfile.open(archive, 'r:gz') as f:
                names = f.getnames()
                for name in NATIVE:
                    self.assertTrue(any(p.endswith('/src/' + name) for p in names), name)
                f.extractall(extracted, filter='data')
            source, = extracted.iterdir()
            # The actual probe path builds from the archive, with the local
            # fixture backend to avoid a package-index dependency in this test.
            env = dict(os.environ, PIP_NO_INDEX='1')
            result, wheels = wheel_from_sdist(archive, work, env, build_isolation=False)
            self.assertEqual(result['status'], 'PASS', result['log'])
            wheel, = wheels
            installed = work / 'installed'
            command(work, '-m', 'pip', 'install', '--no-deps', '--no-index', '--target', str(installed), str(wheel))
            with zipfile.ZipFile(wheel) as f:
                self.assertTrue(set(NATIVE).issubset(f.namelist()))
            command(work, '-I', '-c', '''import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import fixture_engine
assert fixture_engine.HERE.resolve() == Path(sys.argv[1]).resolve()
for name in sys.argv[2:]:
    assert (fixture_engine.HERE/name).read_text() == '/* fixture: '+name+' */\\n'
''', str(installed), *NATIVE)


if __name__ == '__main__':
    unittest.main()
