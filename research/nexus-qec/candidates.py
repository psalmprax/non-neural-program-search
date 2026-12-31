"""Experimental R6 two-lane candidate generation. No holdout data or admission logic."""
from lattice import Geometry

SHOTS = 16000
def cfg(w,h,s):return dict(kind='twisted_periodic',w=w,h=h,s=s,rounds=8,shots=SHOTS)
def baseline_config():return dict(kind='planar_pair',d=5,rounds=8,shots=SHOTS)
def generate(round_index,incumbent_config):
 if incumbent_config is None:return [baseline_config()]
 if incumbent_config['kind']=='planar_pair':
  d=incumbent_config['d'];a=[cfg(d*d+1,1,d)if d%2 else cfg(d,d,0)]
  if d==5:a+= [cfg(6,5,1),cfg(6,6,0)]
  return a[:2] if round_index==0 else a[2:] if round_index==1 else []
 d=min(Geometry(*(incumbent_config[k]for k in ('w','h','s'))).distance)
 if d==6:opts=[cfg(6,6,2),cfg(18,2,6),cfg(6,6,4),cfg(18,2,12)]
 elif d==8:opts=[cfg(8,8,2),cfg(8,8,4),cfg(16,4,8),cfg(32,2,8)]
 elif d%2:opts=[cfg(d*d+1,1,d),cfg(d*d+1,1,d*d+1-d)]
 else:opts=[cfg(d,d,0)]
 return [x for x in opts if x!=incumbent_config][2*max(0,round_index):2*max(0,round_index)+2]
