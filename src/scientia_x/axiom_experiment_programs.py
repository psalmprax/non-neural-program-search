"""ODE-X 008: compiled adaptive experiment programs with bounded corruption.

Public finite laboratory; parity queries, known cost schedule, at most one lie.
No novelty or scientific verdict authority.
"""
from itertools import combinations
from fractions import Fraction
from .axiom_obstruction_transfer import digest

H=tuple(range(8))
Q=tuple(range(1,8))
ALL=(1<<len(H))-1
MASK={q:sum(1<<h for h in H if (h&q).bit_count()%2) for q in Q}
ARMS=("fixed_code","minimax","pair_deficit","online_exact","cached_exact","compiled_exact")
CAP=100000
INF=1000

def cost(q):
    return q.bit_count()

def parity(h,q):
    return (h&q).bit_count()%2

def transition(a,b,q,r,errors):
    m=MASK[q] if r else ALL^MASK[q]
    return a&m,(b&m)|(a&(ALL^m) if errors else 0)

def precheck(errors):
    if type(errors) is not int or errors not in (0,1):
        raise ValueError("invalid error envelope")
    designs=[]
    for n in range(1,len(Q)+1):
        for s in combinations(Q,n):
            distance=min(sum(parity(d,q) for q in s) for d in Q)
            if distance>=2*errors+1:
                designs.append((sum(map(cost,s)),s))
    best=min(designs)
    return dict(errors=errors,min_fixed_cost=best[0],fixed_design=list(best[1]),
                min_fixed_queries=min(len(s) for _,s in designs),
                one_query_impossible=len(H)>2,
                cheap_singletons_sufficient=all(sum(parity(d,q) for q in (1,2,4))>=2*errors+1 for d in Q))

class BudgetExceeded(Exception):
    pass

class Planner:
    def __init__(self,errors,cap=CAP):
        if type(errors) is not int or errors not in (0,1) or type(cap) is not int or not 1<=cap<=CAP:
            raise ValueError("invalid planner configuration")
        self.errors=errors
        self.cap=cap
        self.work=0
        self.memo={}

    def charge(self):
        if self.work>=self.cap:
            raise BudgetExceeded
        self.work+=1

    def branches(self,a,b,q):
        self.charge()
        return [transition(a,b,q,r,self.errors) for r in (0,1)]

    def optimal(self,a,b,used):
        key=(a,b,used)
        if key in self.memo:
            return self.memo[key]
        self.charge()
        if (a|b).bit_count()<=1:
            return 0,None
        best=(INF,None)
        for q in Q:
            if used&(1<<q):
                continue
            states=self.branches(a,b,q)
            v=cost(q)+max(self.optimal(x,y,used|(1<<q))[0] for x,y in states if x|y)
            if v<best[0]:
                best=v,q
        self.memo[key]=best
        return best

    def compile(self,a=ALL,b=0,used=0):
        v,q=self.optimal(a,b,used)
        self.charge()
        if (a|b).bit_count()<=1:
            return dict(model=(a|b).bit_length()-1 if a|b else None)
        if q is None or v>=INF:
            raise ValueError("no resolving program")
        return dict(query=q,branches=[self.compile(x,y,used|(1<<q)) if x|y else {"model":None}
                                      for x,y in self.branches(a,b,q)])

    def potential(self,a,b):
        # Pairwise error-budget ambiguity: pairs of still feasible hypotheses
        # weighted by one plus the combined residual corruption allowance.
        ids=[h for h in H if (a|b)&(1<<h)]
        return sum(1+(self.errors if a&(1<<i) else 0)+(self.errors if a&(1<<j) else 0)
                   for i,j in combinations(ids,2))

    def greedy(self,a,b,used,remaining,arm):
        scores=[]
        n=(a|b).bit_count()
        before=self.potential(a,b)
        for q in Q:
            if used&(1<<q) or cost(q)>remaining:
                continue
            states=self.branches(a,b,q)
            worst=max((x|y).bit_count() for x,y in states)
            if arm=="pair_deficit":
                after=max(self.potential(x,y) for x,y in states)
                score=(Fraction(before-after,cost(q)),Fraction(n-worst,cost(q)))
            else:
                score=(Fraction(n-worst,cost(q)),Fraction(0))
            scores.append((score,-q))
        return -max(scores)[1] if scores else None

def verify_program(program,errors):
    """Independent exhaustive path certificate; no planner or transitions.

    Verify every possible response path against all hidden hypotheses and
    permitted corruptions. Return worst feasible path cost and leaf counts.
    """
    if type(errors) is not int or errors not in (0,1):
        raise ValueError("invalid error envelope")
    leaves=0
    worst=0
    def visit(node,history,spent):
        nonlocal leaves,worst
        feasible=[h for h in H if sum(((h&q).bit_count()%2)!=r for q,r in history)<=errors]
        if set(node)=={"model"}:
            leaves+=1
            if len(feasible)>1 or node["model"]!=(feasible[0] if feasible else None):
                raise ValueError("incorrect terminal certificate")
            if feasible:
                worst=max(worst,spent)
            return
        if set(node)!={"query","branches"} or type(node["query"]) is not int or node["query"] not in Q or len(node["branches"])!=2:
            raise ValueError("invalid program node")
        q=node["query"]
        if q in dict(history) or not feasible:
            raise ValueError("invalid experiment path")
        for r,branch in enumerate(node["branches"]):
            visit(branch,history+[(q,r)],spent+cost(q))
    visit(program,[],0)
    return dict(worst_cost=worst,leaves=leaves,sha256=digest(program))

def execute(arm,errors,measure,budget,program=None,cap=CAP,shared_planner=None,fixed_design=None):
    if arm not in ARMS or type(budget) is not int or not 0<=budget<=20:
        raise ValueError("invalid experiment configuration")
    planner=shared_planner if shared_planner is not None else Planner(errors,cap)
    if planner.errors!=errors or planner.cap!=cap or (shared_planner is not None and arm!="cached_exact"):
        raise ValueError("invalid shared planner")
    start_work=planner.work
    a,b,used=ALL,0,0
    trace=[]
    spent=0
    node=program
    design=(fixed_design if fixed_design is not None else precheck(errors)["fixed_design"]) if arm=="fixed_code" else ()
    status="AMBIGUOUS"
    try:
        while (a|b).bit_count()>1:
            remaining=budget-spent
            if arm=="fixed_code":
                q=next((q for q in design if not used&(1<<q)),None)
            elif arm in ("online_exact","cached_exact"):
                _,q=planner.optimal(a,b,used)
            elif arm=="compiled_exact":
                q=node.get("query") if isinstance(node,dict) else None
            else:
                q=planner.greedy(a,b,used,remaining,arm)
            if q is None or cost(q)>remaining:
                status="UNRESOLVED_BUDGET"
                break
            if q not in Q or used&(1<<q):
                raise ValueError("invalid generated experiment")
            r=measure(q)
            if type(r) is not int or r not in (0,1):
                raise ValueError("invalid measurement")
            before=(a|b).bit_count()
            a,b=transition(a,b,q,r,errors)
            used|=1<<q
            spent+=cost(q)
            trace.append(dict(query=q,response=r,before=before,after=(a|b).bit_count()))
            if arm=="compiled_exact":
                node=node["branches"][r]
        if not (a|b):
            status="NO_MODEL"
        elif (a|b).bit_count()==1:
            status="UNIQUE_BOUNDED"
    except BudgetExceeded:
        status="UNRESOLVED_PLANNER"
    body=dict(arm=arm,errors=errors,budget=budget,cap=cap,spent=spent,status=status,
              model=(a|b).bit_length()-1 if status=="UNIQUE_BOUNDED" else None,
              survivors=[h for h in H if (a|b)&(1<<h)],trace=trace,planner_work=planner.work-start_work)
    return dict(body,sha256=digest(body))

def audit(report,reserved):
    if digest({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("report hash mismatch")
    if type(reserved) is not int or reserved not in H or report["errors"] not in (0,1):
        raise ValueError("invalid audit input")
    history=[]
    spent=0
    feasible=list(H)
    for e in report["trace"]:
        q,r=e["query"],e["response"]
        if type(q) is not int or q not in Q or q in dict(history) or type(r) is not int or r not in (0,1) or e["before"]!=len(feasible):
            raise ValueError("invalid trace")
        history.append((q,r))
        spent+=cost(q)
        feasible=[h for h in H if sum(((h&p).bit_count()%2)!=v for p,v in history)<=report["errors"]]
        if e["after"]!=len(feasible):
            raise ValueError("invalid survivor count")
    if feasible!=report["survivors"] or spent!=report["spent"] or spent>report["budget"] or not 0<=report["planner_work"]<=report["cap"]:
        raise ValueError("archive replay mismatch")
    if len(feasible)==1:
        if report["status"]!="UNIQUE_BOUNDED" or report["model"]!=feasible[0]:
            raise ValueError("incorrect unique decision")
        return "EVALUATION_MATCH" if feasible[0]==reserved else "EVALUATION_MISMATCH"
    if report["model"] is not None or (not feasible and report["status"]!="NO_MODEL") or (feasible and report["status"] not in ("AMBIGUOUS","UNRESOLVED_BUDGET","UNRESOLVED_PLANNER")):
        raise ValueError("incorrect abstention")
    return "ABSTAIN"
