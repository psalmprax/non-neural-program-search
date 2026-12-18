"""Opaque point-evaluation ridge pilot. Requires SymPy."""
from fractions import Fraction as F
from random import Random
from itertools import product
from time import process_time_ns
import json
import sympy as S
X,Y=S.symbols("x y")
TRI=tuple((x,y) for y in range(5) for x in range(5-y))
MON=TRI
V=S.Matrix([[x**i*y**j for i,j in MON] for x,y in TRI])
VINV=V.inv()
LAG={n:S.Matrix([[x**i for i in range(n)] for x in range(n)]).inv() for n in (4,5)}
DOMAIN=range(-4,5)
SEED=2026121657

def one(values):
 return [F(c) for c in LAG[len(values)]*S.Matrix(values)]

def part(a,b,t,s,x,y):
 z=x+s*y+t
 return a*z**4+b*z**2

def diff(a,b,t,s,x,y):
 return part(a,b,t,s,x,y)-part(a,b,t,s,0,y)

def identify(symbolic):
 def c(i,j):return F(symbolic.get((i,j),0))
 a=c(4,0)
 if not a:return None
 s,t=c(3,1)/(4*a),c(3,0)/(4*a)
 if s not in DOMAIN or t not in DOMAIN:return None
 b=c(2,0)-6*a*t*t
 return a,b,t,s

def polynomial(parameters, q):
 a,b,t,s=parameters
 z=X+s*Y+t
 return S.Poly(a*z**4+b*z**2+sum(v*Y**k for k,v in enumerate(q)),X,Y,domain='QQ')

def certify(get, params, coeff=None):
 # Independent symbolic interpolation proof; every certificate is charged
 # all TRI nodes, including previously unobserved values.
 if coeff is None:coeff=dict(zip(MON,VINV*S.Matrix([get(*p) for p in TRI]),strict=True))
 q=one([get(0,y)-part(*params,0,y) for y in range(5)])
 return polynomial(params,q)==S.Poly.from_dict(coeff,(X,Y),domain='QQ')

def solve(oracle,arm):
 cache={}
 def get(x,y):
  if (x,y) not in cache:cache[x,y]=oracle(x,y)
  return cache[x,y]
 def done(ans):
  return dict(selected=None if ans is None else list(map(str,ans)),
              queries=len(cache),points=list(cache))
 if arm=='full-interpolation':
  v=VINV*S.Matrix([get(*p) for p in TRI])
  coeff=dict(zip(MON,v,strict=True))
  params=identify(coeff)
  return done(params if params and certify(get,params,coeff) else None)
 p=one([get(x,0) for x in range(5)])
 a=p[4]
 if not a:return done(None)
 t=p[3]/(4*a)
 if t not in DOMAIN:return done(None)
 b=p[2]-6*a*t*t
 if p[1]!=4*a*t**3+2*b*t:return done(None)
 if arm=='progressive-fixed':
  p1=one([get(x,1)-a*x**4 for x in range(4)])
  s=p1[3]/(4*a)-t
  if s not in DOMAIN:return done(None)
  candidates=[s]
 else:
  assert arm=='adaptive'
  candidates=list(DOMAIN)
  # Adaptively select the query minimizing largest remaining equivalence cell.
  options=[(x,y) for x,y in TRI if x and y]
  while len(candidates)>1 and options:
   def score(point):
    from collections import Counter
    counts=Counter(diff(a,b,t,s,*point) for s in candidates)
    return (max(counts.values()), (0,point[1]) not in cache, point[1],point[0])
   point=min(options,key=score)
   options.remove(point)
   x,y=point
   base=get(0,y)
   target=get(x,y)-base
   candidates=[s for s in candidates if diff(a,b,t,s,x,y)==target]
  if len(candidates)!=1:return done(None)
  s=candidates[0]
 params=a,b,t,s
 for x,y in TRI:
  if x and y:
   base=get(0,y)
   if get(x,y)-base!=diff(*params,x,y):return done(None)
 return done(params if certify(get,params) else None)

def worlds():
 rng=Random(SEED)
 for name,n in (('ridge',12),('outside-box',8),('perturbed',12),('ghost',8),('degree-two',6)):
  for k in range(n):
   a=F(rng.choice((-3,-2,-1,1,2,3)));b=F(rng.randrange(-2,3))
   s,t=map(F,(rng.choice(DOMAIN),rng.choice(DOMAIN)))
   if name=='outside-box':
    if k%2:t=F(5)
    else:s=F(5)
   q=tuple(rng.randrange(-2,3) for _ in range(5))
   poly=polynomial((a,b,t,s),q)
   if name=='degree-two':
    poly=S.Poly((b or 1)*(X+s*Y+t)**2+q[0],X,Y,domain='QQ')
   elif name=='perturbed':
    poly+=S.Poly((X**2-X)*Y,X,Y,domain='QQ') if k%2 else S.Poly(X*Y**2,X,Y,domain='QQ')
   elif name=='ghost':
    perturb=(X*(X-1)*Y*(Y-1)/4 if k%2 else X*Y*(Y-1)*(Y-2)/6)
    assert sum(bool(perturb.subs({X:x,Y:y})) for x,y in TRI)==1
    assert S.Poly(perturb,X,Y).total_degree()==4
    poly+=S.Poly(perturb,X,Y,domain='QQ')
   yield name,poly,(a,b,t,s) if name=='ridge' else None

def main():
 print(json.dumps(dict(seed=SEED,triangle=TRI,sympy=S.__version__)))
 arms=('adaptive','progressive-fixed','full-interpolation')
 for i,(name,poly,true_params) in enumerate(worlds()):
  assert poly.total_degree()<=4
  expected=list(map(str,true_params)) if true_params is not None else None
  rows={}
  for arm in arms[i%3:]+arms[:i%3]:
   start=process_time_ns()
   r=solve(lambda x,y:F(poly.eval({X:x,Y:y})),arm)
   r['cpu_ns']=process_time_ns()-start
   assert r['selected']==expected,(i,name,arm,expected,r)
   if expected:assert r['queries']==15
   rows[arm]=r
  print(json.dumps(dict(case=i,family=name,oracle_coefficients_for_replay=[[m,str(c)] for m,c in poly.terms()],
                        outcomes=rows),separators=(',',':'),sort_keys=True))

if __name__=='__main__':main()
