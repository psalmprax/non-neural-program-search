"""Bounded autonomous relation-graph discovery with controlled interventions.

Complete three-node deterministic binary acyclic structural model grammar.
No target graph, parent signatures or causal order supplied to the planner.
Advisory only: finite exact evidence is not a scientific promotion.
"""
from collections import Counter
from fractions import Fraction
from itertools import product, permutations, combinations
from math import log2
from .axiom_obstruction_transfer import digest

N=3
NODES=tuple(range(N))
WORLDS=tuple(product((0,1),repeat=N))
ARMS=("fixed","entropy","minimax","obstruction","exact_policy")
PLAN_CAP=100000
BUDGET=10
# Every query sets one or two channels. Costs are declared synthetic units.
ALL_QUERIES=tuple(tuple(zip(nodes,values)) for k in (1,2)
                  for nodes in combinations(NODES,k) for values in product((0,1),repeat=k))
HOLDOUT=(((1,1),(2,1)),((0,1),(2,1)))
QUERIES=tuple(q for q in ALL_QUERIES if q not in HOLDOUT)

def cost(q):
    return 1 if len(q)==1 else 3

def parents(node,table):
    # Table indexed by the two other channels, in ascending order.
    return tuple(j for j,bit in zip((k for k in NODES if k!=node),(2,1))
                 if any(((table>>i)&1)!=((table>>(i^bit))&1) for i in range(4)))

def value(node,table,world):
    a,b=(world[k] for k in NODES if k!=node)
    return (table>>(2*a+b))&1

def topology(model):
    pending=set(NODES)
    order=[]
    while pending:
        ready=[j for j in sorted(pending) if not (set(parents(j,model[j]))&pending)]
        if not ready:
            return None
        order.extend(ready)
        pending.difference_update(ready)
    return tuple(order)

def graph(model):
    return tuple(parents(j,model[j]) for j in NODES)

def models():
    return tuple(m for m in product(range(16),repeat=N) if topology(m) is not None)

def simulate(model,q=()):
    order=topology(model)
    if order is None:
        raise ValueError("cyclic model")
    forced=dict(q)
    world=[0]*N
    for j in order:
        world[j]=forced[j] if j in forced else value(j,model[j],world)
    return tuple(world)

def validate_world(world,q=()):
    world=tuple(world)
    if len(world)!=N or any(type(v) is not int or v not in (0,1) for v in world):
        raise ValueError("invalid binary measurement")
    if any(world[j]!=v for j,v in q):
        raise ValueError("intervention not honored")
    return world

class PlanExhausted(Exception):
    pass

class Archive:
    def __init__(self,passive,plan_cap=PLAN_CAP):
        passive=validate_world(passive)
        if type(plan_cap) is not int or not 1<=plan_cap<=PLAN_CAP:
            raise ValueError("invalid planner cap")
        self.models=tuple(m for m in models() if simulate(m)==passive)
        self.graphs=tuple(graph(m) for m in self.models)
        self.mask=(1<<len(self.models))-1
        self.partitions={}
        for q in QUERIES:
            bins={}
            for i,m in enumerate(self.models):
                w=simulate(m,q)
                bins[w]=bins.get(w,0)|(1<<i)
            self.partitions[q]=bins
        self.plan_cap=plan_cap
        self.plan_work=0
        self.memo={}

    def charge(self):
        if self.plan_work>=self.plan_cap:
            raise PlanExhausted
        self.plan_work+=1

    def split(self,mask,q):
        self.charge()
        return tuple(v&mask for v in self.partitions[q].values() if v&mask)

    def options(self,mask):
        for q in QUERIES:
            parts=self.split(mask,q)
            if len(parts)>1:
                yield q,parts

    def graph_pairs(self,mask):
        self.charge()
        counts=Counter(self.graphs[i] for i in range(len(self.models)) if mask&(1<<i))
        n=mask.bit_count()
        return (n*n-sum(v*v for v in counts.values()))//2

    def optimal(self,mask):
        # Exact worst-case synthetic intervention cost to resolve every
        # distinction accessible under this catalog; terminal classes can
        # still contain multiple models indistinguishable by allowed queries.
        if mask in self.memo:
            return self.memo[mask]
        self.charge()
        if mask.bit_count()<=1:
            return 0,None
        best=None
        for q,parts in self.options(mask):
            score=cost(q)+max(self.optimal(p)[0] for p in parts)
            candidate=(score,q)
            if best is None or candidate<best:
                best=candidate
        answer=best if best is not None else (0,None)
        self.memo[mask]=answer
        return answer

    def choose(self,mask,arm,remaining):
        if arm=="exact_policy":
            _,q=self.optimal(mask)
            # If the optimal worst-case plan is unaffordable, a cheaper
            # informative query is still useful. Recompute among affordable
            # first actions with the exact residual cost-to-go.
            if q is None or cost(q)<=remaining:
                return q
            affordable=[(cost(q)+max(self.optimal(p)[0] for p in parts),q)
                        for q,parts in self.options(mask) if cost(q)<=remaining]
            return min(affordable)[1] if affordable else None
        choices=[]
        n=mask.bit_count()
        g=self.graph_pairs(mask) if arm=="obstruction" else 0
        total_pairs=n*(n-1)//2
        for q,parts in self.options(mask):
            c=cost(q)
            if c>remaining:
                continue
            if arm=="fixed":
                return q
            sizes=[p.bit_count() for p in parts]
            if arm=="entropy":
                # Uniform finite prior; float only affects action selection.
                score=sum(-(k/n)*log2(k/n) for k in sizes)/c
                key=(-score,q)
            elif arm=="minimax":
                key=(-Fraction(n-max(sizes),c),q)
            else:
                worst_graph=max(self.graph_pairs(p) for p in parts) if g else 0
                worst_pair=max(k*(k-1)//2 for k in sizes)
                key=(-Fraction(g-worst_graph,c),-Fraction(total_pairs-worst_pair,c),q)
            choices.append((key,q))
        return min(choices)[1] if choices else None

def discover(passive,execute,arm,budget=BUDGET,plan_cap=PLAN_CAP):
    if arm not in ARMS or type(budget) is not int or not 0<=budget<=30:
        raise ValueError("invalid policy or budget")
    passive=validate_world(passive)
    archive=Archive(passive,plan_cap)
    mask=archive.mask
    trace=[]
    spent=0
    status=None
    previous=digest(dict(passive=passive,arm=arm,budget=budget))
    try:
        while mask.bit_count()>1:
            q=archive.choose(mask,arm,budget-spent)
            if q is None:
                # Distinguish no informative catalog query from cost exhaustion.
                status="UNRESOLVED_BUDGET" if any(len(p)>1 for p in (
                    tuple(v&mask for v in archive.partitions[q].values() if v&mask)
                    for q in QUERIES)) else "AMBIGUOUS"
                break
            if q not in QUERIES or cost(q)>budget-spent:
                raise RuntimeError("planner violated intervention boundary")
            w=validate_world(execute(q),q)
            spent+=cost(q)
            before=mask.bit_count()
            mask &= archive.partitions[q].get(w,0)
            event=dict(query=[list(p) for p in q],outcome=list(w),cost=cost(q),
                       before=before,after=mask.bit_count())
            h=digest([previous,event])
            trace.append(dict(previous=previous,event=event,sha256=h))
            previous=h
    except PlanExhausted:
        status="UNRESOLVED_PLANNER"
    survivors=[m for i,m in enumerate(archive.models) if mask&(1<<i)]
    if not survivors:
        status="NO_MODEL"
    elif len(survivors)==1:
        status="UNIQUE_BOUNDED"
    elif status is None:
        status="AMBIGUOUS"
    return dict(arm=arm,budget=budget,plan_cap=plan_cap,spent=spent,status=status,
                model=list(survivors[0]) if status=="UNIQUE_BOUNDED" else None,
                survivors=[list(m) for m in survivors],
                graph_count=len({graph(m) for m in survivors}),
                plan_work=archive.plan_work,trace=trace,trace_head=previous)

def independent_models():
    # Different enumeration: choose topological order then enumerate tables
    # whose values are invariant under coordinates not preceding each node.
    out=set()
    for order in permutations(NODES):
        choices=[]
        for i,j in enumerate(order):
            earlier=set(order[:i])
            other=[k for k in NODES if k!=j]
            allowed=[]
            for t in range(16):
                if all(((t>>v)&1)==((t>>(v^bit))&1)
                       for k,bit in zip(other,(2,1)) if k not in earlier for v in range(4)):
                    allowed.append(t)
            choices.append(allowed)
        for ts in product(*choices):
            m=[0]*N
            for j,t in zip(order,ts):
                m[j]=t
            out.add(tuple(m))
    return tuple(sorted(out))

def independent_predict(model,q=()):
    # Exhaustive fixed-point evaluation independent of topological executor.
    forced=dict(q)
    survivors=[]
    for w in WORLDS:
        if all(w[j]==v for j,v in q) and all(
            w[j]==((model[j]>>sum(v*b for v,b in zip((w[k] for k in NODES if k!=j),(2,1))))&1)
            for j in NODES if j not in forced):
            survivors.append(w)
    if len(survivors)!=1:
        raise ValueError("nonunique independent prediction")
    return survivors[0]

def audit(report,passive,evaluation):
    passive=validate_world(passive)
    evaluation=tuple((q,validate_world(w,q)) for q,w in evaluation)
    if tuple(q for q,_ in evaluation)!=HOLDOUT:
        raise ValueError("evaluation catalog mismatch")
    survivors=[m for m in independent_models() if independent_predict(m)==passive]
    previous=digest(dict(passive=passive,arm=report["arm"],budget=report["budget"]))
    spent=0
    used=set()
    for item in report["trace"]:
        e=item["event"]
        q=tuple(tuple(p) for p in e["query"])
        w=validate_world(e["outcome"],q)
        if q not in QUERIES or q in used or e["cost"]!=cost(q) or e["before"]!=len(survivors):
            raise ValueError("invalid intervention trace")
        used.add(q)
        spent+=cost(q)
        survivors=[m for m in survivors if independent_predict(m,q)==w]
        if e["after"]!=len(survivors) or item["previous"]!=previous or item["sha256"]!=digest([previous,e]):
            raise ValueError("trace replay mismatch")
        previous=item["sha256"]
    if spent!=report["spent"] or spent>report["budget"] or previous!=report["trace_head"] or [list(m) for m in survivors]!=report["survivors"]:
        raise ValueError("archive replay mismatch")
    if type(report["plan_work"]) is not int or not 0<=report["plan_work"]<=report["plan_cap"]:
        raise ValueError("invalid reported planner work")
    if report["graph_count"]!=len({graph(m) for m in survivors}):
        raise ValueError("graph count mismatch")
    if len(survivors)==1:
        if report["status"]!="UNIQUE_BOUNDED" or report["model"]!=list(survivors[0]):
            raise ValueError("invalid unique model")
        for q,w in evaluation:
            if q not in HOLDOUT:
                raise ValueError("evaluation catalog violation")
            if independent_predict(survivors[0],q)!=validate_world(w,q):
                return "EVALUATION_MISMATCH"
        return "EVALUATION_MATCH"
    if report["model"] is not None or (not survivors and report["status"]!="NO_MODEL") or (survivors and report["status"] not in ("AMBIGUOUS","UNRESOLVED_BUDGET","UNRESOLVED_PLANNER")):
        raise ValueError("invalid abstention")
    return "ABSTAIN"
