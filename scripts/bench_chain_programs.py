"""Matched chain specialist and actual long native general search.
Independent chain minimality checker uses distinct explicit modular formulas
and distance-only complete bidirectional search. This is a true lower bound
within the stated grammar, not a global arbitrary DAG lower bound.
"""
from pathlib import Path
import sys,json,time,random,hashlib,collections
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from chain_synthesis import solve
from long_superopt import search_task
from superopt import run_prog
import voc_b64 as V
MASK=(1<<64)-1
def transform(v,a,inp,reverse):
    op,i,role=a;x=[row[i] for row in inp] if i>=0 else [0]*len(v)
    out=[]
    for y,z in zip(v,x):
        if op=='NOT':w=~y
        elif op=='NEG':w=-y
        elif op=='INC':w=y-1 if reverse else y+1
        elif op=='DEC':w=y+1 if reverse else y-1
        elif op=='ADD':w=y-z if reverse else y+z
        elif op=='SUB' and role:w=z-y
        elif op=='SUB':w=y+z if reverse else y-z
        elif op=='XOR':w=y^z
        else:raise ValueError(a)
        out.append(w&MASK)
    return tuple(out)
def exact_shorter_absent(inputs,outputs,nin,L):
    # Independent exhaustive half-frontiers at L-1, no path or heuristic.
    inp=[tuple(x&MASK for x in row) for row in inputs];target=tuple(x&MASK for x in outputs)
    ops=[(x,-1,0) for x in ('NOT','NEG','INC','DEC')]
    for j in range(nin):ops.extend([('ADD',j,0),('SUB',j,0),('SUB',j,1),('XOR',j,0)])
    def frontier(start,depth,reverse):
        all_=set(start);prev=set(start);work=0
        for _ in range(depth):
            new=set()
            for v in prev:
                for a in ops:work+=1;new.add(transform(v,a,inp,reverse))
            prev=new-all_;all_|=new
        return all_,work
    d=(L-1)//2;e=(L-1)-d
    A,wa=frontier([tuple(x[j] for x in inp) for j in range(nin)],d,False)
    B,wb=frontier([target],e,True)
    return {'no_shorter_fit':not bool(A&B),'forward_unique':len(A),'backward_unique':len(B),'independent_vector_work':wa+wb}
def main():
    f=ROOT/'results'/'long_chain_frozen_v1.json';cases=json.loads(f.read_text())['cases'];rows=[]
    for i,c in enumerate(cases):
        ref=[(f,tuple(a)) for f,a in c['reference']]
        s=solve(ref,2,c['seed']+20000,limit=8,max_work=500000,wall=2.)
        b=search_task(ref,2,'long_direct',seed=c['seed']+20000,total_max=8,wall=2.,max_exec=500000,max_values=160000,initial_examples=8)
        row={'id':c['id'],'reference_length':c['reference_length'],'chain':s,'native_long':b}
        if s['status']=='proved':
            ins=s['samples'];out=[run_prog(ref,x) for x in ins];L=s['minimum_chain_length']
            check=exact_shorter_absent(ins,out,2,L);assert check['no_shorter_fit'];row['independent_minimality']=check
            r=random.Random(c['seed']+30000);xs=[V.sample_inputs(r,['I','I']) for x in range(256)]
            assert all(run_prog(s['program'],x)==run_prog(ref,x) for x in xs);row['fresh_evaluations']=len(xs)
        rows.append(row);print(i,c['id'],s['status'],s.get('minimum_chain_length'),b['status'],b.get('lines'),flush=True)
    proved=[r for r in rows if r['chain']['status']=='proved'];hard=[r for r in proved if r['chain']['minimum_chain_length']>=6]
    out={'fixture_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'scope':'complete shortest known-input reversible-chain grammar only, proof of no shorter fit independent BFS on final examples, global 64-bit Z3 equality for every admitted chain. Native full DAG comparator allowed shorter equivalent programs; not a global DAG optimality claim. Equal max500k vector work and2s wall, cap160k native values. Fixed all tasks, no filtering.','cases':len(rows),'chain_proved':len(proved),'chain_minimum_6_to_8':len(hard),'minimum_counts':dict(collections.Counter(r['chain']['minimum_chain_length'] for r in proved)),'native_proved':sum(r['native_long']['status']=='proved' for r in rows),'native_proved_on_chain_hard':sum(r['native_long']['status']=='proved' for r in hard),'independent_shortest_certificates':len(proved),'fresh_evaluations':sum(r.get('fresh_evaluations',0) for r in rows),'rows':rows}
    (ROOT/'results'/'long_chain_receipt_v1.json').write_text(json.dumps(out,indent=2)+'\n');print({k:v for k,v in out.items() if k!='rows'},flush=True)
if __name__=='__main__':main()
