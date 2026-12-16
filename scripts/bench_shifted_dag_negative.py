"""Development-only shifted-coordinate negative control (requires SymPy).

Run: PYTHONPATH=src python scripts/bench_shifted_dag_negative.py
No external datasets, sealed inputs, or engine default changes.
"""
from hashlib import sha256
import platform
import sympy
from scientia_x.dag_rewrite import optimize_dag

import json
from fractions import Fraction as F
from random import Random
from math import gcd,comb
from statistics import median
from time import process_time_ns
from sympy import Poly, symbols, Rational, factor_list
from scientia_x.computational_dag import compile_dag, verify
X=symbols('x')
def leaf(p): return [[[k],str(v)] for k,v in sorted(p.items()) if v]
def const(v): return leaf({0:v})
def translate(ps,s):
 return {i:v for i in range(7) if (v:=sum(p*comb(k,i)*s**(k-i) for k,p in ps.items() if k>=i))}
def horner(ps,x,compress=False):
 exps=sorted(ps,reverse=True)
 g=gcd(*exps) if compress else 1
 g=max(1,g)
 if g>1:x=['pow',x,g]
 result=const(ps[exps[0]])
 for k,j in zip(exps,exps[1:]+[0]):
  delta=(k-j)//g
  if delta:result=['mul',result,['pow',x,delta] if delta>1 else x]
  if j or k: 
   if j in ps and j!=k:result=['add',result,const(ps[j])]
 return result
def centered(ps):
 n=max(ps)
 return ps.get(n-1,F(0))/(n*ps[n])
def propose(ps):
 shift=centered(ps)
 return horner(translate(ps,-shift),['add',leaf({1:F(1)}),const(shift)] if shift else leaf({1:F(1)}),True)
def conventional_shift(ps):
 obj=Poly(sum(Rational(v.numerator,v.denominator)*X**k for k,v in ps.items()),X,domain='QQ')
 shift=centered(ps)
 pp=obj.shift(-Rational(shift.numerator,shift.denominator))
 q={ex[0]:F(coeff) for ex,coeff in pp.terms()}
 return horner(q,['add',leaf({1:F(1)}),const(shift)] if shift else leaf({1:F(1)}),True)
def conventional_factor(ps):
 c,factors=factor_list(sum(Rational(v.numerator,v.denominator)*X**k for k,v in ps.items()))
 r=const(F(c))
 for factor,power in factors:
  q=leaf({k[0]:F(v) for k,v in Poly(factor,X).terms()})
  r=['mul',r,['pow',q,power] if power>1 else q]
 return r
def fixtures():
 rng=Random(2026121629)
 for family in ('shifted-even','shifted-cubic','ordinary-sparse','perturbed','dense'):
  for i in range(12):
   k=(2,4,6) if family in ('shifted-even','perturbed') else (3,6) if family=='shifted-cubic' else (1,3,6) if family=='ordinary-sparse' else (1,2,3,4,5,6)
   q={k:F(rng.choice((-3,-2,-1,1,2,3))) for k in (0,*k)}
   shift=F(rng.choice((-4,-3,-2,2,3,4))) if family in ('shifted-even','shifted-cubic','perturbed') else F(0)
   ps=translate(q,shift)
   if family=='perturbed':ps[1]=ps.get(1,F(0))+1
   yield family,{k:v for k,v in ps.items() if v}
ARMS={'expanded':lambda p:leaf(p),'horner':lambda p:horner(p,leaf({1:F(1)}),True),
      'factor':conventional_factor,'centered_reference':conventional_shift,'candidate':propose}
def run():
 print(json.dumps({"schema":1,"seed":2026121629,"python":platform.python_version(),
                   "sympy":sympy.__version__,"cases":60,"timed_rounds":4},sort_keys=True))
 for index,(family,ps) in enumerate(fixtures()):
  target=leaf(ps)
  names=(*ARMS,'repository_rewrite')
  times={k:[] for k in names}
  answers={}
  for trial in range(5):
   for name in names[trial:]+names[:trial]:
    start=process_time_ns()
    if name=='repository_rewrite':
     row=optimize_dag(target,dimension=1,max_ops=100000)
     answer=(row['selected_cost'],row['work']) if row['status']=='EXACT_PROOF' else None
    else:
     expression=ARMS[name](ps)
     try:
      c=compile_dag(expression,dimension=1,power_strategy='shared')
     except ValueError as exc:
      if str(exc)!='invalid expression':
       raise
      answer=None
     else:
      v=verify(c['program'],target,dimension=1,expected_pin=c['program_pin'],max_ops=100000-c['work'])
      if v['status']!='EXACT_PROOF' or v['arithmetic_cost']!=c['shared_cost']:
       raise AssertionError((family,name,v))
      answer=(c['shared_cost'],c['work']+v['work'])
    ns=process_time_ns()-start
    if trial:
     times[name].append(ns)
     if answers[name]!=answer:
      raise AssertionError('nondeterministic cost or outcome')
    else:
     answers[name]=answer
  print(json.dumps(dict(case=index,family=family,
           input_sha256=sha256(json.dumps(target,separators=(',',':')).encode()).hexdigest(),
           costs=answers,cpu_ns=times),sort_keys=True,separators=(',',':')))


if __name__=='__main__':
 run()
