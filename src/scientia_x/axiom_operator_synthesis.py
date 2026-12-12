"""014: bounded synthesis of non-singleton structural measurement codebooks.

Synthetic Boolean oracle on three reserved matrix coordinates. Not a new
physical measurement mechanism, independent holdout, or scientific verdict.
"""
from functools import lru_cache
from itertools import combinations, combinations_with_replacement
from .axiom_robust_evidence import prepare, distance_bounds
from .axiom_kernel_evidence import digest

PAIRS=tuple(combinations(range(8),2))
CAP=2_000_000

def bit(table,x):
    return table>>x&1

def parity(mask):
    return sum(((x&mask).bit_count()%2)<<x for x in range(8))

def admissible(table):
    # Canonical complement, balanced and neither outcome forces any bit.
    return (type(table) is int and 0<=table<256 and not table&1
            and table.bit_count()==4
            and all(len({x>>i&1 for x in range(8) if bit(table,x)==v})==2
                    for i in range(3) for v in (0,1)))

def catalog(arm):
    if arm=="nonlinear":
        return tuple(t for t in range(256) if admissible(t))
    if arm=="parity":
        return tuple(sorted(parity(m) for m in (3,5,6,7)))
    if arm=="unrestricted_parity":
        return tuple(sorted(parity(m) for m in range(1,8)))
    raise ValueError("unknown arm")

def distance(schedule):
    return min(sum(bit(t,a)!=bit(t,b) for t in schedule) for a,b in PAIRS)

def signature(schedule,x):
    return tuple(bit(t,x) for t in schedule)

def decode(schedule,received):
    if len(received)!=len(schedule) or any(type(v) is not int or v not in (0,1) for v in received):
        raise ValueError("invalid responses")
    survivors=tuple(x for x in range(8) if
        sum(a!=b for a,b in zip(signature(schedule,x),received))<=1)
    return [next(iter(v)) if len(v)==1 else None
            for i in range(3) for v in ({x>>i&1 for x in survivors},)]

def anf_terms(table):
    # Explicit executable algebraic normal form, not a lookup at execution.
    coeff=[bit(table,x) for x in range(8)]
    for i in range(3):
        for x in range(8):
            if x>>i&1:
                coeff[x]^=coeff[x^(1<<i)]
    return tuple(i for i,c in enumerate(coeff) if c)

def evaluate_terms(terms,x):
    return sum((x&m)==m for m in terms)%2

@lru_cache(maxsize=32)
def synthesize(arm,slots,cap=CAP):
    """First distance-three code at a bounded slot count, or explicit abstention.

    Nonlinear arm uses distinct operators (one systematic operator fault is
    then equivalent to one response fault). Parity arms may repeat.
    """
    if type(slots) is not int or not 1<=slots<=8 or type(cap) is not int or not 1<=cap<=CAP:
        raise ValueError("invalid synthesis budget")
    qs=catalog(arm)
    if 8*(slots+1)>2**slots:
        return "IMPOSSIBLE_PACKING_BOUND",(),0
    # A parity-only proof: the all-three-bit difference is separated only by
    # the triple parity; each two-bit difference requires two pair parities.
    # Three triple calls plus at least five pair calls are necessary.
    if arm=="parity" and slots<8:
        return "IMPOSSIBLE_PARITY_BOUND",(),0
    candidates=(combinations(qs,slots) if arm=="nonlinear"
                else combinations_with_replacement(qs,slots))
    work=0
    for s in candidates:
        if work==cap:
            return "UNRESOLVED_BUDGET",(),work
        work+=1
        if distance(s)>=3:
            return "CERTIFIED_DISTANCE",s,work
    return "NO_CODE_WITHIN_GRAMMAR",(),work

def acquire(source,entries,targets,values,measure,arm,slots,cap=CAP):
    ms,_=prepare(source,entries,targets,values)
    # This experiment intentionally covers the complete 3-bit cube only.
    if len(targets)!=3 or len(ms)!=8:
        raise ValueError("outside complete three-bit envelope")
    status,schedule,work=synthesize(arm,slots,cap)
    trace=[]
    if status=="CERTIFIED_DISTANCE":
        for table in schedule:
            terms=anf_terms(table)
            v=measure(terms)
            if type(v) is not int or v not in (0,1):
                raise ValueError("invalid response")
            trace.append(dict(table=table,terms=list(terms),value=v))
    prediction=decode(schedule,[r["value"] for r in trace]) if trace else [None]*3
    body=dict(scope="synthetic_three_bit_cube_one_probe_fault_exact_entries",
        binding=digest([source,entries,targets,values]),arm=arm,slots=slots,cap=cap,
        status=status,work=work,trace=trace,spent=5+4*len(trace),
        prediction=prediction,distance=distance(schedule) if trace else None)
    return dict(body,sha256=digest(body))

def audit(source,entries,targets,values,report):
    ms,_=prepare(source,entries,targets,values)
    if len(ms)!=8 or len(targets)!=3:
        raise ValueError("outside complete three-bit envelope")
    if report["sha256"]!=digest({k:v for k,v in report.items() if k!="sha256"}) or report["binding"]!=digest([source,entries,targets,values]):
        raise ValueError("unbound report")
    if report["scope"]!="synthetic_three_bit_cube_one_probe_fault_exact_entries":
        raise ValueError("wrong scope")
    status,schedule,work=synthesize(report["arm"],report["slots"],report["cap"])
    trace=report["trace"]
    if report["status"]!=status or report["work"]!=work or tuple(r["table"] for r in trace)!=schedule or report["spent"]!=5+4*len(trace):
        raise ValueError("schedule or accounting mismatch")
    # Replay using scalar monomial evaluation on complete matrix candidates.
    for r in trace:
        if type(r["value"]) is not int or r["value"] not in (0,1) or tuple(r["terms"])!=anf_terms(r["table"]):
            raise ValueError("invalid transcript")
        for x in range(8):
            if evaluate_terms(r["terms"],x)!=bit(r["table"],x):
                raise ValueError("invalid compiled operator")
    surviving=[]
    for m in ms:
        x=sum(((m>>i)&1)<<j for j,i in enumerate(targets))
        if sum(evaluate_terms(r["terms"],x)!=r["value"] for r in trace)<=1:
            surviving.append(m)
    prediction=[next(iter(v)) if len(v)==1 else None for i in targets
                for v in ({m>>i&1 for m in surviving},)] if trace else [None]*3
    # Independent pairwise distance replay over all distinct codewords.
    sigs=[tuple(evaluate_terms(r["terms"],x) for r in trace) for x in range(8)]
    d=min(sum(a!=b for a,b in zip(s,t)) for s,t in combinations(sigs,2)) if trace else None
    if report["prediction"]!=prediction or report["distance"]!=d or (trace and d<3):
        raise ValueError("unsupported prediction or distance")
    return prediction
