"""ENG-02: characterize wheel/sdist and isolated install; failures are explicit data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import zipfile

SMOKE = """import importlib, pathlib, sys
m = importlib.import_module(sys.argv[1])
path = pathlib.Path(m.__file__).resolve()
assert path.is_relative_to(pathlib.Path(sys.prefix).resolve()), str(path)
print(path)
if sys.argv[1] == 'xe':
    import voc_bv
    e = m.Engine(voc_bv)
    assert e.lib.xe_nfun() == len(voc_bv.FUNCS)
    print('native ABI smoke passed')
elif sys.argv[1] == 'voc_dc':
    import xe
    assert 'run24' not in sys.modules
    engine = xe.Engine(m)
    assert m.DOM_SETUP == (50, 1)
    for name, args, expected in (
        ('TAKE', [-1, [1, 2, 3]], [1, 2]),
        ('DROP', [-2, [1, 2, 3]], [2, 3]),
        ('ACCESS', [-1, [1, 2]], None),
        ('MAP(*4)', [[12]], [48]),
        ('MAP(*4)', [[13]], None),
    ):
        f = m.NAMES.index(name)
        assert m.apply(f, args) == engine.apply(f, args) == expected
    print('DeepCoder native/Python boundary checks passed')
elif sys.argv[1] == 'deepcoder':
    feat, n, cards = m.make_featurizer()
    task = {'sig': [m.L_], 'ins': [[[1, 2]], [[3, 4]]],
            'outs': [[2, 3], [4, 5]], 'out_type': m.L_}
    row = feat([x[0] for x in task['ins']], task['outs'])
    assert len(row) == n == len(cards) and n > 6
    assert tuple(row[:6]) == (1, 0, 20, 2, 1, 22), row[:6]
    assert all(0 <= v < c for v, c in zip(row, cards))
    task_row = m.task_features(task, feat, n)
    assert len(task_row) == 2*n+2 and tuple(task_row[:n]) == tuple(row)
    assert task_row[n:2*n] == [0]*n
    print('DeepCoder feature generation passed')
elif sys.argv[1] == 'nnps.chain':
    for name in ('dsl','featsynth','reglang','autofeat','klearn','lab',
                 'manylearn','manyops','seqmodels'):
        dep = importlib.import_module(name)
        assert pathlib.Path(dep.__file__).resolve().is_relative_to(pathlib.Path(sys.prefix).resolve()), name
    a = m.Actions([])
    assert a.K == m.NPRIM == 24
    rev = m.NAMES.index('rev')
    assert a.funcs[rev]([3, 1, 2]) == m.run([rev], [3, 1, 2]) == [2, 1, 3]
    print('Chain dependency and primitive replay passed')
elif sys.argv[1] == 'nnps.strings':
    ex = [(['ab', 'cd'], 'abcd'), (['x', 'yz'], 'xyz'), (['hello', ' w'], 'hello w')]
    r = m.synthesize_strings(ex, time_limit=None, max_exec=100000, unify=False)
    assert r and 'Concatenate' in r['text'], r
    assert all(r['run'](x) == y for x, y in ex)
    assert r['run'](['Q', 'rst']) == 'Qrst'
    print('Bounded string synthesis and new-input replay passed')
elif sys.argv[1] == 'nnps.sequence':
    import os
    import numpy as np
    import ctxmix
    import gru_char
    import tokctx
    from nnps import Config, System
    system = System(Config(), log=lambda msg: None)
    for low_bits in (None, 1):
        model = system.sequence_model('tokens', nbits=3, low_bits=low_bits)
        model.fit([[0, 1, 2, 3]*16, [2, 3, 0, 1]*16])
        bits = model.bits([0, 1, 2, 3]*8)
        assert bits.shape == (33,) and np.isfinite(bits).all()
        assert bits[0] == 0 and (bits >= -1e-9).all()
        lib = pathlib.Path(model.m.lib._name).resolve()
        assert lib.is_relative_to(pathlib.Path(os.environ['NNPS_BUILD']).resolve())
        if low_bits is None:
            dist = model.next_dist()
            assert dist.shape == (8,) and (dist >= 0).all()
            assert abs(float(dist.sum()) - 1) < 1e-9
    print('Sequence fitting, scoring and native cache passed')
elif sys.argv[1] in ('distsearch', 'genrel'):
    import os
    lib = m._lib() if sys.argv[1] == 'distsearch' else m._rk()
    symbols = ('trees_raw', 'state_eval') if sys.argv[1] == 'distsearch' else ('rk_reduce', 'rk_vector')
    assert all(callable(getattr(lib, name)) for name in symbols)
    assert pathlib.Path(lib._name).resolve().is_relative_to(pathlib.Path(os.environ['NNPS_BUILD']).resolve())
    print('State guidance native load and cache passed')
elif sys.argv[1] == 'nnps.regress':
    for action in (lambda: m.main(['seq']), m.seq_checks):
        try:
            action()
        except m.ArchiveUnavailable as exc:
            assert 'source checkout' in str(exc), exc
        else:
            raise AssertionError('installed archival regression did not refuse')
    assert 'run18' not in sys.modules
    print('Installed historical regression refuses without source archive')
elif sys.argv[1] in ('sx', 'cmx'):
    import ctypes
    native = m._build() if sys.argv[1] == 'sx' else m.build()
    ctypes.CDLL(native)
    print('native library load passed')
"""


REQUIRED_SMOKES = ('nnps','scientia_x','umsd','umsd.axiom_proposer_v3','qphase_n','xe','sx','cmx','voc_dc',
                   'deepcoder','nnps.chain','nnps.strings','nnps.sequence','distsearch','genrel','nnps.regress')


def required_checks_pass(report, *, from_sdist=False):
    return ((not from_sdist or (report.get('wheel_source') == 'sdist'
                               and report.get('sdist_roundtrip', {}).get('status') == 'PASS'))
            and all(report.get('builds', {}).get(k, {}).get('status') == 'PASS' for k in ('wheel','sdist'))
            and report.get('install', {}).get('status') == 'PASS'
            and all(report.get('smokes', {}).get(k, {}).get('status') == 'PASS' for k in REQUIRED_SMOKES))


def run(cmd, cwd, env, timeout=300):
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, errors='replace', timeout=timeout)
        return dict(status='PASS' if p.returncode==0 else 'FAIL', returncode=p.returncode, log=p.stdout[-16000:])
    except subprocess.TimeoutExpired as e:
        log = e.stdout or ''
        if isinstance(log, bytes): log = log.decode(errors='replace')
        return dict(status='TIMEOUT', returncode=None, log=log[-16000:])
    except OSError as e:
        return dict(status='ERROR', returncode=None, log=str(e))


def members(path):
    if path.suffix=='.whl':
        with zipfile.ZipFile(path) as z: return sorted(z.namelist())
    with tarfile.open(path,'r:gz') as t: return sorted(t.getnames())


def wheel_members_sha256(path, suffixes):
    """Hash selected member bytes from the ZIP stream, not wheel metadata."""
    digests = {}
    with zipfile.ZipFile(path) as wheel:
        for member in wheel.infolist():
            if not member.filename.endswith(suffixes):
                continue
            if member.filename in digests:
                raise ValueError(f'duplicate wheel member: {member.filename}')
            with wheel.open(member) as payload:
                digest = hashlib.sha256()
                for block in iter(lambda: payload.read(65536), b''):
                    digest.update(block)
            digests[member.filename] = digest.hexdigest()
    return digests


def wheel_python_sha256(path):
    return wheel_members_sha256(path, ('.py',))


def wheel_from_sdist(archive, work, env, *, build_isolation=True):
    """Build from the actual source archive, not the original checkout."""
    dest = work / 'sdist-wheel'
    dest.mkdir()
    cmd = [sys.executable, '-m', 'pip', 'wheel', '--no-deps', '--no-cache-dir']
    if not build_isolation:
        cmd.append('--no-build-isolation')
    result = run(cmd + ['--wheel-dir', str(dest), str(archive)], work, env)
    wheels = sorted(dest.glob('*.whl'))
    if result['status'] == 'PASS' and len(wheels) != 1:
        result = dict(status='FAIL', returncode=None, log='expected exactly one sdist-derived wheel')
    return result, wheels if result['status'] == 'PASS' else []


def probe(root, *, from_sdist=False):
    root = Path(root).resolve()
    env = {k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME','VIRTUAL_ENV','NNPS_BUILD')}
    env['PYTHONNOUSERSITE']='1'
    revision = subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
    report = dict(schema=4, revision=revision, python=sys.version, builds={}, artifacts={}, smokes={},
                  wheel_source='sdist' if from_sdist else 'checkout')
    with tempfile.TemporaryDirectory(prefix='nnps-package-') as tmp:
        work=Path(tmp); dist=work/'dist'; dist.mkdir()
        env['NNPS_BUILD']=str(work/'native-cache')
        for kind in ('wheel','sdist'):
            report['builds'][kind]=run([sys.executable,'-m','build','--'+kind,'--outdir',str(dist),str(root)],work,env)
        for path in sorted(dist.iterdir()):
            if path.name.endswith(('.whl','.tar.gz')):
                report['artifacts'][path.name]=members(path)
        wheels=sorted(dist.glob('*.whl'))
        if len(wheels)!=1 or report['builds']['wheel']['status']!='PASS':
            report['install']={'status':'BLOCKED','log':'one successful wheel required'}
            return report
        if from_sdist:
            archives = sorted(dist.glob('*.tar.gz'))
            if len(archives) != 1 or report['builds']['sdist']['status'] != 'PASS':
                report['sdist_roundtrip'] = {'status':'BLOCKED','log':'one successful source archive required'}
                report['install'] = {'status':'BLOCKED','log':'sdist round trip blocked'}
                return report
            result, wheels = wheel_from_sdist(archives[0], work, env)
            report['sdist_roundtrip'] = result
            if not wheels:
                report['install'] = {'status':'BLOCKED','log':'sdist-derived wheel failed'}
                return report
            report['sdist_wheel_members'] = members(wheels[0])
        report['installed_wheel_python_sha256'] = wheel_python_sha256(wheels[0])
        report['installed_wheel_native_source_sha256'] = wheel_members_sha256(wheels[0], ('.c', '.h'))
        venv=work/'venv'
        report['venv']=run([sys.executable,'-m','venv',str(venv)],work,env)
        if report['venv']['status']!='PASS':
            report['install']={'status':'BLOCKED','log':'venv failed'}; return report
        python=venv/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        report['install']=run([str(python),'-m','pip','install',str(wheels[0])+'[core-tests]'],work,env)
        if report['install']['status']=='PASS':
            for mod in REQUIRED_SMOKES:
                report['smokes'][mod]=run([str(python),'-I','-c',SMOKE,mod],work,env,timeout=120)
        return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--require-smokes', action='store_true', help='fail on missing or unsuccessful required checks')
    p.add_argument('--from-sdist', action='store_true', help='install a wheel rebuilt from the generated source archive')
    args=p.parse_args()
    report=probe(args.root, from_sdist=args.from_sdist)
    args.output.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    summary={k:{n:r['status'] for n,r in report[k].items()} for k in ('builds','smokes')}
    summary['install']=report['install']['status']
    summary['wheel_source']=report['wheel_source']
    if args.from_sdist:
        summary['sdist_roundtrip']=report.get('sdist_roundtrip', {}).get('status','BLOCKED')
    print(json.dumps(summary,sort_keys=True))
    for name, result in report['smokes'].items():
        if result['status'] != 'PASS':
            print(f"Smoke {name}: {result['status']}\n{result['log'][-4000:]}")
    # Always retain evidence before enforcing the selected, bounded smoke gate.
    return int(args.require_smokes and not required_checks_pass(report, from_sdist=args.from_sdist))


if __name__=='__main__':
    raise SystemExit(main())
