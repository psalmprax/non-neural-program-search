"""Real compiler and loader checks for standalone native-cache ownership."""
import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from nnps_native_cache import build_shared

FLAGS = ('-O3', '-shared', '-fPIC', '-std=gnu11')


@unittest.skipUnless(shutil.which('gcc'), 'requires gcc')
class NativeCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = self.root / 'installed'
        self.src.mkdir()
        self.source = self.src / 'fixture.c'
        self.source.write_text('int answer(void) { return 42; }\n')
        self.cache = self.root / 'cache'
        self.env = patch.dict(os.environ, {'NNPS_BUILD': str(self.cache)})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_build_reuse_and_source_invalidation(self):
        self.src.chmod(0o555)
        try:
            first = Path(build_shared(self.source, FLAGS))
            self.assertTrue(first.is_relative_to(self.cache))
            self.assertEqual(ctypes.CDLL(str(first)).answer(), 42)
            before = first.stat().st_mtime_ns
            self.assertEqual(build_shared(self.source, FLAGS), str(first))
            self.assertEqual(first.stat().st_mtime_ns, before)
            self.assertEqual(list(self.src.iterdir()), [self.source])
        finally:
            self.src.chmod(0o755)
        stamp = self.source.stat().st_mtime_ns
        self.source.write_text('int answer(void) { return 43; }\n')
        os.utime(self.source, ns=(stamp, stamp))
        second = Path(build_shared(self.source, FLAGS))
        self.assertNotEqual(first, second)
        self.assertEqual(ctypes.CDLL(str(second)).answer(), 43)
        self.assertEqual(ctypes.CDLL(str(first)).answer(), 42)

    def test_flags_and_native_target(self):
        regular = build_shared(self.source, FLAGS)
        changed = build_shared(self.source, ('-O0', *FLAGS[1:]))
        native = build_shared(self.source, ('-march=native', *FLAGS))
        self.assertEqual(len({regular, changed, native}), 3)
        self.assertEqual(ctypes.CDLL(native).answer(), 42)

    def test_failed_build_leaves_no_published_library(self):
        self.source.write_text('not valid C;\n')
        with self.assertRaises(subprocess.CalledProcessError):
            build_shared(self.source, FLAGS)
        self.assertEqual(list((self.cache / 'standalone-v1').iterdir()), [])

    def test_missing_compiler_is_explicit(self):
        with patch('nnps_native_cache.shutil.which', return_value=None):
            with self.assertRaisesRegex(FileNotFoundError, 'gcc'):
                build_shared(self.source, FLAGS)
        self.assertFalse(self.cache.exists())

    def test_concurrent_cold_builds(self):
        code = ('import sys,ctypes; sys.path.insert(0,sys.argv[1]); '
                'from nnps_native_cache import build_shared; '
                'p=build_shared(sys.argv[2],sys.argv[3:]); '
                'assert ctypes.CDLL(p).answer()==42; print(p)')
        cmd = [sys.executable, '-I', '-c', code,
               str(Path(__file__).resolve().parents[1] / 'src'), str(self.source), *FLAGS]
        processes = [subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                     for _ in range(3)]
        paths = []
        try:
            for proc in processes:
                out, err = proc.communicate(timeout=150)
                self.assertEqual(proc.returncode, 0, err)
                paths.append(out.strip())
        finally:
            for proc in processes:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate()
        self.assertEqual(len(set(paths)), 1)
        self.assertEqual(list((self.cache / 'standalone-v1').iterdir()), [Path(paths[0])])


if __name__ == '__main__':
    unittest.main()
