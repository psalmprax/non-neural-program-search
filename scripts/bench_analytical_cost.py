"""Development comparison of full calibration vs bounded portfolio search."""
from fractions import Fraction
from itertools import product
import json
from time import process_time_ns
from scientia_x.analytical_cost import solve_bounded, structural_bounds
from scientia_x.cost_profiles import signature
from scientia_x.meta_residual_plan import ARMS, STABLE_ARMS, run_arm

GRID=tuple(product(range(-3,4),repeat=2))
SMALL=tuple(product(range(-2,3),repeat=2))
UNI=tuple((x,) for x in range(-3,4))
# All are public development workloads, including changed geometry, rational
# sparse observations, and a high-cardinality batch. No empirical cost training.
CASES=(
    ('single7',7,SMALL,(lambda x,y:x*x+y*y,)),
    ('pair9',9,GRID,(lambda x,y:(x+1)*y*y,lambda x,y:x**3+y*y)),
    ('single11',11,GRID,(lambda x,y:x**4*y*y,)),
    ('batch11',11,GRID,tuple(lambda x,y,k=k:x**k*y**(6-k) for k in range(7))),
    ('batch7-many',7,SMALL,tuple(lambda x,y,k=k:x*x+k*y for k in range(-7,9))),
    ('univariate9',9,UNI,(lambda x:x**5,lambda x:x**4+1,lambda x:x*x-1)),
    ('rational7',7,((Fraction(1,2),0),(0,Fraction(-1,3)),(1,1)),(lambda x,y:x+y,lambda x,y:x*y)),
    ('outside7',7,GRID,(lambda x,y:x**5,)),
)
CAP=200000
BUDGET=2000000


def timed(fn):
    t=process_time_ns(); r=fn(); return r,process_time_ns()-t


def audit(result):
    """Replay exclusion reasons from trusted structural bounds and run records."""
    bounds=result['bounds']; best=result['best_attempts']; cap=result['action_cap']
    trace={r['arm']:r for r in result['trace']}
    assert len(trace)==len(result['trace'])
    assert result['attempts']==sum(1+r['attempts'] for r in trace.values())<=result['budget']
    assert all(0<=r['attempts']<=r['cap']<=cap for r in trace.values())
    assert all(r['cap']==cap for a,r in trace.items() if a not in STABLE_ARMS)
    assert result['status']=='CERTIFIED_PORTFOLIO_MINIMUM' and not result['unresolved']
    assert set(result['excluded'])==set(bounds)
    assert best==min(r['attempts'] for r in trace.values() if r['complete'])
    assert trace[result['best_arm']]['complete'] and trace[result['best_arm']]['attempts']==best
    for a,reason in result['excluded'].items():
        lo,hi=bounds[a]; r=trace.get(a)
        if reason=='STRUCTURAL_INFEASIBLE': assert lo>cap and r is None
        elif reason=='STRUCTURAL_DOMINATED': assert lo>=best and r is None
        elif reason=='MEASURED_COMPLETE': assert r['complete'] and lo<=r['attempts']<=hi
        elif reason=='MEASURED_UNAVAILABLE': assert not r['complete'] and r['cap']==cap
        elif reason=='STABLE_UNAVAILABLE_AT_UPPER_BOUND': assert a in STABLE_ARMS and not r['complete'] and r['cap']>=hi
        elif reason=='CENSORED_NOT_BETTER': assert a in STABLE_ARMS and not r['complete'] and r['cap']>=best-1
        elif reason=='BOUND_DOMINATED_AFTER_SEARCH':
            assert lo>=best or (a in STABLE_ARMS and r is not None and not r['complete'] and r['cap']>=best-1)
        else: raise AssertionError(reason)


def benchmark():
    records=[]
    for name,size,rows,funcs in CASES:
        targets=tuple(tuple(fn(*r) for r in rows) for fn in funcs)
        # Bounded selector is run before empirical oracle measurements.
        result,cpu=timed(lambda:solve_bounded(rows,targets,size,action_cap=CAP,budget=BUDGET))
        audit(result)
        refs={}; ref_cpu=0
        for a in ARMS:
            r,ns=timed(lambda:run_arm(a,rows,targets,size,CAP)); refs[a]=r; ref_cpu+=ns
        complete=[r for r in refs.values() if r['complete']]
        assert complete and result['status']=='CERTIFIED_PORTFOLIO_MINIMUM'
        best=min(r['attempts'] for r in complete)
        assert result['best_attempts']==best
        sig=signature(result,rows,targets)
        assert all(signature(r,rows,targets)==sig for r in complete)
        assert result['attempts']<=BUDGET
        assert all(result['bounds'][a][0]<=r['attempts']<=result['bounds'][a][1]
                   for a,r in refs.items() if r['complete'])
        # Full calibration is a strong baseline: it retains its winning result
        # rather than making an unnecessary second run.
        calibration=sum(1+r['attempts'] for r in refs.values())
        records.append(dict(case=name,size=size,targets=len(targets),full_calibration=calibration,
             bounded_calibration=result['attempts'],best_cost=best,best_arm=result['best_arm'],
             status=result['status'],trace=result['trace'],excluded=result['excluded'],
             unresolved=result['unresolved'],bounds=result['bounds'],
             compatible_counts=[len(f) for f in result['fits']],
             reference_costs={a:dict(attempts=r['attempts'],complete=r['complete']) for a,r in refs.items()},
             bounded_cpu_ns=cpu,full_cpu_ns=ref_cpu))
    return dict(protocol='RESIDUAL-ABLATION-009-structural-bounds-development',action_cap=CAP,budget=BUDGET,records=records)


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
