"""Matched finite network search; includes an exact special-case MST baseline."""
from itertools import combinations
import json
from random import Random
from time import process_time_ns
from scientia_x import gico as g
from scientia_x.gico_lean import verify_dual
from scientia_x.gico_spectrum import SpectrumMemory, synthesize_label_network
from scientia_x.gico_search import optimize_label_network, search_restriction


def mst(points,edges):
    """Kruskal minimizes summed upper prices for pair-only binary GHZ."""
    start=process_time_ns()
    components=[{i} for i in range(len(points))]
    bits=[0]*len(edges)
    costs=[g.price([points[i] for i in e],1)[1] for e in edges]
    for k in sorted(range(len(edges)),key=lambda i:(costs[i],i)):
        i,j=edges[k]
        a=next(c for c in components if i in c)
        b=next(c for c in components if j in c)
        if a!=b:
            components.remove(a)
            components.remove(b)
            components.append(a|b)
            bits[k]=1
    if len(components)!=1:
        raise RuntimeError("disconnected baseline")
    if g.equality_witness(len(points),edges,bits)!=g.shared_label(len(points))[1]:
        raise RuntimeError("invalid MST witness")
    return dict(upper_price=sum(b*c for b,c in zip(bits,costs)),cpu_ns=process_time_ns()-start)


def run():
    rng=Random(89237)
    rows=[]
    for trial in range(8):
        pts=[(0,0),(3,0),(0,4),(rng.randrange(1,8),rng.randrange(1,8))]
        pairs=list(combinations(range(4),2))
        edges=pairs+([(0,1,2),(0,2,3)] if trial%2 else [])
        cold=g.search_shared_label(pts,edges,prune=False)
        guarded=g.search_shared_label(pts,edges)
        assert cold["upper_price"]==guarded["upper_price"]
        s,v=g.shared_label(4)
        assert g.equality_witness(4,edges,guarded["bits"])==v
        cert=g.lower_bound(pts,edges,s,v)
        assert cert["bound"]<=guarded["upper_price"]
        assert g.verify_bound(pts,edges,s,v,cert,g._digest(cert))
        baseline=mst(pts,pairs)
        if not trial%2:
            assert baseline["upper_price"]==guarded["upper_price"]
        else:
            assert guarded["upper_price"]<=baseline["upper_price"]
        proposed=synthesize_label_network(pts,allowed=edges)
        assert proposed['status']=='VALIDATED' and proposed['upper_price']>=guarded['upper_price']
        optimal=optimize_label_network(pts,allowed=edges)
        assert optimal['upper_price']==guarded['upper_price']
        rows.append(dict(optimal=optimal,proposed=proposed,trial=trial,hyperedges=bool(trial%2),cold=cold,guarded=guarded,
                         mst=baseline,dual=cert["bound"]))
    pts=[(0,0),(4,0),(0,3)]
    es=[(0,1),(0,2),(1,2),(0,1,2)]
    s,v=g.shared_label(3)
    c=g.lower_bound(pts,es,s,v)
    lean=verify_dual(pts,es,s,v,c,g._digest(c))
    memory,key=SpectrumMemory().add(s,v)
    power=memory.compare(("power",key,63),("power",key,64))
    assert power["status"]=="OBSTRUCTED"
    assert memory.verify(("power",key,63),("power",key,64),power,g._digest(power))
    # Matched finite local-map searches on non-GHZ tensors, including a
    # rank-obstructed case and a rank-compatible but grammar-impossible case.
    ident=((1,0),(0,1))
    swap=((0,1),(1,0))
    project=((1,0),(0,0))
    shear=((1,1),(0,1))
    maps=[(project,ident,swap,shear)]*3
    restrictions=[]
    for i in range(10):
        source=tuple(rng.randrange(-3,4) for _ in range(8))
        _,target=g.restrict(s,source,(shear,swap,shear))
        a=search_restriction(s,source,s,target,maps,prune=False)
        b=search_restriction(s,source,s,target,maps)
        assert a["status"]==b["status"]=="VALIDATED"
        restrictions.append(dict(kind="constructed",cold=a,guarded=b))
    for label,source,target in (("rank_obstruction",(1,0,0,0,0,0,0,0),v),
                               ("outside_grammar",v,tuple(20*x for x in v))):
        a=search_restriction(s,source,s,target,maps,prune=False)
        b=search_restriction(s,source,s,target,maps)
        assert a["status"]=="NO_WITNESS_IN_GRAMMAR"
        assert b["status"] in ("OBSTRUCTED","NO_WITNESS_IN_GRAMMAR")
        restrictions.append(dict(kind=label,cold=a,guarded=b))
    return dict(restrictions=restrictions,power_obstruction=power,cases=rows,lean=lean,scope="finite binary shared-label networks; no general tensor spectrum",
                cold_checks=sum(r["cold"]["witness_checks"] for r in rows),
                guarded_checks=sum(r["guarded"]["witness_checks"] for r in rows))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
