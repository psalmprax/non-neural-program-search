"""Development-only comparison of common-subexpression sharing on matched inputs."""
from itertools import product, permutations
from random import Random
import json
from scientia_x.reasoning_graph import node, _poly, _claim, Budget
from scientia_x.representation_search import optimize, _horner, _leaf
from scientia_x.computational_dag import compile_dag, verify


def run():
    rng=Random(17043)
    basis=[e for e in product(range(3),repeat=3) if sum(e)<=4]
    totals=dict(expanded_unshared=0,expanded_dag=0,adaptive_unshared=0,adaptive_dag=0,fixed_dag=0,selected_dag=0)
    counts=dict(cases=60,verified=0,adaptive_better=0,adaptive_worse=0,adaptive_equal=0,vs_fixed_better=0,vs_fixed_equal=0,vs_fixed_worse=0)
    work=dict(search=0,fixed_proposal=0,compile=0,verify=0)
    for _ in range(60):
        p=[[list(e),str(rng.choice([-2,-1,1,2]))] for e in sorted(rng.sample(basis,8))]
        r=optimize(node('claim',dict(dimension=3,left=p,right=p)))
        work['search']+=r['work']
        if r['status']!='EXACT_PROOF':continue
        a,b=[compile_dag(e,dimension=3) for e in (p,r['expression'])]
        work['compile']+=a['work']+b['work']
        if any(c['status']!='COMPILED' for c in (a,b)):continue
        v=[verify(c['program'],p,dimension=3,expected_pin=c['program_pin']) for c in (a,b)]
        work['verify']+=sum(x['work'] for x in v)
        if any(x['status']!='EXACT_PROOF' for x in v):continue
        x,y=[z['arithmetic_cost'] for z in v]
        # Select the best fixed order under the SAME DAG cost model, not the
        # old tree objective. Verify every representable candidate exactly.
        budget=Budget(100000)
        def fixed(poly, order):
            budget.charge(1)
            if not order or len(poly)<=1:return _leaf(poly)
            return _horner(poly,order[0],lambda q:fixed(q,order[1:]),3,budget)
        fixed_costs=[x]
        for order in permutations(range(3)):
            expr=fixed(_poly(p,3),order)
            c=compile_dag(expr,dimension=3)
            work['compile']+=c['work']
            if c['status']!='COMPILED':raise ArithmeticError('fixed candidate unresolved')
            v=verify(c['program'],p,dimension=3,expected_pin=c['program_pin'])
            work['verify']+=v['work']
            if v['status']!='EXACT_PROOF':raise ArithmeticError('fixed candidate unverified')
            fixed_costs.append(v['arithmetic_cost'])
        work['fixed_proposal']+=budget.used
        f=min(fixed_costs)
        counts['vs_fixed_better' if y<f else 'vs_fixed_worse' if y>f else 'vs_fixed_equal']+=1
        counts['verified']+=1
        counts['adaptive_better' if y<x else 'adaptive_worse' if y>x else 'adaptive_equal']+=1
        for k,val in zip(totals,(a['unshared_cost'],x,b['unshared_cost'],y,f,min(x,y,f))):totals[k]+=val
    return dict(counts=counts,costs=totals,work=work)


if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
