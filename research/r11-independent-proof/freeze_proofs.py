"""Fresh independently constructed proof-certificate and countermodel panel.
No checkpoint, ranker, search, or prior score used. Formula alphabets include
>=5 distinct variables, beyond the source ranker's 4-atom synthetic grammar.
"""
from pathlib import Path
import random,json,hashlib,itertools
from collections import Counter
from proof_core import *
P=Path(__file__).parent
H=lambda i:('h',i);App=lambda a,b:('app',a,b);Pair=lambda a,b:('pair',a,b);L=lambda a,b:('lam',a,b);Case=lambda a,b,c:('case',a,b,c);Fst=lambda a:('fst',a);Snd=lambda a:('snd',a);Abs=lambda a,b:('absurd',a,b)
def canon(f):
 names={}
 def go(x):
  if isinstance(x,str):
   if x==F:return F
   if x not in names:names[x]=str(len(names))
   return names[x]
  return (x[0],go(x[1]),go(x[2]))
 return go(f)
def forces(f,w,succ,val):
 if isinstance(f,str):return False if f==F else bool(val[f]>>w&1)
 o,a,b=f
 if o=='I':return all(not forces(a,v,succ,val) or forces(b,v,succ,val) for v in succ[w])
 if o=='A':return forces(a,w,succ,val) and forces(b,w,succ,val)
 if o=='O':return forces(a,w,succ,val) or forces(b,w,succ,val)
 raise ValueError(o)
def counter(f,constructive=False):
 aa=sorted(atoms(f)-{F})
 frames=[((0,1),(1,)),((0,),( ))] if constructive else [((0,),)]
 # Explicit one- or two-world reflexive/transitive frames.
 frames=[((0,1),(1,))] if constructive else [((0,),)]
 for s in frames:
  allowed=[m for m in range(1<<len(s)) if all(not(m>>w&1) or all(m>>v&1 for v in ss) for w,ss in enumerate(s))]
  for vv in itertools.product(allowed,repeat=len(aa)):
   val=dict(zip(aa,vv))
   if not forces(f,0,s,val):return {'successors':s,'valuation':val,'root':0}
 return None
def make_positive(r,family):
 # Six unique atoms with random compound substitutions on two positions;
 # shuffle premise order, add disconnected distractor implications.
 a,b,c,d,e,u=[f'V{i}' for i in r.sample(range(20),6)]
 if r.random()<.45:a=A(a,u)
 if r.random()<.45:c=O(c,u)
 specs=[];goal=None
 def add(name,ty):specs.append((name,ty))
 if family=='diamond':
  add('a',a);add('ab',I(a,b));add('ac',I(a,c));add('join',I(A(b,c),d));add('de',I(d,e));goal=e
  def term(h,n):return App(h('de'),App(h('join'),Pair(App(h('ab'),h('a')),App(h('ac'),h('a')))))
 elif family=='nested_cases':
  add('ab',O(a,b));add('cd',O(c,d));add('ac',I(a,I(c,e)));add('ad',I(a,I(d,e)));add('bc',I(b,I(c,e)));add('bd',I(b,I(d,e)));goal=e
  def term(h,n):return Case(h('ab'),Case(h('cd'),App(App(h('ac'),H(n)),H(n+1)),App(App(h('ad'),H(n)),H(n+1))),Case(h('cd'),App(App(h('bc'),H(n)),H(n+1)),App(App(h('bd'),H(n)),H(n+1))))
 elif family=='continuation':
  add('ha',I(I(a,b),d));add('ac',I(a,c));add('cb',I(c,b));add('de',I(d,e));goal=e
  def term(h,n):return App(h('de'),App(h('ha'),L(a,App(h('cb'),App(h('ac'),H(n))))))
 elif family=='contradiction':
  add('ab',A(a,b));add('ac',I(a,c));add('bd',I(b,d));add('cd',I(A(c,d),F));goal=e
  def term(h,n):return Abs(e,App(h('cd'),Pair(App(h('ac'),Fst(h('ab'))),App(h('bd'),Snd(h('ab'))))))
 elif family=='branch_product':
  add('choice',O(A(a,b),A(c,d)));add('bc',I(b,d));add('ca',I(c,a));add('de',I(d,e));add('au',I(a,u));goal=A(u,e)
  def term(h,n):return Case(h('choice'),Pair(App(h('au'),Fst(H(n))),App(h('de'),App(h('bc'),Snd(H(n))))),Pair(App(h('au'),App(h('ca'),Fst(H(n)))),App(h('de'),Snd(H(n)))))
 elif family=='nested_goal':
  add('ab',I(a,b));add('bc',I(b,c));add('cd',I(c,d));add('de',I(d,e));goal=I(a,O(u,e))
  def term(h,n):return L(a,('inr',u,App(h('de'),App(h('cd'),App(h('bc'),App(h('ab'),H(n)))))))
 elif family=='shared_disjunction':
  add('ab',O(a,b));add('ac',I(a,c));add('bc',I(b,c));add('cd',I(c,d));add('ce',I(c,e));goal=A(d,e)
  def term(h,n):
   def branch(k):return Pair(App(h('cd'),App(h(k),H(n))),App(h('ce'),App(h(k),H(n))))
   return Case(h('ab'),branch('ac'),branch('bc'))
 elif family=='higher_order_bridge':
  add('f',I(I(a,b),I(c,d)));add('ab',I(a,b));add('c',c);add('de',I(d,e));goal=e
  def term(h,n):return App(h('de'),App(App(h('f'),h('ab')),h('c')))
 else:raise ValueError(family)
 # Fresh irrelevant hypotheses: variable + cycle, ensure >=5 atoms. Avoid
 # creating context beyond original bounded model's 12-premise capacity.
 for i in range(r.randint(1,2)):
  v=f'D{r.randrange(10)}';w=f'E{r.randrange(10)}';add('decoy'+str(i),r.choice([I(v,w),A(v,w),O(v,w),I(v,v)]))
 r.shuffle(specs);idx={name:i for i,(name,_) in enumerate(specs)};p=term(lambda n:H(idx[n]),len(specs));g=goal
 for name,ty in reversed(specs):p=L(ty,p);g=I(ty,g)
 assert infer(p)==g and len(atoms(g)-{F})>=5
 return g,p
FAMILIES=('diamond','nested_cases','continuation','contradiction','branch_product','nested_goal','shared_disjunction','higher_order_bridge')
def panel(seed,per_family,neg_count,seen):
 r=random.Random(seed);rows=[]
 for family in FAMILIES:
  i=0
  while i<per_family:
   g,p=make_positive(r,family);sig=canon(g)
   if sig in seen or size(g)>112:continue
   seen.add(sig);rows.append({'id':f'{family}_{i}','family':family,'expected':True,'formula':g,'certificate':p,'formula_size':size(g)});i+=1
 for mode in ('classical_invalid','constructive_invalid'):
  i=0
  while i<neg_count:
   a,b,c,d,e=[f'N{j}' for j in r.sample(range(20),5)]
   if mode=='classical_invalid':
    g=r.choice([I(A(I(a,b),a),c),I(O(a,b),A(a,b)),I(I(a,b),I(b,a)),I(A(a,b),I(c,d))])
   else:g=r.choice([O(a,I(a,F)),I(I(I(a,F),F),a),I(I(I(a,b),a),a)])
   # Add fresh unrelated antecedents, each can be true in countermodel.
   for h in r.sample([I(c,c),I(d,d),I(e,e),A(c,d),O(d,e)],3):g=I(h,g)
   sig=canon(g)
   if sig in seen or len(atoms(g)-{F})<5:continue
   w=counter(g,mode=='constructive_invalid')
   if w is None or mode=='constructive_invalid' and counter(g) is not None:continue
   seen.add(sig);rows.append({'id':f'{mode}_{i}','family':mode,'expected':False,'formula':g,'countermodel':w,'formula_size':size(g)});i+=1
 r.shuffle(rows);return rows
def run():
 seen=set();dev=panel(1171101,8,12,seen);hold=panel(1171107,16,24,seen)
 for name,rows in [('development',dev),('holdout',hold)]:
  f=P/f'{name}-proofs.json';f.write_text(json.dumps({'scope':'fresh independent constructive terms, variable count>=5, independent finite Kripke countermodels, no model/search used in generation','seed':1171101 if name=='development' else 1171107,'rows':rows},indent=2));print(name,hashlib.sha256(f.read_bytes()).hexdigest(),len(rows),sum(x['expected'] for x in rows),min(len(atoms(x['formula'])-{F}) for x in rows))
if __name__=='__main__':run()
