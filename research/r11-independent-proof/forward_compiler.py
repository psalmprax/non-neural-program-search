"""Bounded proof-producing min-plus closure execution.
Fixes missing positive conjunction antecedents in ordinary backward search.
Independent checker admits only actual typed proof terms; no model trust.
"""
from proof_core import *
def compile_forward(formula,cap):
 known={};ctx=[];g=formula;used=0;derived=0
 # Each introduction and newly constructed proof term counted.
 while ctor(g,'I') and used<cap:
  ty=g[1];known.setdefault(ty,('h',len(ctx)));ctx.append(ty);g=g[2];used+=1
 if ctor(g,'I'):return None,used,derived
 def add(ty,p):
  nonlocal used,derived
  if ty in known:return known[ty]
  if used>=cap:return None
  assert infer(p,tuple(ctx))==ty;known[ty]=p;used+=1;derived+=1;return p
 def build(ty):
  if ty in known:return known[ty]
  if used>=cap:return None
  if ctor(ty,'A'):
   a=build(ty[1]);b=build(ty[2]) if a else None
   return add(ty,('pair',a,b)) if b else None
  if ctor(ty,'O'):
   a=build(ty[1])
   if a:return add(ty,('inl',a,ty[2]))
   b=build(ty[2])
   if b:return add(ty,('inr',ty[1],b))
  return None
 def finish():
  p=build(g)
  if p is None and F in known:p=add(g,('absurd',g,known[F]))
  if p is None:return None
  for ty in reversed(ctx):p=('lam',ty,p)
  assert infer(p)==formula;return p
 p=finish()
 if p:return p,used,derived
 while used<cap:
  prev=len(known)
  for h,proof in list(known.items()):
   if used>=cap:break
   if ctor(h,'A'):
    for idx in (1,2):
     if h[idx] not in known:add(h[idx],('fst' if idx==1 else 'snd',proof))
   elif ctor(h,'I') and h[2] not in known:
    a=build(h[1])
    if a:add(h[2],('app',proof,a))
   p=finish()
   if p:return p,used,derived
  if len(known)==prev:break
 return None,used,derived
