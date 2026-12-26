"""Equal evaluation budget coarse-to-fine search on benign analytic design surfaces."""
import numpy as np

def run(seeds=32,budget=128):
    if budget!=128:raise ValueError("fixed experiment budget")
    grid=np.linspace(-1,1,65);out=[]
    for seed in range(seeds):
        r=np.random.default_rng(seed+2026);center=r.uniform(-.75,.75,2);M=r.normal(size=(2,2));A=M.T@M+.25*np.eye(2)
        def f(x):d=x-center;return float(d@A@d)
        # 64 coarse probes, then 64 local candidates; cap exactly equal.
        c=np.linspace(-1,1,8);coarse=[(a,b) for a in c for b in c]
        v=min(coarse,key=f);local=[]
        h=2/7
        for a in np.linspace(-h,h,8):
            for b in np.linspace(-h,h,8):local.append(np.clip(np.array(v)+[a,b],-1,1))
        hierarchical=min(f(x) for x in coarse+local)
        random_best=min(f(x) for x in r.uniform(-1,1,(budget,2)))
        # Strong fixed-grid baseline with the same 128 evaluations.
        fixed=min(f((a,b)) for a in np.linspace(-1,1,16) for b in np.linspace(-1,1,8))
        out.append((hierarchical,random_best,fixed))
    return {"scope":"synthetic smooth positive-definite surfaces only","seeds":seeds,"evaluations_per_arm":budget,
            "mean_best":dict(zip(("hierarchical","random","fixed_grid"),map(float,np.mean(out,axis=0)))),
            "wins_vs_random":int(sum(a<b for a,b,c in out)),"wins_vs_grid":int(sum(a<c for a,b,c in out))}
