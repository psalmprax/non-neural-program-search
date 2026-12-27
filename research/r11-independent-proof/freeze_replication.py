from pathlib import Path
import json,hashlib,random
from freeze_proofs import canon,make_positive,FAMILIES,counter
from proof_core import *
P=Path(__file__).parent
seen=set()
for k in ('development','holdout'):
 for r in json.loads((P/f'{k}-proofs.json').read_text())['rows']:seen.add(canon(tuple_tree(r['formula'])))
def new_panel(seed,per_family,nneg):
 rng=random.Random(seed);rows=[]
 for family in FAMILIES:
  i=0
  for _ in range(10000):
   if i==per_family:break
   g,p=make_positive(rng,family);sig=canon(g)
   if sig in seen or size(g)>112:continue
   seen.add(sig);rows.append({'id':f'{family}_{i}','family':family,'expected':True,'formula':g,'certificate':p});i+=1
  assert i==per_family
 for mode in ('classical_invalid','constructive_invalid'):
  i=0
  for _ in range(10000):
   if i==nneg:break
   a,b,c,d,e,u=[f'R{j}' for j in rng.sample(range(20),6)]
   if mode=='classical_invalid':g=rng.choice([I(A(I(a,b),a),c),I(O(a,b),A(a,b)),I(I(a,b),I(b,a)),I(A(a,b),I(c,d))])
   else:g=rng.choice([O(a,I(a,F)),I(I(I(a,F),F),a),I(I(I(a,b),a),a)])
   # Varied tautological antecedents, including compound identities.
   hs=[I(c,c),I(A(d,e),A(d,e)),I(O(e,u),O(e,u)),I(I(c,d),I(c,d)),I(u,u)]
   rng.shuffle(hs)
   for h in hs[:rng.randint(3,5)]:g=I(h,g)
   sig=canon(g)
   if sig in seen or len(atoms(g)-{F})<5 or size(g)>112:continue
   w=counter(g,mode=='constructive_invalid')
   if w is None or mode=='constructive_invalid' and counter(g) is not None:continue
   seen.add(sig);rows.append({'id':f'{mode}_{i}','family':mode,'expected':False,'formula':g,'countermodel':w});i+=1
  assert i==nneg
 rng.shuffle(rows);return rows
for k,seed,p,n in [('replication-development',1171291,6,9),('replication-holdout',1171297,15,20)]:
 rows=new_panel(seed,p,n);f=P/f'{k}-proofs.json';f.write_text(json.dumps({'scope':'fresh alpha-distinct post-diagnosis replication, independent constructive certificates and countermodels; no compiler/ranker output used for generation','seed':seed,'rows':rows},indent=2));print(k,hashlib.sha256(f.read_bytes()).hexdigest(),len(rows),sum(x['expected'] for x in rows))
