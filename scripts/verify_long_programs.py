"""Independent native-interpreter and SMT replay of every admitted answer.
Independent chain shortestness replay also metered separately from search.
"""
from pathlib import Path
import sys,json,time,random,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import z3,xe,voc_b64 as V
from superopt import run_prog,to_z3
from bench_chain_programs import exact_shorter_absent
def verify_one(ref,p,nin,seed,eng):
    ctx=z3.Context();xs=[z3.BitVec(f'x{i}',64,ctx) for i in range(nin)]
    s=z3.Solver(ctx=ctx);s.set(timeout=5000);s.add(to_z3(ref,xs)!=to_z3(p,xs))
    assert s.check()==z3.unsat
    r=random.Random(seed)
    for i in range(64):
        inp=V.sample_inputs(r,['I']*nin);env=list(inp)
        for f,args in p:env.append(eng.apply(f,[env[a] for a in args]))
        assert env[-1]==run_prog(ref,inp)==run_prog(p,inp)
    return 64
def main():
    eng=xe.Engine(V,long_programs=True);count=checks=0;minimal=0;mw=0;mt=0.;start=time.perf_counter()
    for prefix in ('long_programs','long_chain'):
        fixture=ROOT/'results'/f'{prefix}_frozen_v1.json';receipt=ROOT/'results'/f'{prefix}_receipt_v1.json'
        f=json.loads(fixture.read_text());r=json.loads(receipt.read_text());assert hashlib.sha256(fixture.read_bytes()).hexdigest()==r['fixture_sha256']
        for c,row in zip(f['cases'],r['rows']):
            assert c['id']==row['id'];ref=c['reference']
            arms=row['arms'] if prefix=='long_programs' else {'chain':row['chain'],'native_long':row['native_long']}
            for name,a in arms.items():
                if a['status']!='proved':continue
                checks+=verify_one(ref,a['program'],c['nin'],c['seed']+90000,eng);count+=1
                if name=='chain':
                    t=time.perf_counter();ins=a['samples'];out=[run_prog(ref,x) for x in ins]
                    b=exact_shorter_absent(ins,out,c['nin'],a['minimum_chain_length'])
                    assert b['no_shorter_fit'];minimal+=1;mw+=b['independent_vector_work'];mt+=time.perf_counter()-t
    out={'all_input_SMT_replays':count,'independent_native_interpreter_input_checks':checks,'shortest_chain_certificates_replayed':minimal,'independent_minimality_vector_work':mw,'independent_minimality_wall_s':mt,'total_verification_wall_s':time.perf_counter()-start,'scope':'separate proof replay using actual native interpreter and solver; shortestness exclusively known-input chain grammar.'}
    (ROOT/'results'/'long_programs_verification_v1.json').write_text(json.dumps(out,indent=2)+'\n');print(out,flush=True)
if __name__=='__main__':main()
