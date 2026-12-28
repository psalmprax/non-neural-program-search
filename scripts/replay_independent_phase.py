"""Replay committed R5 diagonal candidate AND baseline with full phase semantics."""
import argparse,collections,hashlib,importlib.metadata,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from scientia_x.independent_phase_verify import exact_table,check

def main():
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--timeout-ms',type=int,default=3000);args=p.parse_args()
    base=ROOT/'results/quantum-phase-synthesis'
    files=['r5-panel.json','r5-cli-input.json','r5-cli-output.json']
    src={f:json.loads((base/f).read_bytes()) for f in files}
    hashes={f:hashlib.sha256((base/f).read_bytes()).hexdigest() for f in files}
    rows=[];t=time.perf_counter()
    work=[(f'panel-{i}',r['n'],r['source_phase_table'],r['candidate_gates'],r['global_phase'],r['baseline_gates'],r['baseline_global_phase']) for i,r in enumerate(src[files[0]]['rows'])]
    i,o=src[files[1]],src[files[2]]
    work.append(('cli',i['n'],i['phases'],o['gates'],o['global_phase'],o['baseline_gates'],o['baseline_global_phase']))
    for id,n,table,gates,phase,base_gates,base_phase in work:
        for arm,g,p in [('candidate',gates,phase),('baseline',base_gates,base_phase)]:
            row={'id':id,'arm':arm,'width':n,'gates':len(g),'exact':exact_table(n,table,g,p),'positive':{},'negative':{}}
            for backend in ('bitwuzla','cvc5'):
                row['positive'][backend]=check(n,table,g,p,backend,args.timeout_ms)
                row['negative'][backend]=check(n,table,g,(p+1)%8,backend,args.timeout_ms)
            rows.append(row)
    report={'scope':'Finite diagonal P8/CX/CZ/CCZ whole-basis and exact Z8 global phase; +1 global phase negative control; not general circuits, proof certificates, solver independence from shared DSL or hardware validation.',
            'solver_versions':{k:importlib.metadata.version(k) for k in ('bitwuzla','cvc5')},
            'hashes':hashes,'checker_sha256':hashlib.sha256((ROOT/'src/scientia_x/independent_phase_verify.py').read_bytes()).hexdigest(),
            'timeout_ms':args.timeout_ms,'circuits':len(rows),'basis_states':sum(r['exact']['basis_states'] for r in rows),
            'exact_equal':sum(r['exact']['status']=='equal' for r in rows),
            'positive':{b:dict(collections.Counter(r['positive'][b]['status'] for r in rows)) for b in ('bitwuzla','cvc5')},
            'negative':{b:dict(collections.Counter(r['negative'][b]['status'] for r in rows)) for b in ('bitwuzla','cvc5')},
            'seconds':time.perf_counter()-t,'rows':rows}
    args.out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print({k:v for k,v in report.items() if k!='rows'})
if __name__=='__main__':main()
