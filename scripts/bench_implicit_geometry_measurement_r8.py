"""Fresh minimal declared chart-size observation budget, frozen before fit."""
import argparse,json,math,time
from pathlib import Path
import sympy as sp
from bench_implicit_geometry_r8 import model_case,observations,polynomial,global_rank
from scientia_x.implicit_geometry import discover
from scientia_x.implicit_geometry_verify import verify

def run(family,seed,width,scope):
    # Four excess observations over the largest local dictionary, fixed
    # without access to target coefficients or observed rank.
    n=math.comb(scope+3,3)+4
    m,vars,truth,expected,perm,_=model_case(family,seed,width)
    total=math.comb(width+3,3)+20 if width<20 else n
    train,adj,fwd,rep=observations(m,width-4,seed+1000,(total,18,18,18))
    start=time.perf_counter();cert=discover(train[:n],degree=3,max_scope=scope);dt=time.perf_counter()-start
    start=time.perf_counter();z=verify(cert,train[:n],adjudication=adj,forward=fwd,replication=rep);vt=time.perf_counter()-start
    accepted=[polynomial(q,vars) for q,s in zip(cert['generators'],z['relations_status']) if s['admitted']]
    assert all(sp.cancel(q.subs(dict(zip(vars,truth)),simultaneous=True))==0 for q in accepted)
    g=sp.groebner(accepted,*vars) if accepted else None
    recovered=[bool(g and g.reduce(q)[1]==0) for q in expected]
    rank=global_rank(train,3,accepted,vars)
    row=dict(family=family,seed=seed,width=width,scope=scope,training_rows=n,heldout_rows=54,oracle_recovered=recovered,
        admitted=len(accepted),discovery_seconds=dt,verification_seconds=vt,global_control=rank,
        exact_continuum_identities=len(accepted),cert=cert,verification=z)
    print(family,seed,width,scope,n,sum(recovered),rank['nullity'],rank['generator_multiple_rank'],round(dt,3),round(vt,3),flush=True)
    return row

def main():
    a=argparse.ArgumentParser();a.add_argument('--out',required=True,type=Path);v=a.parse_args()
    rows=[]
    for i,f in enumerate(("independent","coupled","rational_curve","vector_field")):
        for j in range(2):
            rows.append(run(f,929601+100*i+j,12+j,3 if f in ('independent','rational_curve') else 4))
            v.out.write_text(json.dumps(dict(scope="fresh seeds; fixed local chart dictionary size plus four observations",rows=rows),indent=2)+'\n')
    rows.append(run("independent",929999,24,3))
    v.out.write_text(json.dumps(dict(scope="fresh seeds; fixed local chart dictionary size plus four observations",rows=rows),indent=2)+'\n')
if __name__=="__main__":main()
