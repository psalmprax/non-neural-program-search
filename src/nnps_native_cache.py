"""First-use GCC builds for trusted, standalone C sources in a writable cache.

This is not a sandbox, an authenticated binary store or a hermetic build.
The caller must trust the compiler, source and cache directory. Local quoted
headers are not supported by this helper; callers with those inputs must
supply a different build contract.
"""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile


@lru_cache(maxsize=16)
def _compiler_identity(compiler, stat_key, native):
    def query(*args):
        return subprocess.check_output([compiler, *args], timeout=30)

    parts = [query('--version'), query('-dumpmachine')]
    if native:
        parts.append(query('-march=native', '-Q', '--help=target'))
    return [hashlib.sha256(part).hexdigest() for part in parts]


def build_shared(source, flags, link=()):
    """Return the content-keyed .so path; preserve the supplied compiler flags.

    Build a snapshot in a private temporary directory and publish only on
    successful compilation. Concurrent cold builders may duplicate work;
    their outputs are published by atomic replacement on the same filesystem.
    """
    source = Path(source).resolve(strict=True)
    payload = source.read_bytes()
    flags, link = tuple(flags), tuple(link)
    compiler = shutil.which('gcc')
    if compiler is None:
        raise FileNotFoundError('gcc is required for first-use native compilation')
    compiler = str(Path(compiler).resolve(strict=True))
    st = Path(compiler).stat()
    stat_key = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
    identity = _compiler_identity(compiler, stat_key, '-march=native' in flags)
    contract = json.dumps(['standalone-v1', source.name, compiler, identity,
                           platform.system(), platform.machine(), flags, link],
                          separators=(',', ':')).encode()
    digest = hashlib.sha256(contract + b'\0' + payload).hexdigest()
    cache = Path(os.environ.get('NNPS_BUILD') or Path.home() / '.cache' / 'nnps')
    cache = (cache / 'standalone-v1').resolve()
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    output = cache / f'lib{source.stem}_{digest}.so'
    if output.is_file() and output.stat().st_size:
        return str(output)
    with tempfile.TemporaryDirectory(prefix='build-', dir=cache) as tmp:
        work = Path(tmp)
        snapshot = work / source.name
        snapshot.write_bytes(payload)
        candidate = work / 'output.so'
        subprocess.run([compiler, *flags, '-o', str(candidate), str(snapshot), *link],
                       cwd=work, check=True, timeout=120)
        if not candidate.is_file() or not candidate.stat().st_size:
            raise RuntimeError('compiler did not produce a shared library')
        os.replace(candidate, output)
    return str(output)
