"""013: bounded error-correcting structural acquisition.

All five permitted entries measured exactly before probe planning. Each
kernel call costs four units; repeat calls permitted. At most one probe
response can be corrupted. Uniform latent fault-position weighting is a
decision prior only. No scientific verdict authority.
"""
from itertools import combinations_with_replacement, combinations
from functools import lru_cache
from .axiom_kernel_evidence import (catalog, universe, response, consensus,
    independent_response, independent_catalog, digest)
from .axiom_active_envelope import checked, independent_rank

ARMS=("no_repeat","triple","fixed_exact","greedy","adaptive_exact")
CAP=100000
SLOTS=(3,6)

def prepare(source,entries,targets,values):
    source,entries,targets=checked(source,entries,targets)
    if len(entries)!=5 or len(values)!=5 or any(type(v) is not int or v not in (0,1) for v in values):
        raise ValueError("five exact entry measurements required")
    qs=tuple(q[1] for q in catalog(source,entries,targets) if q[0]=="kernel")
    ms=tuple(m for m in universe(source) if all(m>>i&1==v for i,v in zip(entries,values)))
    return ms,qs

def distance_bounds(ms,qs,targets,m):
    if m not in ms:
        raise ValueError("reference outside version space")
    return [min((sum(response(m,("kernel",q))!=response(n,("kernel",q)) for q in qs)
                 for n in ms if (m>>i&1)!=(n>>i&1)),default=len(qs)+1) for i in targets]

class Exhausted(Exception):
    pass

class Planner:
    def __init__(self,ms,qs,targets,slots,cap):
        self.ms,self.qs,self.targets,self.slots,self.cap=ms,qs,targets,slots,cap
        self.work=0
        self.table={(m,q):response(m,("kernel",q)) for m in ms for q in qs}
        # Uniform over complete matrices and fault locations, including no
        # fault (-1). Locations beyond early stop have no observable effect.
        self.initial=tuple((m,f) for m in ms for f in range(-1,slots))
        self.memo={}
    def charge(self):
        if self.work>=self.cap:
            raise Exhausted
        self.work+=1
    def prediction(self,state):
        return consensus(tuple(sorted({m for m,f in state})),self.targets)
    def coverage(self,state):
        return sum(v is not None for v in self.prediction(state))
    def split(self,state,q,depth):
        self.charge()
        return tuple(tuple((m,f) for m,f in state if self.table[m,q]^(f==depth)==r) for r in (0,1))
    def fixed_score(self,schedule):
        groups={}
        for m,f in self.initial:
            self.charge()
            sig=tuple(self.table[m,q]^(f==i) for i,q in enumerate(schedule))
            groups.setdefault(sig,[]).append((m,f))
        return (sum(len(s)*self.coverage(s) for s in groups.values()),-len(schedule)*len(self.initial))
    def fixed(self,arm):
        best=(self.fixed_score(()),())
        for n in range(1,self.slots+1):
            if arm=="triple":
                if n%3:
                    continue
                schedules=(tuple(q for q in s for _ in range(3)) for s in combinations_with_replacement(self.qs,n//3))
            elif arm=="no_repeat":
                schedules=combinations(self.qs,n)
            else:
                schedules=combinations_with_replacement(self.qs,n)
            for s in schedules:
                score=self.fixed_score(s)
                if score>best[0]:
                    best=score,s
        return best
    def exact(self,state,depth):
        key=(state,depth)
        if key in self.memo:
            return self.memo[key]
        self.charge()
        n=len(state)
        cov=self.coverage(state)
        best=((cov*n,0),None)
        if depth<self.slots and cov<len(self.targets):
            for q in self.qs:
                parts=self.split(state,q,depth)
                if not all(parts):
                    continue
                scores=[self.exact(p,depth+1)[0] for p in parts]
                score=(sum(v[0] for v in scores),sum(v[1] for v in scores)-n)
                if score>best[0]:
                    best=score,q
        self.memo[key]=best
        return best
    def ambiguity(self,state):
        # Number of disagreeing model pairs weighted by how many reserved
        # bits differ. Count each distinct matrix once, not each fault label.
        ms=sorted({m for m,f in state})
        return sum(sum((a>>i&1)!=(b>>i&1) for i in self.targets)
                   for a,b in combinations(ms,2))
    def greedy(self,state,depth):
        best=None
        action=None
        for q in self.qs:
            parts=self.split(state,q,depth)
            if not all(parts):
                continue
            score=(sum(len(p)*self.coverage(p) for p in parts),
                   -sum(len(p)*self.ambiguity(p) for p in parts))
            if best is None or score>best:
                best,action=score,q
        return action

def acquire(source,entries,targets,values,measure,arm,slots,cap=CAP):
    if arm not in ARMS or type(slots) is not int or slots not in SLOTS or type(cap) is not int or not 1<=cap<=CAP:
        raise ValueError("invalid planning contract")
    ms,qs=prepare(source,entries,targets,values)
    p=Planner(ms,qs,targets,slots,cap)
    state=p.initial
    trace=[]
    schedule=None
    status="COMPLETE_BOUNDED"
    try:
        if arm in ("no_repeat","triple","fixed_exact"):
            _,schedule=p.fixed(arm)
        for depth in range(slots):
            if not state:
                break
            if schedule is not None:
                if depth>=len(schedule):
                    break
                q=schedule[depth]
            else:
                if p.coverage(state)==len(targets):
                    break
                q=p.exact(state,depth)[1] if arm=="adaptive_exact" else p.greedy(state,depth)
                if q is None:
                    break
            if q not in qs:
                raise ValueError("unapproved probe")
            r=measure(q)
            if type(r) is not int or r not in (0,1):
                raise ValueError("invalid probe response")
            # Execution transition is uncharged by the planner; CPU limits
            # cover both. Record the measurement before any further planning.
            state=tuple((m,f) for m,f in state if p.table[m,q]^(f==depth)==r)
            trace.append(dict(query=q,value=r,survivors=len({m for m,f in state})))
        if not state:
            status="NO_MODEL"
    except Exhausted:
        status="UNRESOLVED_PLANNER"
    surviving=tuple(sorted({m for m,f in state}))
    body=dict(arm=arm,slots=slots,cap=cap,work=p.work,status=status,
        scope="all_binary_4x4_at_most_one_kernel_flip_exact_entries",
        source_sha256=digest([source,entries,targets,values]),
        catalog=list(qs),schedule=list(schedule) if schedule is not None else None,
        entry_values=list(values),trace=trace,spent=5+4*len(trace),
        survivors=len(surviving),
        upper_rank=max(map(independent_rank,surviving)) if surviving and status=="COMPLETE_BOUNDED" else None,
        prediction=consensus(surviving,targets) if status=="COMPLETE_BOUNDED" else None)
    return dict(body,sha256=digest(body))

def audit(source,entries,targets,values,report,evaluation):
    source,entries,targets=checked(source,entries,targets)
    if len(entries)!=5 or len(values)!=5 or any(type(v) is not int or v not in (0,1) for v in values):
        raise ValueError("invalid entries")
    if report["sha256"]!=digest({k:v for k,v in report.items() if k!="sha256"}) or report["source_sha256"]!=digest([source,entries,targets,values]):
        raise ValueError("report binding")
    if report["scope"]!="all_binary_4x4_at_most_one_kernel_flip_exact_entries" or report["arm"] not in ARMS or report["slots"] not in SLOTS or type(report["cap"]) is not int or not 1<=report["cap"]<=CAP or type(report["work"]) is not int or not 0<=report["work"]<=report["cap"]:
        raise ValueError("invalid contract")
    ms=[m for m in range(65536) if all(m>>i&1==v for i,v in source)]
    qs=[v for k,v in independent_catalog(ms,entries,targets) if k=="kernel"]
    if qs!=report["catalog"] or list(values)!=report["entry_values"]:
        raise ValueError("catalog binding")
    ms=[m for m in ms if all(m>>i&1==v for i,v in zip(entries,values))]
    evidence=[]
    schedule=report["schedule"]
    arm=report["arm"]
    if schedule is not None:
        if arm not in ("no_repeat","triple","fixed_exact") or len(schedule)>report["slots"] or any(q not in qs for q in schedule):
            raise ValueError("invalid schedule")
        if arm=="no_repeat" and len(set(schedule))!=len(schedule):
            raise ValueError("repeat forbidden")
        if arm=="triple" and (len(schedule)%3 or any(len(set(schedule[i:i+3]))!=1 for i in range(0,len(schedule),3))):
            raise ValueError("invalid triple schedule")
    elif arm in ("no_repeat","triple","fixed_exact") and report["status"]!="UNRESOLVED_PLANNER":
        raise ValueError("missing fixed schedule")
    for e in report["trace"]:
        q,v=e["query"],e["value"]
        if q not in qs or type(v) is not int or v not in (0,1):
            raise ValueError("invalid probe")
        evidence.append((q,v))
        survivors=[m for m in ms if sum(independent_response(m,("kernel",k))!=r for k,r in evidence)<=1]
        if e["survivors"]!=len(survivors):
            raise ValueError("incorrect replay count")
    survivors=[m for m in ms if sum(independent_response(m,("kernel",k))!=r for k,r in evidence)<=1]
    if len(evidence)>report["slots"] or report["spent"]!=5+4*len(evidence) or report["survivors"]!=len(survivors) or (schedule is not None and [q for q,v in evidence]!=schedule[:len(evidence)]):
        raise ValueError("accounting mismatch")
    status=report["status"]
    if status=="COMPLETE_BOUNDED":
        pred=[next(iter(s)) if len(s)==1 else None for i in targets for s in ({m>>i&1 for m in survivors},)]
        if not survivors or report["prediction"]!=pred or report["upper_rank"]!=max(map(independent_rank,survivors)):
            raise ValueError("unsupported prediction")
    elif status not in ("NO_MODEL","UNRESOLVED_PLANNER") or report["prediction"] is not None or report["upper_rank"] is not None or status=="NO_MODEL" and survivors:
        raise ValueError("invalid abstention")
    if tuple(i for i,v in evaluation)!=targets or any(type(v) is not int or v not in (0,1) for i,v in evaluation):
        raise ValueError("evaluation contract")
    counts=dict(matches=0,mismatches=0,abstentions=0)
    for p,(_,v) in zip(report["prediction"] or [None]*len(targets),evaluation):
        counts["abstentions" if p is None else "matches" if p==v else "mismatches"]+=1
    return counts
