"""ENG-02: characterize wheel/sdist and isolated install; failures are explicit data."""
import argparse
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
elif sys.argv[1] in ('sx', 'cmx'):
    import ctypes
    native = m._build() if sys.argv[1] == 'sx' else m.build()
    ctypes.CDLL(native)
    print('native library load passed')
"""


REQUIRED_SMOKES = ('nnps','scientia_x','umsd','qphase_n','xe','sx','cmx','voc_dc')


def required_checks_pass(report):
    return (all(report.get('builds', {}).get(k, {}).get('status') == 'PASS' for k in ('wheel','sdist'))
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


def probe(root):
    root = Path(root).resolve()
    env = {k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME','VIRTUAL_ENV','NNPS_BUILD')}
    env['PYTHONNOUSERSITE']='1'
    revision = subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
    report = dict(schema=1, revision=revision, python=sys.version, builds={}, artifacts={}, smokes={})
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
    args=p.parse_args()
    report=probe(args.root)
    args.output.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    summary={k:{n:r['status'] for n,r in report[k].items()} for k in ('builds','smokes')}
    summary['install']=report['install']['status']
    print(json.dumps(summary,sort_keys=True))
    for name, result in report['smokes'].items():
        if result['status'] != 'PASS':
            print(f"Smoke {name}: {result['status']}\n{result['log'][-4000:]}")
    # Always retain evidence before enforcing the selected, bounded smoke gate.
    return int(args.require_smokes and not required_checks_pass(report))


if __name__=='__main__':
    raise SystemExit(main())
