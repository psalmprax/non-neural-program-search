"""Complete-search benchmark and independent audit of global planner certificates."""
import json
from itertools import product
from time import process_time_ns
from scientia_x.deep_residual import search

GRID=tuple(product(range(-3,4),repeat=2))
CASES=(
    ('degree4',7,GRID,lambda x,y:x**2*y**2),
    ('degree5',9,GRID,lambda x,y:x**3*y**2),
    ('degree6',11,GRID,lambda x,y:x**4*y**2),
    ('sparse',7,((0,0),(1,0),(0,1)),lambda x,y:x*y),
    ('zero',7,((0,0),),lambda x,y:0),
    ('outside',7,GRID,lambda x,y:x**5),
)
ARMS={
    'forward':dict(inverse=False),
    'full':dict(inverse=True,inverse_multiply=True),
    'adaptive':dict(inverse=True,inverse_multiply=True,adaptive_multiply=True),
    'global':dict(inverse=True,inverse_multiply=True,global_plan=True),
}


def evaluate(expr,row):
    op=expr[0]
    if op=='var':
        return row[expr[1]]
    if op=='const':
        return expr[1]
    a,b=(evaluate(x,row) for x in expr[1:])
    if op=='add':
        return a+b
    if op=='sub':
        return a-b
    if op=='mul':
        return a*b
    raise ValueError(op)


def audit(c):
    # Independent minimum-cost DP, rather than the implementation's
    # maximum-savings recurrence. Validates optimality of the declared
    # cost table, not provenance of that table or physical cost estimates.
    groups,cap,picks=c['groups'],c['capacity'],c['selected']
    assert 0<=cap<=20000 and all(n>0 and s>=0 and i>=0 for n,s,i in groups)
    assert tuple(sorted(set(picks)))==tuple(picks)
    assert all(0<=i<len(groups) for i in picks)
    assert c['entries']==sum(groups[i][0] for i in picks)<=cap
    assert c['baseline']==c['fixed']+sum(s for _,s,_ in groups)
    assert c['execution_cost']==c['fixed']+sum(i if j in picks else s for j,(_,s,i) in enumerate(groups))
    assert c['saved']==c['baseline']-c['execution_cost']
    costs={0:c['fixed']}
    for n,scan,indexed in groups:
        next_costs={}
        for used,cost in costs.items():
            for new,value in ((used,cost+scan),(used+n,cost+indexed)):
                if new<=cap:
                    next_costs[new]=min(next_costs.get(new,value),value)
        costs=next_costs
    cost,entries=min((v,k) for k,v in costs.items())
    assert (cost,entries)==(c['execution_cost'],c['entries'])


def benchmark():
    records=[]
    for name,size,rows,fn in CASES:
        target=tuple(fn(*r) for r in rows)
        expected=None
        for arm,kw in ARMS.items():
            start=process_time_ns()
            result=search(rows,target,max_nodes=size,cap=200000,**kw)
            cpu=process_time_ns()-start
            fits=result.pop('fits')
            assert result['complete'] and result['attempts']<=200000
            signatures={tuple(evaluate(e,r) for r in GRID) for e in fits}
            assert len(signatures)==len(fits)
            assert all(tuple(evaluate(e,r) for r in rows)==target for e in fits)
            if expected is None:
                expected=signatures
            assert signatures==expected
            count={'sparse':51,'zero':335,'outside':0}.get(name,1)
            assert len(fits)==count
            if count==1:
                assert signatures=={tuple(fn(*r) for r in GRID)}
            if arm=='global':
                audit(result['global_certificate'])
            records.append(dict(case=name,arm=arm,cpu_ns=cpu,compatible_count=count,**result))
    return dict(protocol='RESIDUAL-ABLATION-005-global-complete-development',records=records)


if __name__=='__main__':
    print(json.dumps(benchmark(),indent=2))
