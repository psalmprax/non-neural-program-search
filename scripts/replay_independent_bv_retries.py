"""Escalate only previously UNKNOWN proof queries without hiding first-pass results."""
import argparse,hashlib,json,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from replay_independent_bv import artifacts,ROOT,z3_check,check_equivalence,sha_program

def canonical_commutative(program):
    # Sorting commutative operands is a separate elementary equality lemma;
    # no production simplifier or algebraic optimizer is used.
    return tuple((f,tuple(sorted(a)) if f in (21,22,23,25,27,33) else a) for f,a in program)

def verify(job):
    corpus,id,arm,nin,left,right,backend,timeout=job
    original=z3_check(left,right,nin,timeout) if backend=="z3" else check_equivalence(left,right,nin,backend,timeout)
    norm=None
    if original['status']=='unknown':
        a,b=canonical_commutative(left),canonical_commutative(right)
        if (a,b)!=(left,right):
            changed={f for p in (left,right) for f,args in p if f in (21,22,23,25,27,33) and tuple(sorted(args))!=args}
            lemmas={}
            for f in sorted(changed):
                l=((f,(0,1)),);r=((f,(1,0)),)
                lemmas[str(f)]=z3_check(l,r,2,timeout) if backend=="z3" else check_equivalence(l,r,2,backend,timeout)
            if all(x['status']=='unsat' for x in lemmas.values()):
                check=z3_check(a,b,nin,timeout) if backend=="z3" else check_equivalence(a,b,nin,backend,timeout)
                norm={'commutative_lemmas':lemmas,'normalized_reference_sha256':sha_program(a),'normalized_candidate_sha256':sha_program(b),'result':check}
    return {'corpus':corpus,'id':id,'arm':arm,'backend':backend,'direct_retry':original,'normalized_retry':norm}

def main():
    p=argparse.ArgumentParser();p.add_argument('first_receipt',type=Path);p.add_argument('out',type=Path);p.add_argument('--timeout-ms',type=int,default=20000);args=p.parse_args()
    raw=args.first_receipt.read_bytes();data=json.loads(raw)
    actual,hashes,_=artifacts(ROOT);assert hashes==data['hashes']
    records={r[:3]:r[3:] for r in actual};jobs=[]
    for row in data['rows']:
        a=records[row['corpus'],row['id'],row['arm']]
        for backend,val in row['positive'].items():
            if val['status']=='unknown':jobs.append((row['corpus'],row['id'],row['arm'],*a,backend,args.timeout_ms))
    rows=[]
    with ProcessPoolExecutor(max_workers=2) as pool:
        for i,row in enumerate(pool.map(verify,jobs)):
            rows.append(row);print(i+1,len(jobs),row,flush=True)
    out={"first_receipt_sha256":hashlib.sha256(raw).hexdigest(),"timeout_ms":args.timeout_ms,"unknown_first_pass":len(jobs),"rows":rows}
    args.out.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
