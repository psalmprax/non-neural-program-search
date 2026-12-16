"""Second predeclared high-reuse screening-heavy profile. Same route gate."""
from collections import defaultdict
from fractions import Fraction as F
from random import Random
import json
import sympy as S
import bench_sci_opaque_ridge as core
import bench_sci_measured_gate as gate_module

SEED=2026121661
# Different random parameters and mix from pilot 1; still development-only.
COUNTS=(('ridge',8),('outside-slope',12),('perturbed',16),('ghost',4),('degree-two',4))
def worlds():
    rng=Random(SEED)
    for family,n in COUNTS:
      for k in range(n):
        a,b=F(rng.choice((-3,-2,-1,1,2,3))),F(rng.randrange(-2,3))
        s,t=F(rng.choice(core.DOMAIN)),F(rng.choice(core.DOMAIN))
        q=tuple(rng.randrange(-3,4) for _ in range(5))
        if family=='outside-slope':s=F(rng.choice((-7,-6,-5,5,6,7)))
        poly=core.polynomial((a,b,t,s),q)
        if family=='perturbed':
            poly+=S.Poly((core.X**2-core.X)*core.Y if k%2 else core.X*core.Y**2,
                         core.X,core.Y,domain='QQ')
        elif family=='ghost':
            poly+=S.Poly(core.X*(core.X-1)*core.Y*(core.Y-1)/4,core.X,core.Y,domain='QQ')
        elif family=='degree-two':
            poly=S.Poly((b or 1)*(core.X+s*core.Y+t)**2+q[0],core.X,core.Y,domain='QQ')
        yield family,poly,(a,b,t,s) if family=='ridge' else None

if __name__=='__main__':
    core.worlds=worlds
    core.SEED=SEED
    gate_module.HORIZON=1000
    gate_module.main()
