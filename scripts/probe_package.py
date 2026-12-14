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
elif sys.argv[1] in ('sx', 'cmx'):
    import ctypes
    native = m._build() if sys.argv[1] == 'sx' else m.build()
    ctypes.CDLL(native)
    print('native library load passed')
"""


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
            for mod in ('nnps','scientia_x','umsd','qphase_n','xe','sx','cmx','voc_dc'):
                report['smokes'][mod]=run([str(python),'-I','-c',SMOKE,mod],work,env,timeout=120)
        return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    report=probe(args.root)
    args.output.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    summary={k:{n:r['status'] for n,r in report[k].items()} for k in ('builds','smokes')}
    summary['install']=report['install']['status']
    print(json.dumps(summary,sort_keys=True))
    for name, result in report['smokes'].items():
        if result['status'] != 'PASS':
            print(f"Smoke {name}: {result['status']}\n{result['log'][-4000:]}")
    # Characterization, not a packaging promotion gate: failures are retained in JSON.
    return 0


if __name__=='__main__':
    raise SystemExit(main())
