"""Finite proof-graph cost potential: independent deterministic add-on to
frozen learned scores, not new model weights. Only exact proof verifier admits outputs.
"""
from functools import lru_cache
import math
from proof_core import *
@lru_cache(maxsize=32768)
def cost_facts(ctx):
 # Min-plus forward proof-tree cost under conjunction projection and
 # implication application. Each edge represents a genuine typed derivation.
 d={h:0 for h in ctx}
 while True:
  updates={}
  def put(h,k):
   if k<d.get(h,100000) and k<updates.get(h,100000):updates[h]=k
  for h,k in d.items():
   if ctor(h,'A'):
    put(h[1],k+1);put(h[2],k+1)
   if ctor(h,'I') and h[1] in d:put(h[2],k+d[h[1]]+1)
  if not updates:return d
  d.update(updates)
@lru_cache(maxsize=65536)
def potential(ctx,g,look=2):
 d=cost_facts(ctx)
 if g in d:return 1+d[g]
 if F in d:return 2+d[F]
 # Atom support only a heuristic on non-reachable goals, not a certificate.
 ga=atoms(g);cover=frozenset().union(*(atoms(h) for h in d)) if d else frozenset()
 fallback=16+2*len(ga-cover)+size(g)/8
 if look<=0:return fallback
 candidates=[fallback]
 if ctor(g,'I'):candidates.append(1+potential(ctx+(g[1],),g[2],look-1))
 if ctor(g,'A'):candidates.append(1+potential(ctx,g[1],look-1)+potential(ctx,g[2],look-1))
 if ctor(g,'O'):candidates.append(1+min(potential(ctx,g[1],look-1),potential(ctx,g[2],look-1)))
 for h,k in d.items():
  if ctor(h,'I') and h[2]==g:candidates.append(k+1+potential(ctx,h[1],look-1))
 return min(candidates)
@lru_cache(maxsize=65536)
def geom(ctx,g,a):
 ch=children(ctx,g,a)
 return math.log1p(sum(potential(c,f) for c,f in ch))
def ranker(model=None,policy='learned',weight=0):
 stats={'model_rows':0,'model_calls':0,'geometry_rows':0};cache={}
 def rank(ctx,g,aa):
  if len(aa)<2:return aa
  if policy=='structural':return sorted(aa,key=lambda a:structural(ctx,g,a))
  aa=sorted(aa,key=tier)
  if tier(aa[0])==0:return aa
  key=(ctx,g,tuple(aa))
  if key in cache:return cache[key]
  groups={}
  for a in aa:groups.setdefault(tier(a),[]).append(a)
  out=[]
  for key0,group in groups.items():
   if len(group)<2:out.extend(group);continue
   if policy=='geometry':
    stats['geometry_rows']+=len(group);out.extend(sorted(group,key=lambda a:(geom(ctx,g,a),structural(ctx,g,a))))
    continue
   yy=model([features(ctx,g,a) for a in group]);stats['model_rows']+=len(group);stats['model_calls']+=1
   use=policy in ('mixed','margin')
   if policy=='margin':
    top=sorted(map(float,yy),reverse=True);use=top[0]-top[1]<=weight
   if use:
    stats['geometry_rows']+=len(group)
    factor=weight if policy=='mixed' else 1.0;ss=[float(v)-factor*geom(ctx,g,a) for a,v in zip(group,yy)]
   else:ss=list(map(float,yy))
   out.extend(group[i] for i in sorted(range(len(group)),key=lambda i:-ss[i]))
  if len(cache)<32768:cache[key]=out
  return out
 return rank,stats
def clear_geometry():
 cost_facts.cache_clear();potential.cache_clear();geom.cache_clear()
