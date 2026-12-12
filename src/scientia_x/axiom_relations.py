"""Relation-driven polynomial DAG discovery; bounded, advisory development code.

Source panels declare observed input/output channels, not formulas. Local exact
identification and composition are separate from target fitting. No scientific
promotion, universal empirical claim, or unbounded language invention.
"""
from fractions import Fraction
from itertools import product
from .axiom_obstruction import Work, Exhausted, reduce_rows
from .axiom_obstruction_transfer import digest

CAP=1000000
MAX_DEGREE=16
MAX_TERMS=153
ROOTS=("x","y")
ENDPOINT="z"
ARMS=("dense4","dense8","dag","flat")
LOCAL_DEGREE=2

def monomials(dim,degree):
    return tuple(sorted((p for p in product(range(degree+1),repeat=dim)
                         if sum(p)<=degree),key=lambda p:(sum(p),p)))

def validate_rows(rows,dim):
    rows=tuple((tuple(x),y) for x,y in rows)
    if not 1<=len(rows)<=64 or any(len(x)!=dim or
        any(type(v) is not int or abs(v)>10**6 for v in x) or
        type(y) is not int or abs(y)>10**18 for x,y in rows):
        raise ValueError("invalid bounded observations")
    if len({x for x,_ in rows})!=len(rows):
        raise ValueError("duplicate observation input")
    return rows

def valid_channel(s):
    return isinstance(s,str) and 1<=len(s)<=16 and s.isascii() and s.isidentifier()

def panels_checked(panels):
    out=[]
    for panel in panels:
        inputs=tuple(panel["inputs"])
        output=panel["output"]
        if not 1<=len(inputs)<=2 or len(set(inputs))!=len(inputs) or not all(valid_channel(v) for v in inputs) or not valid_channel(output) or output in ROOTS or output in inputs:
            raise ValueError("invalid channel signature")
        out.append(dict(inputs=inputs,output=output,rows=validate_rows(panel["rows"],len(inputs))))
    if not 1<=len(out)<=12:
        raise ValueError("panel count")
    ids=[digest([p["inputs"],p["output"],sorted(p["rows"])]) for p in out]
    if len(set(ids))!=len(ids):
        raise ValueError("duplicate panel")
    return tuple(out)

def evaluate(coeff,keys,x):
    return sum(c*prod_power(x,p) for c,p in zip(coeff,keys))

def prod_power(x,p):
    result=1
    for v,e in zip(x,p):
        result*=v**e
    return result

def fit(rows,degree,work):
    dim=len(rows[0][0])
    keys=monomials(dim,degree)
    equations=[]
    for i,(x,y) in enumerate(rows):
        work.charge("row_checks",len(keys)*dim)
        equations.append((i,tuple(prod_power(x,p) for p in keys),y))
    m,p=reduce_rows(equations,len(keys),work)
    if m is None:
        return "INCONSISTENT",None
    if len(p)!=len(keys):
        return "AMBIGUOUS",None
    return "CONSISTENT",tuple(row[-1] for row in m)

def multiply(a,b,work):
    result={}
    for p,c in a.items():
        for q,d in b.items():
            work.charge("algebra_ops",3)
            key=tuple(i+j for i,j in zip(p,q))
            if sum(key)>MAX_DEGREE:
                raise Exhausted
            result[key]=result.get(key,Fraction(0))+c*d
    result={k:v for k,v in result.items() if v}
    if len(result)>MAX_TERMS:
        raise Exhausted
    return result

def substitute(coeff,keys,arguments,work):
    result={}
    for c,p in zip(coeff,keys):
        if not c:
            continue
        term={(0,0):c}
        for arg,n in zip(arguments,p):
            for _ in range(n):
                term=multiply(term,arg,work)
        for k,v in term.items():
            work.charge("algebra_ops")
            result[k]=result.get(k,Fraction(0))+v
    return {k:v for k,v in result.items() if v}

def pack(poly):
    return [[list(k),str(v)] for k,v in sorted(poly.items())]

def unpack(poly):
    return {tuple(k):Fraction(v) for k,v in poly}

def acquire(panels):
    panels=panels_checked(panels)
    work=Work(CAP)
    events=[]
    rules={}
    status="SOURCE_UNRESOLVED"
    graph=[]
    certificate=None
    try:
        # Multiple partial panels with the same signature are combined.
        grouped={}
        for p in panels:
            key=(p["output"],p["inputs"])
            grouped.setdefault(key,{} )
            for x,y in p["rows"]:
                if x in grouped[key] and grouped[key][x]!=y:
                    raise ValueError("contradictory source observations")
                grouped[key][x]=y
        for (out,inputs),values in sorted(grouped.items()):
            rows=tuple(sorted(values.items()))
            if len(rows)>64:
                raise ValueError("combined panel bound")
            s,c=fit(rows,LOCAL_DEGREE,work)
            events.append(dict(output=out,inputs=list(inputs),status=s,
                               source_sha256=digest(rows)))
            if s!="CONSISTENT":
                # Fail closed: no silently dropping incomplete or inconsistent panels.
                return seal("SOURCE_UNRESOLVED",events,[],None,work,panels)
            if out in rules:
                # Two signatures for one output may be competing models.
                return seal("COMPETING_RELATIONS",events,[],None,work,panels)
            rules[out]=dict(output=out,inputs=list(inputs),
                            coefficients=[str(v) for v in c])
        known={"x":{(1,0):Fraction(1)},"y":{(0,1):Fraction(1)}}
        remaining=dict(rules)
        while remaining:
            ready=[out for out,r in sorted(remaining.items()) if all(k in known for k in r["inputs"])]
            if not ready:
                return seal("CYCLIC_OR_MISSING",events,[],None,work,panels)
            for out in ready:
                r=remaining.pop(out)
                known[out]=substitute(tuple(Fraction(v) for v in r["coefficients"]),
                    monomials(len(r["inputs"]),LOCAL_DEGREE),
                    [known[k] for k in r["inputs"]],work)
                graph.append(r)
        if ENDPOINT in known:
            certificate=pack(known[ENDPOINT])
            status="SOURCE_CONSISTENT"
    except Exhausted:
        status="UNRESOLVED_BUDGET"
        graph=[]
        certificate=None
    return seal(status,events,graph if certificate is not None else [],certificate,work,panels)

def seal(status,events,graph,certificate,work,panels):
    body=dict(version=1,status=status,events=events,graph=graph,certificate=certificate,
              source_sha256=digest(panels),work=vars(work),domain="rational_polynomial")
    return dict(body,sha256=digest(body))

def replay(memory,panels):
    if acquire(panels)!=memory:
        raise ValueError("relation replay mismatch")
    if memory["status"]=="SOURCE_CONSISTENT":
        verify_certificate(memory)
        verify_local_observations(memory,panels)
    return memory

def verify_local_observations(memory,panels):
    rules={n["output"]:n for n in memory["graph"]}
    for panel in panels_checked(panels):
        node=rules.get(panel["output"])
        if node is None or tuple(node["inputs"])!=panel["inputs"]:
            raise ValueError("unbound source relation")
        c=tuple(Fraction(v) for v in node["coefficients"])
        for x,y in panel["rows"]:
            if len(x)==1:
                value=c[0]+c[1]*x[0]+c[2]*x[0]**2
            else:
                a,b=x
                value=c[0]+c[1]*b+c[2]*a+c[3]*b*b+c[4]*a*b+c[5]*a*a
            if value!=y:
                raise ValueError("source relation mismatch")

def verify_certificate(memory):
    """Independent coefficient expansion, no production multiply/substitute.

    Exact equality over Q[x,y], not proof that local observations imply a
    universal empirical law. Check every declared node and endpoint.
    """
    if memory["status"]!="SOURCE_CONSISTENT" or memory["domain"]!="rational_polynomial":
        raise ValueError("not a compositional certificate")
    known={"x":{(1,0):Fraction(1)},"y":{(0,1):Fraction(1)}}
    if not 1<=len(memory["graph"])<=12:
        raise ValueError("graph bound")
    for node in memory["graph"]:
        out=node["output"]
        ins=node["inputs"]
        if not valid_channel(out) or out in known or not 1<=len(ins)<=2 or len(set(ins))!=len(ins) or any(k not in known for k in ins):
            raise ValueError("bad graph")
        # Local degree-two basis in independent explicit ordering.
        powers=((0,),(1,),(2,)) if len(ins)==1 else ((0,0),(0,1),(1,0),(0,2),(1,1),(2,0))
        c=tuple(Fraction(v) for v in node["coefficients"])
        if len(c)!=len(powers):
            raise ValueError("bad coefficients")
        result={}
        for value,p in zip(c,powers):
            if not value:
                continue
            factors=[list(known[k].items()) for k,n in zip(ins,p) for _ in range(n)]
            for terms in product(*factors):
                key=tuple(sum(t[0][j] for t in terms) for j in range(2))
                v=value
                for _,a in terms:
                    v*=a
                if sum(key)>MAX_DEGREE:
                    raise ValueError("certificate degree bound")
                result[key]=result.get(key,Fraction(0))+v
        known[out]={k:v for k,v in result.items() if v}
        if len(known[out])>MAX_TERMS:
            raise ValueError("certificate size bound")
    cert=memory["certificate"]
    if ENDPOINT not in known or pack(known[ENDPOINT])!=cert:
        raise ValueError("polynomial equivalence failure")
    return max((sum(k) for k in known[ENDPOINT]),default=0)

def dag_value(memory,x):
    values=dict(zip(ROOTS,x))
    for node in memory["graph"]:
        args=tuple(values[k] for k in node["inputs"])
        c=tuple(Fraction(v) for v in node["coefficients"])
        values[node["output"]]=evaluate(c,monomials(len(args),LOCAL_DEGREE),args)
    return values[ENDPOINT]

def solve(rows,arm,memory=None):
    rows=validate_rows(rows,2)
    if arm not in ARMS:
        raise ValueError("unknown arm")
    work=Work(CAP)
    status="UNRESOLVED_BUDGET"
    c=None
    basis=arm
    degree=None
    try:
        if arm in ("dag","flat") and memory is not None and memory["status"]=="SOURCE_CONSISTENT":
            poly=unpack(memory["certificate"])
            projected={}
            for x,y in rows:
                work.charge("row_checks",len(memory["graph"])*6 if arm=="dag" else len(poly)*2)
                t=dag_value(memory,x) if arm=="dag" else sum(v*prod_power(x,k) for k,v in poly.items())
                if t in projected and projected[t]!=y:
                    return dict(status="INCONSISTENT",basis=arm,coefficients=None,degree=None,work=vars(work))
                projected[t]=y
            status,c=fit(tuple(((x,),y) for x,y in sorted(projected.items())),2,work)
            degree=2
        else:
            basis="dense4" if arm in ("dag","flat") else arm
            degree=int(basis.removeprefix("dense"))
            status,c=fit(rows,degree,work)
    except Exhausted:
        status,c="UNRESOLVED_BUDGET",None
    return dict(status=status,basis=basis,degree=degree,
                coefficients=[str(v) for v in c] if c is not None else None,work=vars(work))

def verify(report,memory,training,evaluation):
    if report["status"]!="CONSISTENT":
        if report["coefficients"] is not None:
            raise ValueError("abstention promoted")
        return "ABSTAIN"
    c=tuple(Fraction(v) for v in report["coefficients"])
    if report["basis"] in ("dag","flat"):
        if len(c)!=3:
            raise ValueError("invalid target coefficients")
        # Audit via independently checked flat certificate, not DAG execution.
        verify_certificate(memory)
        terms=memory["certificate"]
        def predict(x):
            z=sum(Fraction(v)*x[0]**k[0]*x[1]**k[1] for k,v in terms)
            return c[0]+c[1]*z+c[2]*z*z
    else:
        degree=report["degree"]
        if degree not in (4,8):
            raise ValueError("invalid dense degree")
        powers=tuple((i,j) for n in range(degree+1) for i in range(n+1) for j in (n-i,))
        if len(c)!=len(powers):
            raise ValueError("invalid dense coefficients")
        def predict(x):
            return sum(v*x[0]**i*x[1]**j for v,(i,j) in zip(c,powers))
    if any(predict(x)!=y for x,y in training):
        return "TRAINING_MISMATCH"
    return "EVALUATION_MATCH" if all(predict(x)==y for x,y in evaluation) else "EVALUATION_MISMATCH"
