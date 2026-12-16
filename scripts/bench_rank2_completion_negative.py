"""Development-only exact rank-two completion negative control.

Run: python scripts/bench_rank2_completion_negative.py (requires SymPy).
Synthetic inputs only; no application or sealed evidence dependencies.
"""
import itertools as I, json
from random import Random
from time import process_time_ns
import sympy as S
N=4
MINORS=list(I.product(I.combinations(range(N),3),repeat=2))
def fixtures():
 rng=Random(2026121637)
 for group,n in (('masked',18),('ambiguous',4),('contradiction',4)):
  for k in range(n):
   while True:
    a=S.Matrix([[rng.randrange(-3,4) for _ in range(2)] for _ in range(N)])
    b=S.Matrix([[rng.randrange(-3,4) for _ in range(N)] for _ in range(2)])
    truth=a*b
    if truth[:2,:2].det()!=0:break
   if group=='masked':holes=sorted(rng.sample(list(range(16)),3+k%3))
   if group=='ambiguous':holes=list(range(12,16))
   if group=='contradiction':
    holes=[15]
    truth[2,2]+=1
   yield group,truth,holes
def equations(m):
 return [S.expand(m.extract(i,j).det(method='domain-ge')) for i,j in MINORS]
def solve_linear(pols,variables):
 # Return certified elementary-row witnesses by augmenting a linear system
 # with identity columns; E*A yields the canonical pivot rows up to A columns.
 a,b=S.linear_eq_to_matrix(pols,variables)
 if not a.rows:return {},False
 mat=a.row_join(-b).row_join(S.eye(a.rows))
 r=0
 for c in range(len(variables)):
  pivot=next((k for k in range(r,a.rows) if mat[k,c]!=0),None)
  if pivot is None:continue
  mat.row_swap(pivot,r)
  p=mat[r,c]
  for j in range(mat.cols):mat[r,j]/=p
  for k in range(a.rows):
   if k==r:continue
   p=mat[k,c]
   if p:
    for j in range(mat.cols):mat[k,j]-=p*mat[r,j]
  r+=1
  if r==a.rows:break
 found={}
 for row in range(a.rows):
  nonzero=[j for j in range(len(variables)) if mat[row,j]]
  if len(nonzero)>1:continue
  coeff=mat[row,len(variables)+1:]
  proof=S.expand(sum(x*y for x,y in zip(coeff,pols,strict=True)))
  if not nonzero:
   if mat[row,len(variables)]:
    assert proof==mat[row,len(variables)]
    return {},True
   continue
  j=nonzero[0];value=-mat[row,len(variables)]/mat[row,j]
  assert proof==S.expand(mat[row,j]*(variables[j]-value))
  found[variables[j]]=value
 return found,False
def run_arm(initial,variables,arm):
 pols=equations(initial)
 if arm=='groebner':
  basis=S.groebner(pols,*variables,domain=S.QQ)
  if basis.contains(S.Integer(1)):return 'contradiction',{},0
  vals={v:basis.reduce(v)[1] for v in variables}
  vals={v:q for v,q in vals.items() if not q.free_symbols}
  return ('exact' if len(vals)==len(variables) else 'abstain'),vals,len(pols)
 found={};work=0
 while True:
  active=[v for v in variables if v not in found]
  loop=[];singles={}
  for p in pols:
   work+=1
   t=S.expand(p.subs(found,simultaneous=True)) if found else p
   if not t.free_symbols:
    if t:return 'contradiction',{},work
    continue
   pv=S.Poly(t,*active)
   if pv.total_degree()!=1:continue
   if arm=='coupled':loop.append(t)
   elif len(t.free_symbols)==1:
    z=next(iter(t.free_symbols))
    q=-t.subs(z,0)/t.coeff(z)
    assert S.expand(t.subs(z,q))==0
    if z in singles and singles[z]!=q:return 'contradiction',{},work
    singles[z]=q
  if arm=='coupled':
   singles,bad=solve_linear(loop,active)
   if bad:return 'contradiction',{},work
  if not singles:break
  found.update(singles)
 return ('exact' if len(found)==len(variables) else 'abstain'),found,work
def main():
 print(json.dumps({'seed':2026121637,'shape':[4,4],'rank':2,'sympy':S.__version__}))
 for idx,(group,truth,holes) in enumerate(fixtures()):
  initial=truth.copy()
  variables=S.symbols('z:'+str(len(holes)))
  for k,v in zip(holes,variables,strict=True):initial[k//4,k%4]=v
  if group=='ambiguous':
   zero=truth.copy()
   first=truth.copy()
   zero[3,:]=S.zeros(1,4)
   first[3,:]=truth[0,:]
   assert zero!=first and zero.rank()==first.rank()==2
   assert all(zero[i,j]==first[i,j]==initial[i,j] for i in range(3) for j in range(4))
  elif group=='contradiction':
   assert initial[:3,:3].det()!=0 and not initial[:3,:3].free_symbols
  rows={}
  names=('singleton','coupled','groebner')
  for trial in range(3):
   for name in names[trial:]+names[:trial]:
    start=process_time_ns()
    status,vals,work=run_arm(initial,variables,name)
    dt=process_time_ns()-start
    if group!='contradiction':
     assert all(vals.get(v,truth[k//4,k%4])==truth[k//4,k%4]
                for k,v in zip(holes,variables,strict=True))
    if status=='exact':
     check=initial.subs(vals,simultaneous=True)
     assert check.rank()<=2 and all(x==y for x,y in zip(check,truth,strict=True))
    if group=='contradiction':assert status=='contradiction',(idx,name,status)
    elif group=='ambiguous':assert status=='abstain',(idx,name,status)
    else:assert status!='contradiction'
    if trial==0:rows[name]=dict(status=status,recovered=len(vals),work_proxy=work,cpu_ns=[])
    assert rows[name]['status']==status and rows[name]['recovered']==len(vals)
    rows[name]['cpu_ns'].append(dt)
  print(json.dumps({'case':idx,'family':group,'holes':holes,'observed':[[None if i*4+j in holes else int(truth[i,j]) for j in range(4)] for i in range(4)],'results':rows},sort_keys=True))
if __name__=='__main__':main()
