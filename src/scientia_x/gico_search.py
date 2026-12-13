"""Finite constructive solvers and stronger model-specific comparators.

No general tensor restriction feasibility algorithm is claimed.
"""
from itertools import combinations
from time import process_time_ns
from . import gico as g


def optimize_label_network(points,*,allowed=None,max_arity=3):
    """Exact dynamic program on connected-component partitions.

    Nonnegative edge prices imply an optimum has an ordering of edges
    that strictly merges components until connected. This enumerates all
    such state transitions, then checks the equality-map witness.
    Optimizes rounded upper prices, not exact irrational costs.
    """
    start=process_time_ns()
    pts=g._points(points)
    n=g._int(len(pts),2,6)
    max_arity=min(n,g._int(max_arity,2,3))
    if allowed is None:
        es=tuple(e for k in range(2,max_arity+1) for e in combinations(range(n),k))
    else:
        es=g._edges(allowed,n)
        if any(len(e)>max_arity for e in es):
            raise ValueError("arity cap")
    costs=[g.price([pts[i] for i in e],1)[1] for e in es]
    masks=[sum(1<<i for i in e) for e in es]
    initial=tuple(1<<i for i in range(n))
    table={initial:(0,())}
    transitions=0
    for count in range(n,1,-1):
        for state,(cost,chosen) in list(table.items()):
            if len(state)!=count:
                continue
            for i,mask in enumerate(masks):
                transitions+=1
                touched=[c for c in state if c&mask]
                if len(touched)<2:
                    continue
                joined=sum(touched)  # components are disjoint bitsets
                nxt=tuple(sorted([c for c in state if not c&mask]+[joined]))
                candidate=(cost+costs[i],chosen+(i,))
                if nxt not in table or candidate<table[nxt]:
                    table[nxt]=candidate
    goal=((1<<n)-1,)
    if goal not in table:
        return dict(status="NO_WITNESS",states=len(table),transitions=transitions,
                    upper_price=None,cpu_ns=process_time_ns()-start)
    cost,indices=table[goal]
    selected=[es[i] for i in indices]
    if g.equality_witness(n,selected,[1]*len(selected))!=g.shared_label(n)[1]:
        raise AssertionError("invalid partition witness")
    return dict(status="VALIDATED",states=len(table),transitions=transitions,
                edges=[list(e) for e in selected],upper_price=cost,
                cpu_ns=process_time_ns()-start)


def _identity(d):
    return tuple(tuple(int(i==j) for j in range(d)) for i in range(d))


def _choices(source,target,allowed):
    axes=g._bounded(allowed,len(source),"axis cap")
    if len(axes)!=len(source):
        raise ValueError("one finite map set per site")
    result=[]
    for a,b,options in zip(source,target,axes):
        maps=[]
        for matrix in g._bounded(options,16,"map choice cap"):
            m=tuple(tuple(g._int(x,-2**16,2**16) for x in g._bounded(row,a,"map width"))
                    for row in g._bounded(matrix,b,"map height"))
            if len(m)!=b or any(len(row)!=a for row in m):
                raise ValueError("map shape mismatch")
            maps.append(m)
        if not maps or len(set(maps))!=len(maps):
            raise ValueError("nonempty distinct map choices")
        result.append(tuple(maps))
    return tuple(result)


def search_restriction(source_shape,source,target_shape,target,allowed,*,prune=True,max_work=100_000):
    """Search only the supplied finite integer-map grammar, with exact witnesses.

    Work counts axis contractions; rank work is separately counted. Hitting
    either an arithmetic limit or a search limit never implies impossibility.
    A passed cut test is not a constructive result.
    """
    start=process_time_ns()
    a,x=g._tensor(source_shape,source)
    b,y=g._tensor(target_shape,target)
    if len(a)!=len(b):
        raise ValueError("site mismatch")
    options=_choices(a,b,allowed)
    cap=g._int(max_work,1,100_000)
    cs=g.cuts(len(a))
    contractions=rank_checks=pruned=leaves=0
    found=None

    def result(status):
        return dict(status=status,contractions=contractions,rank_checks=rank_checks,
                    pruned=pruned,leaves=leaves,
                    maps=[[list(row) for row in m] for m in found] if found else None,
                    cpu_ns=process_time_ns()-start)

    class Limit(Exception):
        pass

    def ruled_out(s,v):
        nonlocal rank_checks
        for c,d in zip(cs,required):
            rank_checks+=1
            if g.rank(s,v,c)<d:
                return True
        return False

    def visit(s,v,maps):
        nonlocal contractions,pruned,leaves,found
        i=len(maps)
        if i==len(a):
            leaves+=1
            if s==b and v==y:
                found=maps
                return True
            return False
        for m in options[i]:
            if contractions==cap:
                raise Limit
            contractions+=1
            local=[_identity(d) for d in s]
            local[i]=m
            ns,nv=g.restrict(s,v,local)
            if prune and i+1<len(a) and ruled_out(ns,nv):
                pruned+=1
                continue
            if visit(ns,nv,maps+(m,)):
                return True
        return False

    try:
        required=tuple(g.rank(b,y,c) for c in cs) if prune else ()
        rank_checks+=len(required)
        if prune and ruled_out(a,x):
            return result("OBSTRUCTED")
        if visit(a,x,()):
            if g.restrict(a,x,found)!=(b,y):
                raise AssertionError("independent witness contraction failed")
            return result("VALIDATED")
        return result("NO_WITNESS_IN_GRAMMAR")
    except Limit:
        return result("UNRESOLVED_BUDGET")
    except ValueError:
        # Valid input may create an intermediate outside the bounded arithmetic
        # model. Do not silently drop such a branch and certify exhaustion.
        return result("RESOURCE_LIMIT")
