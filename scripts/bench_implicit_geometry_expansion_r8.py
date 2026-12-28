"""Address scope obstruction and test higher-dimensional sparse observations."""
import argparse,json,math,time
from pathlib import Path
import sympy as sp
from bench_implicit_geometry_r8 import one,model_case,observations,polynomial,global_rank
from scientia_x.implicit_geometry import discover
from scientia_x.implicit_geometry_verify import verify

def wide(seed,width):
    measured,var,truth,expected,perm,_=model_case('independent',seed,width)
    train,adj,fwd,rep=observations(measured,width-4,seed+1000,(44,18,18,18))
    start=time.perf_counter();cert=discover(train,degree=3,max_scope=3);dt=time.perf_counter()-start
    start=time.perf_counter();report=verify(cert,train,adjudication=adj,forward=fwd,replication=rep);vt=time.perf_counter()-start
    admitted=[polynomial(q,var) for q,s in zip(cert['generators'],report['relations_status']) if s['admitted']]
    assert all(sp.cancel(q.subs(dict(zip(var,truth)),simultaneous=True))==0 for q in admitted)
    gb=sp.groebner(admitted,*var)
    recovered=[gb.reduce(q)[1]==0 for q in expected]
    base=global_rank(train,3,admitted,var)
    print('wide',seed,width,'recovered',sum(recovered),'time',round(dt,3),round(vt,3),'global rank',base['rank'],flush=True)
    return dict(width=width,seed=seed,train_rows=44,holdout_rows=54,oracle_recovered=recovered,
        discovery_seconds=dt,verification_seconds=vt,global_control_same_rows=base,
        global_dictionary_columns=math.comb(width+3,3),discovered=[str(q) for q in admitted],
        certificate=cert,verification=report)

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    rows=[]
    for family,j in (('coupled',1),('vector_field',3)):
        for i in range(3):
            rows.append(one(family,924501+100*j+i,12 if i%2==0 else 13,k=4))
            a.out.write_text(json.dumps(dict(scope="expanded support, same observations and exact oracle",expanded=rows),indent=2)+'\n')
    wider=[wide(seed,24) for seed in (925201,925202)]
    a.out.write_text(json.dumps(dict(scope="scope expansion and new high-dimensional sparse regime",expanded=rows,wide=wider),indent=2)+'\n')
if __name__=="__main__":main()
