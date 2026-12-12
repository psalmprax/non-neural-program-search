"""Stronger conventional controls for ODE-X 004; no promotion authority."""
from itertools import combinations
from .axiom_obstruction import Work, Exhausted
from .axiom_quotient import (DIRECTIONS,CAP,DIM,validate,source_id,canonical,cross,
                              candidates,projected_fit,acquire,digest)

ARMS=("obstruction","joint_pruned","collision_consensus")

def acquire_control(sources,method):
    if method=="obstruction":
        return acquire(sources,method)
    src=tuple(validate(r) for r in sources)
    if method not in ARMS or not 1<=len(src)<=16 or len({source_id(r) for r in src})!=len(src):
        raise ValueError("invalid source library")
    work=Work(CAP)
    events=[]
    remaining=set(DIRECTIONS)
    selected=None
    status="UNRESOLVED"
    try:
        if method=="joint_pruned":
            for rows in src:
                # A rejected direction can never become consistent on an
                # additional independent source, even with separate coefficients.
                found=candidates(rows,work,tuple(sorted(remaining)))
                remaining={a for a,_,_ in found}
                events.append(dict(source_sha256=source_id(rows),
                                   ordered_sha256=digest(rows),
                                   remaining=[list(a) for a in sorted(remaining)]))
        else:
            # Standard exact consensus: propose nullspaces of collision pairs,
            # then validate globally. No assumption that every equality is a
            # true symmetry, and no repeated-witness requirement.
            directions=set()
            for rows in src:
                local=set()
                for i,j in combinations(range(len(rows)),2):
                    x,y=rows[i]
                    z,w=rows[j]
                    work.charge("row_checks",DIM)
                    if y==w:
                        d=canonical(tuple(a-b for a,b in zip(x,z)))
                        if d is not None:
                            local.add(d)
                directions.update(local)
                events.append(dict(source_sha256=source_id(rows),
                                   ordered_sha256=digest(rows),
                                   collisions=[list(d) for d in sorted(local)]))
            proposed=set()
            for a,b in combinations(sorted(directions),2):
                work.charge("candidate_visits")
                v=canonical(cross(a,b))
                if v in DIRECTIONS:
                    proposed.add(v)
            remaining=set()
            for a in sorted(proposed):
                work.charge("candidate_visits")
                if all(projected_fit(rows,a,work)[0]=="CONSISTENT" for rows in src):
                    remaining.add(a)
        if len(remaining)==1:
            a=next(iter(remaining))
            if all(projected_fit(rows,a,work)[0]=="CONSISTENT" for rows in src):
                selected=a
                status="SOURCE_CONSISTENT"
    except Exhausted:
        selected=None
        status="UNRESOLVED_BUDGET"
    body=dict(version=1,method=method,status=status,events=events,
              selected=list(selected) if selected is not None else None,work=vars(work))
    return dict(body,sha256=digest(body))

def replay_control(memory,sources):
    if acquire_control(sources,memory["method"])!=memory:
        raise ValueError("control memory replay mismatch")
    return tuple(memory["selected"]) if memory["selected"] is not None else None
