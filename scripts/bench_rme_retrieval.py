"""Matched finite-pool retrieval with exhaustive, modular and exact-complement screening."""
from fractions import Fraction
from itertools import product
import json
from statistics import median
from time import perf_counter_ns, process_time_ns
from scientia_x.computational_dag import compile_dag, verify
from scientia_x.rme_operator import certify_operator, _digest
from scientia_x.rme_retrieval import retrieve_operator


def run():
    x, y = [[ [1,0], '1']], [[ [0,1], '1']]
    source = [[[0,2],'1'],[[1,1],'2'],[[2,0],'1']]
    c = compile_dag(['pow',['add',x,y],2],dimension=2)
    certified = certify_operator(source,c['program'],arity=2,expected_pin=c['program_pin'])
    assert certified['status']=='EXACT_PROOF'
    catalog = [dict(operator=certified['operator'],operator_pin=certified['operator_pin'])]
    p = _digest(catalog)
    rows = []
    for i,j in product((-1,0,1),repeat=2):
        # Independently construct coefficients of (x+y+i+j)^2.
        t = i+j
        target = sorted(source + ([[[0,0],str(t*t)],[[0,1],str(2*t)],[[1,0],str(2*t)]] if t else []))
        samples = {k:[] for k in ('exhaustive','screened','inferred')}
        reports = {}
        for rep in range(8):
            for k in (('exhaustive','screened','inferred') if rep%2==0 else ('inferred','screened','exhaustive')):
                start,cpu = perf_counter_ns(),process_time_ns()
                r = retrieve_operator(target,catalog,dimension=2,expected_catalog_pin=p,screen=k!='exhaustive',infer=k=='inferred')
                samples[k].append(dict(wall_ns=perf_counter_ns()-start,cpu_ns=process_time_ns()-cpu))
                assert r['status']=='EXACT_PROOF' and r['search_status']=='POOL_EXHAUSTED'
                assert verify(r['program'],target,dimension=2,expected_pin=r['program_pin'])['status']=='EXACT_PROOF'
                reports[k] = r
            a=reports['exhaustive']
            for b in (reports['screened'],reports['inferred']):
                assert all(a[k]==b[k] for k in ('program_pin','matches','replayed','bindings','selected_cost'))
        rows.append(dict(shift=[i,j],target=target,arms={k:dict(
            **{m:reports[k][m] for m in ('program_pin','work','bindings','matches','replayed','screened_out','join_screened_out','exact_checks','selected_cost')},
            samples=samples[k],median_wall_ns=median(s['wall_ns'] for s in samples[k]),
            median_cpu_ns=median(s['cpu_ns'] for s in samples[k])) for k in samples}))
    return dict(schema=1,rows=rows,summary={k:{m:sum(r['arms'][k][m] for r in rows)
           for m in ('work','bindings','matches','replayed','screened_out','join_screened_out','exact_checks','selected_cost','median_wall_ns','median_cpu_ns')}
           for k in ('exhaustive','screened','inferred')},
           limitations='Nine constructed shift cases; common operator acquisition/admission excluded. Counted work is not CPU instructions. No independent generalization or universal speed claim.')


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2))
