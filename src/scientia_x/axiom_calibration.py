"""Bounded calibration of a zero-mean Gaussian residual model on reference data."""
import math
import hashlib
import json
from dataclasses import dataclass

@dataclass(frozen=True)
class Calibration:
    sigmas: tuple[float,...]
    weights: tuple[float,...]
    digest: str
    count: int

def calibrate(residuals, sigmas, *, source):
    """Discrete uniform prior on supplied sigma grid; independent residuals assumed."""
    r=tuple(residuals)
    s=tuple(sigmas)
    if not isinstance(source,str) or not source.strip():
        raise ValueError("reference source required")
    if not 2<=len(r)<=10000 or not 2<=len(s)<=256:
        raise ValueError("calibration size outside bounds")
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>1e12 for v in r):
        raise ValueError("invalid residual")
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not 1e-6<=v<=1e12 for v in s) or len(set(s))!=len(s):
        raise ValueError("invalid sigma grid")
    ss=math.fsum(v*v for v in r)
    logs=[-len(r)*math.log(v)-ss/(2*v*v) for v in s]
    m=max(logs)
    w=[math.exp(v-m) for v in logs]
    total=math.fsum(w)
    digest=hashlib.sha256(json.dumps({"source":source,"residuals":r,"sigmas":s},sort_keys=True,allow_nan=False).encode()).hexdigest()
    return Calibration(s,tuple(v/total for v in w),digest,len(r))
