"""Actual frozen 59-input/8q STEM learned ranker inference without Torch.
Use compiled Heisenberg readout projected into scalar head and existing native
C engine; independent dense NumPy circuit verifies the compiled semantics.
"""
import ctypes as C,hashlib,math
from pathlib import Path
import numpy as np
from scipy.special import erf
from compiled_readout import compile_readout,FrozenReadout
P=Path(__file__).parent;R=P.parent/'axiom-ir-gtc'
LIB=R/'native/proof_rank/bin/linux-x86_64/libproof_rank.so'
LIB_SHA='6eda9567d18a20f8607e984f31ccb8dab3a60be285624c777c8d64ee57423068'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dense_readout(x,theta):
 x=np.asarray(x,float);theta=np.asarray(theta,float);m=len(x);state=np.zeros((m,256),float);state[:,0]=1;ix=np.arange(256)
 def ry(q,angle):
  a=ix[ix&(1<<q)==0];b=a|(1<<q);u=state[:,a].copy();v=state[:,b].copy();c=np.cos(angle/2)[:,None];s=np.sin(angle/2)[:,None];state[:,a]=c*u-s*v;state[:,b]=s*u+c*v
 def ent(layer):
  nonlocal state
  for p in range(2):
   for q in range((layer%2)^p,7,2):
    mapping=ix^(((ix>>q)&1)<<(q+1));state=state[:,mapping]
 for q in range(8):ry(q,np.pi*x[:,q]/2+theta[q])
 ent(0)
 for q in range(8):ry(q,np.full(m,theta[8+q]))
 ent(1)
 prob=state*state;z=[prob@(1-2*((ix>>q)&1)) for q in range(8)];zz=[prob@(1-2*(((ix>>q)^(ix>>(q+1)))&1)) for q in range(7)];xx=[np.sum(state*state[:,ix^(1<<q)],axis=1) for q in range(8)]
 return np.stack(z+zz+xx,axis=1)
def gelu(x):return .5*x*(1+erf(x/np.sqrt(2)))
class Ranker:
 def __init__(self,mode,seed):
  self.mode=mode;self.seed=seed;self.path=R/f'benchmarks/data/stem-cost-canonical-checkpoints/stem-cost-{mode}-{seed}.npz'
  with np.load(self.path,allow_pickle=False) as a:self.w={k:np.ascontiguousarray(a[k],np.float32) for k in a.files}
  w=self.w;self.n=w['body.0.weight'].shape[1];assert self.n==59
  assert sha(LIB)==LIB_SHA
  self.lib=C.CDLL(str(LIB));self.lib.proof_rank_abi.restype=C.c_uint;assert self.lib.proof_rank_abi()==1
  P0=C.c_void_p;self.fn=self.lib.proof_rank_forward;self.fn.argtypes=[C.c_size_t,C.c_int]+[P0]*9+[C.c_size_t]+[P0]*3+[C.c_float,P0];self.fn.restype=C.c_int
  if mode=='hybrid':
   self.theta=w['quantum.theta'];keys,coef,eliminated=compile_readout(self.theta);v=coef@w['head.weight'].ravel().astype(float);poly=[(x,z,q) for (x,z),q in zip(keys,v) if q!=0];self.terms=len(poly);self.mx=np.array([p[0] for p in poly],np.uint16);self.mz=np.array([p[1] for p in poly],np.uint16);self.coeff=np.array([p[2] for p in poly],np.float64);self.readout=FrozenReadout(self.theta)
  else:self.terms=0;self.mx=self.mz=self.coeff=None
 def __call__(self,x):
  w=self.w;x=np.ascontiguousarray(x,dtype=np.float32);assert x.shape[1]==self.n;out=np.empty(len(x),np.float32)
  ptr=lambda a:a.ctypes.data if a is not None else None
  a=[x,w['body.0.weight'],w['body.0.bias'],w['body.2.weight'],w['body.2.bias'],w.get('quantum.theta'),self.mx,self.mz,self.coeff]
  b=[w.get('quantum.0.weight'),w.get('quantum.0.bias'),w['head.weight']]
  if self.fn(len(x),self.n,*map(ptr,a),self.terms,*map(ptr,b),float(w['head.bias'][0]),ptr(out)):raise RuntimeError('native rank error')
  return out
 def dense(self,features):
  w=self.w;u=np.tanh(gelu(features@w['body.0.weight'].T+w['body.0.bias'])@w['body.2.weight'].T+w['body.2.bias'])
  q=dense_readout(u,self.theta) if self.mode=='hybrid' else gelu(u@w['quantum.0.weight'].T+w['quantum.0.bias'])
  return (q@w['head.weight'].T+w['head.bias']).ravel()
