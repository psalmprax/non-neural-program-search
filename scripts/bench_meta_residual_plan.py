"""Development calibration/transfer of exact finite-model meta schedules."""
import argparse
import json
from itertools import product
from time import process_time_ns
from scientia_x.meta_residual_plan import ARMS, STABLE_ARMS, compile_policy, compile_action_policy, execute_policy, run_arm, modeled_regret
from scientia_x.deep_residual import normal

GRID = tuple(product(range(-3,4),repeat=2))
SPARSE = ((0,0),(1,0),(0,1),(1,1))
CAP = 2_000_000


def workloads():
    # Public predeclared development families; every class uses two calibration
    # tasks and one distinct evaluation task, with no evaluation costs in DP.
    for size, degree in ((7,4),(9,5),(11,6)):
        f = [lambda x,y,i=i,d=degree:x**i*y**(d-i) for i in range(degree+1)]
        for count in (1,3):
            targets = ((f[0],),(f[-1],),(f[2],)) if count==1 else (
                (f[0],f[1],f[2]),(f[-1],f[-2],f[-3]),(f[0],f[2],f[-1]))
            yield (f'{size}-{count}',size,GRID,targets)
    yield ('sparse-3',7,SPARSE,((lambda x,y:x,lambda x,y:y,lambda x,y:x+y),
           (lambda x,y:x*y,lambda x,y:x-y,lambda x,y:1),
           (lambda x,y:x+y,lambda x,y:x*y,lambda x,y:0)))


def signatures(r,rows,targets):
    # Independent evaluation is intentionally done outside measured search.
    def val(e,row):
        if e[0]=='var': return row[e[1]]
        if e[0]=='const': return e[1]
        a,b=(val(x,row) for x in e[1:]); return a+b if e[0]=='add' else a-b if e[0]=='sub' else a*b
    assert r['complete'] and len(r['fits'])==len(targets)
    for t,fs in zip(targets,r['fits']):
        assert all(tuple(val(e,row) for row in rows)==t for e in fs)
        if rows==GRID: assert len(fs)==1
    return tuple(frozenset(normal(e,2) for e in fs) for fs in r['fits'])


def measure(size,rows,targets):
    results=[]; expected=None
    for a in STABLE_ARMS:
        start=process_time_ns(); r=run_arm(a,rows,targets,size,CAP); elapsed=process_time_ns()-start
        sig=signatures(r,rows,targets)
        if expected is None: expected=sig
        assert sig==expected
        results.append((r['attempts'],elapsed))
    return results,expected


def benchmark():
    records=[]
    for name,size,rows,functions in workloads():
        columns=[tuple(tuple(f(*row) for row in rows) for f in fs) for fs in functions]
        # Calibration is charged explicitly; no evaluation costs enter compiler.
        observed=[measure(size,rows,t)[0] for t in columns[:2]]
        costs=tuple(tuple(a for a,_ in r) for r in observed)
        start=process_time_ns(); p=compile_policy(costs); compile_ns=process_time_ns()-start
        assert p['status']=='OPTIMAL_FINITE_REGRET_MODEL'
        assert p['worst_regret']==modeled_regret(costs,p['schedule'])
        assert p['required_budget']<=CAP
        # Execute before measuring evaluation-task oracle/baselines.
        test=columns[2]
        start=process_time_ns(); r=execute_policy(p['schedule'],lambda arm,cap:run_arm(arm,rows,test,size,cap),cap=CAP); elapsed=process_time_ns()-start
        sig=signatures(r,rows,test)
        rigid=execute_policy(p['schedule'],lambda arm,cap:run_arm(arm,rows,test,size,cap),cap=CAP,elastic_final=False)
        assert signatures(rigid,rows,test)==sig
        test_costs,expected=measure(size,rows,test)
        assert sig==expected
        records.append(dict(workload=name,calibration_costs=costs,
                            calibration_attempts=sum(sum(row) for row in costs),
                            calibration_cpu_ns=sum(sum(c for _,c in row) for row in observed),
                            compile_cpu_ns=compile_ns,policy=p,eval_costs=[a for a,_ in test_costs],
                            eval_cpu_ns=[c for _,c in test_costs],meta_attempts=r['attempts'],meta_cpu_ns=elapsed,
                            rigid_attempts=rigid['attempts'],rigid_trace=rigid['trace'],
                            regret=r['attempts']-min(a for a,_ in test_costs),trace=r['trace'],
                            scheduled_path=r['scheduled_path'],counts=[len(s) for s in sig]))
    return dict(protocol='RESIDUAL-ABLATION-007-meta-development',arms=STABLE_ARMS,records=records)


def cap_sensitive_trial():
    # Use explicit outcomes at exact caps; no monotonicity assumption for adaptive.
    name,size,rows,functions=list(workloads())[-1]
    columns=[tuple(tuple(f(*row) for row in rows) for f in fs) for fs in functions]
    actions=tuple((a,cap) for a in (0,3,4) for cap in (2200,3200,4500))
    table=[]; calibration=0
    for targets in columns[:2]:
        outcomes=[]
        for a,cap in actions:
            r=run_arm(ARMS[a],rows,targets,size,cap)
            calibration+=r['attempts']
            if r['complete']: signatures(r,rows,targets)
            outcomes.append(r['attempts'] if r['complete'] else None)
        table.append(outcomes)
    p=compile_action_policy(actions,table,execution_budget=12000)
    assert p['status']=='OPTIMAL_FINITE_REGRET_MODEL'
    test=columns[2]
    r=execute_policy(p['schedule'],lambda arm,cap:run_arm(arm,rows,test,size,cap),cap=12000,elastic_final=False)
    expected=run_arm('separate_fixed',rows,test,size,12000)
    assert signatures(r,rows,test)==signatures(expected,rows,test)
    return dict(actions=actions,calibration_outcomes=table,calibration_attempts=calibration,policy=p,
                evaluation_attempts=r['attempts'],trace=r['trace'],fixed_attempts=expected['attempts'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.parse_args()
    report=benchmark(); report['cap_sensitive_trial']=cap_sensitive_trial()
    print(json.dumps(report,indent=2))
