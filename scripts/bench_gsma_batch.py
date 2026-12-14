"""Development-only comparison of single-point and bounded batch GSMA execution.

The same six-instruction rational DAG and selection receipt are supplied to
each arm. Initial receipt generation is outside both timed arms; each arm
includes all proof and selection replays required by its public interface.
"""
from fractions import Fraction
from random import Random
from statistics import median
from time import perf_counter_ns, process_time_ns
import json
import sys

from scientia_x.computational_dag import compile_dag
from scientia_x.gsma_dag import select_verified_dag
from scientia_x.gsma_execution import evaluate_batch, evaluate_selection


def run():
    x,y,z = ([[[1,0,0],'1']], [[[0,1,0],'1']], [[[0,0,1],'1']])
    expr = ['add',['mul',x,y],['mul',x,z]]
    c = compile_dag(expr,dimension=3)
    if c['status'] != 'COMPILED':
        raise AssertionError('fixture compilation')
    p = c['program']
    args = dict(dimension=3,expected_pin=c['program_pin'],root=2,k=1)
    r = select_verified_dag(p,expr,**args)
    rng = Random(17050)
    points = [[str(Fraction(rng.randint(-9,9),rng.randint(1,7)))
               for _ in range(3)] for _ in range(64)]
    profiles = []
    for size in (1,4,16,64):
        sample = points[:size]
        funcs = {'single':lambda:[evaluate_selection(p,expr,r,point=pt,**args) for pt in sample],
                 'batch':lambda:evaluate_batch(p,expr,r,points=sample,**args)}
        times = {key:[] for key in funcs}
        for i in range(12):
            for key in (('single','batch') if i%2==0 else ('batch','single')):
                t,cpu=perf_counter_ns(),process_time_ns()
                result=funcs[key]()
                times[key].append(dict(wall_ns=perf_counter_ns()-t,
                                       cpu_ns=process_time_ns()-cpu))
                if key=='single':
                    singles=result
                    if any(s['status']!='EVALUATED' for s in singles):
                        raise AssertionError('single evaluation refused')
                else:
                    batch=result
                    if batch['status']!='EVALUATED':
                        raise AssertionError('batch evaluation refused')
            if [s['values'] for s in singles]!=batch['rows']:
                raise AssertionError('different arithmetic results')
            for pt,row in zip(sample,batch['rows']):
                a,b,c=map(Fraction,pt)
                if [Fraction(v['value']) for v in row]!=[a*b,a*c]:
                    raise AssertionError('independent point check failed')
        profiles.append(dict(points=size,samples=times,
                             medians={k:{m:median(s[m] for s in v)
                                         for m in ('wall_ns','cpu_ns')}
                                      for k,v in times.items()},
                             single_selection_work={k:sum(s['selection_work'][k] for s in singles)
                                                    for k in singles[0]['selection_work']},
                             batch_selection_work=batch['selection_work'],
                             single_evaluation_work=sum(s['evaluation_work'] for s in singles),
                             batch_evaluation_work=batch['evaluation_work'],
                             result_bytes=batch['result_bytes']))
    return dict(schema=1,python=sys.version.split()[0],repetitions=12,
                profiles=profiles,
                limitations='Six-instruction constructed development DAG. In-process only. No OS containment or general speed claim.')


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True))
