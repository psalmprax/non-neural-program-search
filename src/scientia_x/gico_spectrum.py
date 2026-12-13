"""Composable exact flattening-rank knowledge, not the full tensor spectrum.

Each cut rank is additive under sitewise direct sum, multiplicative under
sitewise tensor product, and monotone under local linear maps. The profile
of a symbolic expression is valid only for its declared composition of
verified leaves. It makes no claim that an external tensor has that form.
"""
from dataclasses import dataclass
import json
from pathlib import Path
from itertools import combinations
from fractions import Fraction
from time import process_time_ns
from . import gico as g

MAX_ENTRIES=16
MAX_ARCHIVE=1_048_576


@dataclass(frozen=True)
class Entry:
    shape: tuple
    values: tuple
    ranks: tuple

    @property
    def key(self):
        return g._digest([self.shape,self.values])


def _entry(shape,values):
    s,v=g._tensor(shape,values)
    return Entry(s,v,tuple(g.rank(s,v,c) for c in g.cuts(len(s))))


@dataclass(frozen=True)
class SpectrumMemory:
    """Immutable verified leaves; loading rechecks every exact rank.

    Use add/load with trusted local inputs, not an arbitrary constructor.
    The pin is a separately retained integrity digest, not a signature.
    """
    entries: tuple=()

    def add(self,shape,values):
        entry=_entry(shape,values)
        if any(e.key==entry.key for e in self.entries):
            return self,entry.key
        if len(self.entries)>=MAX_ENTRIES or sum(len(e.values) for e in self.entries)+len(entry.values)>16384:
            raise ValueError("spectrum memory cap")
        return SpectrumMemory(self.entries+(entry,)),entry.key

    def save(self,path):
        data=dict(schema=1,entries=[dict(shape=list(e.shape),values=list(e.values),
                                       ranks=list(e.ranks),key=e.key) for e in self.entries])
        raw=json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False)
        if len(raw.encode())>MAX_ARCHIVE:
            raise ValueError("archive cap")
        Path(path).write_text(raw,encoding="utf-8")
        return g._digest(data)

    def profile(self,expression):
        by_key={e.key:e for e in self.entries}
        nodes=0
        def visit(expr,depth):
            nonlocal nodes
            nodes+=1
            if nodes>128 or depth>16:
                raise ValueError("composition cap")
            if type(expr) is str and expr in by_key:
                e=by_key[expr]
                return len(e.shape),e.ranks
            if type(expr) not in (tuple,list) or len(expr)!=3:
                raise ValueError("invalid tensor expression")
            op,a,b=expr
            n,p=visit(a,depth+1)
            if op=="power":
                k=g._int(b,1,128)
                if any(r>1 and (r.bit_length()-1)*k>4096 for r in p):
                    raise ValueError("power arithmetic cap")
                values=tuple(r**k for r in p)
            elif op in ("tensor","sum"):
                m,q=visit(b,depth+1)
                if n!=m:
                    raise ValueError("site mismatch")
                values=tuple(x*y if op=="tensor" else x+y for x,y in zip(p,q))
            else:
                raise ValueError("unknown composition")
            if any(r.bit_length()>4096 for r in values):
                raise ValueError("profile arithmetic cap")
            return n,values
        n,r=visit(expression,0)
        return tuple((c,v) for c,v in zip(g.cuts(n),r))

    def compare(self,source,target):
        a,b=self.profile(source),self.profile(target)
        if tuple(c for c,_ in a)!=tuple(c for c,_ in b):
            raise ValueError("site mismatch")
        ranks=[[list(c),r,s] for (c,r),(_,s) in zip(a,b)]
        return dict(schema=1,source=g._digest(source),target=g._digest(target),ranks=ranks,
                    status="OBSTRUCTED" if any(r<s for _,r,s in ranks) else "NOT_RULED_OUT")

    def verify(self,source,target,report,pin):
        try:
            return g._digest(report)==pin and report==self.compare(source,target)
        except (ValueError,TypeError,KeyError,OverflowError):
            return False


def load(path,pin):
    with Path(path).open("rb") as stream:
        raw=stream.read(MAX_ARCHIVE+1)
    if len(raw)>MAX_ARCHIVE:
        raise ValueError("archive cap")
    data=json.loads(raw)
    if g._digest(data)!=pin or set(data)!={"schema","entries"} or data["schema"]!=1:
        raise ValueError("unpinned or invalid archive")
    rows=data["entries"]
    if type(rows) is not list or len(rows)>MAX_ENTRIES:
        raise ValueError("entry cap")
    memory=SpectrumMemory()
    for row in rows:
        memory,key=memory.add(row["shape"],row["values"])
        e=memory.entries[-1]
        if (set(row)!={"shape","values","ranks","key"} or key!=row["key"]
                or list(e.ranks)!=row["ranks"]):
            raise ValueError("rank replay mismatch")
    if len(memory.entries)!=len(rows):
        raise ValueError("duplicate entries")
    return memory


def synthesize_label_network(points,*,max_arity=3,allowed=None):
    """Bounded geometric proposal: merge disconnected label components.

    Generate candidate hyperedges from site subsets or accept a declared
    candidate set. Select least outward upper price per component merge.
    For pairs this is Kruskal; for hyperedges it is only a heuristic.
    Check a constructive equality-map witness at the end.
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
            raise ValueError("arity limit")
    prices={e:g.price([pts[i] for i in e],1)[1] for e in es}
    components=[{i} for i in range(n)]
    chosen=[]
    work=0
    while len(components)>1:
        candidates=[]
        for e in es:
            groups=[i for i,c in enumerate(components) if c.intersection(e)]
            work+=1
            if len(groups)>1:
                candidates.append((Fraction(prices[e],len(groups)-1),-len(groups),e,groups))
        if not candidates:
            return dict(status="NO_WITNESS",work=work,edges=[],upper_price=None,
                        cpu_ns=process_time_ns()-start)
        _,_,edge,groups=min(candidates)
        merged=set().union(*(components[i] for i in groups))
        components=[c for i,c in enumerate(components) if i not in groups]+[merged]
        chosen.append(edge)
    if g.equality_witness(n,chosen,[1]*len(chosen))!=g.shared_label(n)[1]:
        raise AssertionError("invalid constructive witness")
    return dict(status="VALIDATED",work=work,edges=[list(e) for e in chosen],
                upper_price=sum(prices[e] for e in chosen),cpu_ns=process_time_ns()-start)
