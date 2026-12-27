"""Independent constructive propositional search and type-checker.
Feature layout exactly the frozen 59-input proof-ranker contract.
No torch dependency; no model access in type checking.
"""
from functools import lru_cache
I=lambda a,b:('I',a,b);A=lambda a,b:('A',a,b);O=lambda a,b:('O',a,b);F='F'
TYPES=('exact','false','intro','split','apply','expand','derive','cases','left','right')
MAX_CONTEXT=12;DEPTH=22
def ctor(f,k):return isinstance(f,tuple) and f[0]==k
@lru_cache(maxsize=65536)
def size(f):return 1 if isinstance(f,str) else 1+size(f[1])+size(f[2])
@lru_cache(maxsize=65536)
def depth(f):return 1 if isinstance(f,str) else 1+max(depth(f[1]),depth(f[2]))
@lru_cache(maxsize=65536)
def atoms(f):return frozenset((f,)) if isinstance(f,str) else atoms(f[1])|atoms(f[2])
@lru_cache(maxsize=65536)
def closure(ctx):
 s=set(ctx)
 while True:
  extra=set()
  for h in s:
   if ctor(h,'A'):extra.update(h[1:])
   if ctor(h,'I') and h[1] in s:extra.add(h[2])
  if extra<=s:return frozenset(s)
  s|=extra
def actions(ctx,g):
 out=[]
 for i,h in enumerate(ctx):
  if h==g:out.append(('exact',i))
  if h==F:out.append(('false',i))
 if ctor(g,'I'):out.append(('intro',-1))
 if ctor(g,'A'):out.append(('split',-1))
 out.extend(('apply',i) for i,h in enumerate(ctx) if ctor(h,'I') and h[2]==g)
 if len(ctx)<MAX_CONTEXT-1:
  for i,h in enumerate(ctx):
   if ctor(h,'A') and (h[1] not in ctx or h[2] not in ctx):out.append(('expand',i))
   if ctor(h,'I') and h[1] in ctx and h[2] not in ctx:out.append(('derive',i))
  out.extend(('cases',i) for i,h in enumerate(ctx) if ctor(h,'O') and not(h[1] in ctx and h[2] in ctx))
 if ctor(g,'O'):out.extend([('left',-1),('right',-1)])
 return out
def children(ctx,g,a):
 op,i=a
 if op in ('exact','false'):return []
 if op=='intro':return [(ctx+(g[1],),g[2])]
 if op=='split':return [(ctx,g[1]),(ctx,g[2])]
 if op=='apply':return [(ctx,ctx[i][1])]
 if op=='expand':return [(ctx+(ctx[i][1],ctx[i][2]),g)]
 if op=='derive':return [(ctx+(ctx[i][2],),g)]
 if op=='cases':return [(ctx+(ctx[i][1],),g),(ctx+(ctx[i][2],),g)]
 if op in ('left','right'):return [(ctx,g[1 if op=='left' else 2])]
 raise ValueError(op)
def shape(f):return [float(isinstance(f,str)),float(ctor(f,'I')),float(ctor(f,'A')),float(ctor(f,'O')),size(f)/32,depth(f)/12]
@lru_cache(maxsize=65536)
def facts(ctx,g):
 s=closure(ctx);ga=atoms(g)
 return [float(g in ctx),float(g in s),float(F in s),sum(ctor(h,'I') and h[2]==g for h in s)/12,len(s)/24,sum(bool(ga&atoms(h)) for h in s)/24,len(ctx)/12,*shape(g)]
@lru_cache(maxsize=65536)
def features(ctx,g,a):
 op,i=a;h=ctx[i] if i>=0 else None;ch=children(ctx,g,a)
 v=[float(op==k) for k in TYPES]+facts(ctx,g)+(shape(h) if h is not None else [0.]*6)
 v += [len(ch)/2,sum(size(f) for _,f in ch)/64,sum(f in closure(c) for c,f in ch)/2,sum(f not in closure(c) and F not in closure(c) for c,f in ch)/2]
 cf=[facts(c,f) for c,f in ch];dim=len(facts(ctx,g))
 v += [sum(x[j] for x in cf)/max(1,len(cf)) for j in range(dim)]+[max((x[j] for x in cf),default=0.) for j in range(dim)]
 assert len(v)==59
 return tuple(v)
def tier(a):return {'exact':0,'false':0,'intro':1,'split':1,'expand':2,'derive':2}.get(a[0],3)
def structural(ctx,g,a):
 ch=children(ctx,g,a);unclosed=sum(h not in closure(c) and F not in closure(c) for c,h in ch)
 return (tier(a),unclosed,sum(size(h) for c,h in ch),len(ch))
def infer(p,ctx=()):
 op=p[0]
 if op=='h':
  assert type(p[1]) is int and 0<=p[1]<len(ctx);return ctx[p[1]]
 if op=='lam':return I(p[1],infer(p[2],ctx+(p[1],)))
 if op=='pair':return A(infer(p[1],ctx),infer(p[2],ctx))
 if op=='inl':return O(infer(p[1],ctx),p[2])
 if op=='inr':return O(p[1],infer(p[2],ctx))
 if op=='app':
  f=infer(p[1],ctx);a=infer(p[2],ctx);assert ctor(f,'I') and f[1]==a;return f[2]
 if op in ('fst','snd'):
  f=infer(p[1],ctx);assert ctor(f,'A');return f[1 if op=='fst' else 2]
 if op=='let':return infer(p[2],ctx+(infer(p[1],ctx),))
 if op=='case':
  f=infer(p[1],ctx);assert ctor(f,'O');a=infer(p[2],ctx+(f[1],));b=infer(p[3],ctx+(f[2],));assert a==b;return a
 if op=='absurd':assert infer(p[2],ctx)==F;return p[1]
 raise ValueError(op)
def search(g0,rank,cap=128):
 nodes=0
 def go(ctx,g,d,path):
  nonlocal nodes
  key=(ctx,g)
  if d<=0 or key in path or len(ctx)>MAX_CONTEXT or nodes>=cap:return None
  nodes+=1;aa=rank(ctx,g,actions(ctx,g));path=path|{key}
  def sub(c,h):return go(c,h,d-1,path)
  for op,i in aa:
   term=None
   if op=='exact':term=('h',i)
   elif op=='false':term=('absurd',g,('h',i))
   elif op=='intro':
    u=sub(ctx+(g[1],),g[2]);term=('lam',g[1],u) if u else None
   elif op=='split':
    u=sub(ctx,g[1]);v=sub(ctx,g[2]) if u else None;term=('pair',u,v) if v else None
   elif op=='apply':
    u=sub(ctx,ctx[i][1]);term=('app',('h',i),u) if u else None
   elif op=='expand':
    h=ctx[i];u=sub(ctx+(h[1],h[2]),g);term=('let',('fst',('h',i)),('let',('snd',('h',i)),u)) if u else None
   elif op=='derive':
    h=ctx[i];u=sub(ctx+(h[2],),g);term=('let',('app',('h',i),('h',ctx.index(h[1]))),u) if u else None
   elif op=='cases':
    h=ctx[i];u=sub(ctx+(h[1],),g);v=sub(ctx+(h[2],),g) if u else None;term=('case',('h',i),u,v) if v else None
   elif op=='left':
    u=sub(ctx,g[1]);term=('inl',u,g[2]) if u else None
   elif op=='right':
    u=sub(ctx,g[2]);term=('inr',g[1],u) if u else None
   if term is not None:return term
   if nodes>=cap:break
  return None
 p=go((),g0,DEPTH,set())
 if p is not None:assert infer(p)==g0
 return p,nodes
def tuple_tree(x):return tuple(map(tuple_tree,x)) if isinstance(x,list) else x
def clear_caches():
 for x in (size,depth,atoms,closure,facts,features):x.cache_clear()
