"""Generate and independently check DRAT objects for archived B64 and phase miters."""
import argparse,collections,concurrent.futures,gzip,hashlib,json,sys,tempfile,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from replay_independent_bv import artifacts,sha_program
from replay_independent_bv_cutpoints import abstract_pair,expression
from scientia_x.independent_drat_verify import b64_miter,phase_miter
from scientia_x.independent_bv_verify import integer_eval
from scientia_x.independent_phase_verify import basis_action

def digest(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,separators=(',',':')).encode()
def verify(c,xs,checker,seconds,dirpath,key):
    from pysat.solvers import Glucose4
    import threading
    cnf=c.dimacs();r={'variables':c.n,'clauses':len(c.clauses),'cnf_sha256':digest(cnf)}
    start=time.monotonic()
    with Glucose4(bootstrap_with=c.clauses,with_proof=True) as s:
        t=threading.Timer(seconds,s.interrupt);t.start()
        try:status=s.solve_limited(expect_interrupt=True)
        finally:t.cancel();t.join()
        if status is None:return dict(r,status='unknown',seconds=time.monotonic()-start)
        if status:
            vals=set(s.get_model());words=[sum((1<<j) for j,x in enumerate(w) if x in vals) for w in xs]
            return dict(r,status='sat',witness=words,seconds=time.monotonic()-start)
        lines=s.get_proof();proof=('\n'.join(lines+['0'])+'\n').encode()
    with tempfile.TemporaryDirectory() as td:
        a=Path(td)/'m.cnf';b=Path(td)/'p.drat';a.write_bytes(cnf);b.write_bytes(proof)
        try:p=subprocess.run([checker,str(a),str(b)],capture_output=True,timeout=seconds)
        except subprocess.TimeoutExpired:return dict(r,status='checker_timeout',seconds=time.monotonic()-start)
        out=p.stdout.decode(errors='replace');ok=p.returncode==0 and 's VERIFIED' in out
        if not ok:return dict(r,status='checker_rejected',stdout=out[-1000:],seconds=time.monotonic()-start)
    name=key+'.drat.gz';blob=gzip.compress(proof,mtime=0);(dirpath/name).write_bytes(blob)
    return dict(r,status='externally_verified_unsat',proof_file=name,proof_sha256=digest(proof),proof_gzip_sha256=digest(blob),proof_lines=len(lines)+1,seconds=time.monotonic()-start)

def check_substitution(left,right,n,abs_pair):
    """Independent inverse reconstruction: expand fresh leaves and compare exact ASTs."""
    k,a,b,cut=abs_pair
    def expand(e):
        if e[0]=='input':return e if e[1]<n else cut[e[1]-n]
        # OR(y,y) is an explicitly returned identity in abstract_pair.
        ch=tuple(expand(x) for x in e[2]);return ch[0] if e[1]==22 and ch[0]==ch[1] else ('op',e[1],ch)
    def normalize(e):
        if e[0]=='input':return e
        ch=tuple(normalize(x) for x in e[2]);return ch[0] if e[1]==22 and ch[0]==ch[1] else ('op',e[1],ch)
    if k!=n+len(cut) or len(set(cut))!=len(cut):raise ValueError('invalid fresh leaves')
    if any(normalize(expand(expression(q,k)))!=normalize(expression(p,n)) for p,q in ((left,a),(right,b))):raise ValueError('substitution reconstruction')
    return True

def one(task,checker,seconds,dirpath):
    i,kind,item=task;key=f'{kind}-{i:03d}';start=time.monotonic()
    if kind=='bv':
        corpus,id,arm,n,l,r=item;row={'key':key,'corpus':corpus,'id':id,'arm':arm,'nin':n,'reference_sha256':sha_program(l),'candidate_sha256':sha_program(r)}
        # Abstraction is explicit and must reconstruct, not a sampled equivalence assumption.
        ab=abstract_pair(l,r,n)
        if ab and check_substitution(l,r,n,ab):
            k,a,b,cut=ab;c,x=b64_miter(a,b,k);res=verify(c,x,checker,seconds,dirpath,key)
            if res['status']=='externally_verified_unsat':row.update(mode='universal_common_subexpression',abstract_inputs=k,abstract_reference=a,abstract_candidate=b,common_subexpressions=cut,proof=res)
        if 'proof' not in row:
            c,x=b64_miter(l,r,n);row.update(mode='direct',proof=verify(c,x,checker,seconds,dirpath,key))
        neg=r+((0,(n+len(r)-1,)),);c,x=b64_miter(l,neg,n);row['negative']=verify(c,x,checker,min(seconds,3),dirpath,key+'-neg')
        if row['negative']['status']=='sat':assert integer_eval(l,row['negative']['witness'])!=integer_eval(neg,row['negative']['witness'])
    else:
        id,arm,n,table,gates,phase=item;row={'key':key,'id':id,'arm':arm,'width':n,'spec_sha256':digest(canonical([n,table,gates,phase]))}
        c,x=phase_miter(n,table,gates,phase);row['proof']=verify(c,[x],checker,seconds,dirpath,key)
        c,x=phase_miter(n,table,gates,(phase+1)%8);row['negative']=verify(c,[x],checker,min(seconds,3),dirpath,key+'-neg')
        if row['negative']['status']=='sat':
            w=row['negative']['witness'][0];assert basis_action(n,gates,(phase+1)%8,w)!=(w,table[w])
    row['seconds']=time.monotonic()-start;return row

def phase_records():
    base=ROOT/'results/quantum-phase-synthesis';p=json.loads((base/'r5-panel.json').read_bytes());i=json.loads((base/'r5-cli-input.json').read_bytes());o=json.loads((base/'r5-cli-output.json').read_bytes())
    xs=[(f'panel-{j}',r['n'],r['source_phase_table'],r['candidate_gates'],r['global_phase'],r['baseline_gates'],r['baseline_global_phase']) for j,r in enumerate(p['rows'])]
    xs.append(('cli',i['n'],i['phases'],o['gates'],o['global_phase'],o['baseline_gates'],o['baseline_global_phase']))
    return [(id,arm,n,t,g,ph) for id,n,t,a,p,b,q in xs for arm,g,ph in [('candidate',a,p),('baseline',b,q)]]

def main():
    ap=argparse.ArgumentParser();ap.add_argument('checker',type=Path);ap.add_argument('out',type=Path);ap.add_argument('--seconds',type=int,default=5);ap.add_argument('--workers',type=int,default=4);ap.add_argument('--limit',type=int);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    bv,hashes,_=artifacts(ROOT);tasks=[(i,'bv',r) for i,r in enumerate(bv)]+[(i,'phase',r) for i,r in enumerate(phase_records())]
    if a.limit:tasks=tasks[:a.limit]
    start=time.monotonic();rows=[]
    with concurrent.futures.ThreadPoolExecutor(a.workers) as e:
        futures=[e.submit(one,r,str(a.checker.resolve()),a.seconds,a.out) for r in tasks]
        for f in concurrent.futures.as_completed(futures):
            r=f.result();rows.append(r);print(r['key'],r['proof']['status'],r['negative']['status'],flush=True)
    rows.sort(key=lambda r:r['key']);report={'checker_sha256':digest(a.checker.read_bytes()),'source_hashes':hashes,'rows':rows,'summary':{kind:dict(collections.Counter(r['proof']['status'] for r in rows if r['key'].startswith(kind))) for kind in ('bv','phase')},'seconds':time.monotonic()-start}
    (a.out/'receipt.json').write_bytes(json.dumps(report,indent=2,sort_keys=True).encode()+b'\n');print(report['summary'],flush=True)
if __name__=='__main__':main()
