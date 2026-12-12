"""Finite adaptive-gap certificates and structural experiment compilation.

Given a complete binary prediction matrix, acquire a tree of private witnesses.
Not inference of a physical hidden-variable model; no scientific verdict authority.
Only unit-cost queries and at most one detectable erasure are supported.
"""
from itertools import combinations
import hashlib
import json

MAX_STATES=16
MAX_QUERIES=15
CAP=100000
ARMS=("fixed","balanced","exact","structural")

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def validate(matrix):
    rows=tuple(tuple(r) for r in matrix)
    if not 2<=len(rows)<=MAX_STATES or not 1<=len(rows[0])<=MAX_QUERIES or any(
        len(r)!=len(rows[0]) or any(type(v) is not int or v not in (0,1) for v in r) for r in rows):
        raise ValueError("invalid binary prediction matrix")
    if len(set(rows))!=len(rows):
        raise ValueError("indistinguishable full signatures")
    if any(len({r[q] for r in rows})!=2 for q in range(len(rows[0]))):
        raise ValueError("constant query")
    return rows

class Exhausted(Exception):
    pass

class Exact:
    def __init__(self,matrix,cap=CAP):
        self.rows=validate(matrix)
        if type(cap) is not int or not 1<=cap<=CAP:
            raise ValueError("invalid planning cap")
        self.cap=cap
        self.work=0
        self.memo={}
        self.masks=tuple(sum(1<<i for i,r in enumerate(self.rows) if r[q])
                         for q in range(len(self.rows[0])))
    def charge(self):
        if self.work>=self.cap:
            raise Exhausted
        self.work+=1
    def solve(self,s):
        if s.bit_count()<=1:
            return 0,None
        if s in self.memo:
            return self.memo[s]
        self.charge()
        best=(len(self.masks)+1,None)
        for q,m in enumerate(self.masks):
            self.charge()
            a,b=s&~m,s&m
            if a and b:
                v=1+max(self.solve(a)[0],self.solve(b)[0])
                if v<best[0]:
                    best=v,q
        self.memo[s]=best
        return best
    def compile(self,s=None):
        if s is None:
            s=(1<<len(self.rows))-1
        self.charge()
        if s.bit_count()==1:
            return {"model":s.bit_length()-1}
        _,q=self.solve(s)
        if q is None:
            raise ValueError("no resolving program")
        return {"query":q,"branches":[self.compile(s&~self.masks[q]),self.compile(s&self.masks[q])]}

def acquire_tree(matrix):
    rows=validate(matrix)
    edges=[]
    for q in range(len(rows[0])):
        pairs=[(i,j) for i,j in combinations(range(len(rows)),2)
               if tuple(k for k,(a,b) in enumerate(zip(rows[i],rows[j])) if a!=b)==(q,)]
        if len(pairs)!=1:
            return None
        edges.append((q,*pairs[0]))
    if len(edges)!=len(rows)-1:
        return None
    # Verify a connected tree and the meaning of every cut independently
    # of the query naming, orientation and ordering.
    adj=[[] for _ in rows]
    for q,i,j in edges:
        adj[i].append((j,q))
        adj[j].append((i,q))
    def component(root,blocked):
        seen={root}
        stack=[root]
        while stack:
            i=stack.pop()
            for j,q in adj[i]:
                if q!=blocked and j not in seen:
                    seen.add(j)
                    stack.append(j)
        return seen
    if len(component(0,-1))!=len(rows):
        return None
    for q,i,j in edges:
        c=component(i,q)
        if j in c or c!={k for k,r in enumerate(rows) if r[q]==rows[i][q]}:
            return None
    return {"matrix_sha256":digest(rows),"edges":[list(e) for e in edges]}

def verify_tree(matrix,certificate):
    rows=validate(matrix)
    if certificate["matrix_sha256"]!=digest(rows):
        raise ValueError("tree source mismatch")
    edges=certificate["edges"]
    if len(edges)!=len(rows)-1 or sorted(e[0] for e in edges)!=list(range(len(rows[0]))):
        raise ValueError("tree coverage")
    for q,i,j in edges:
        if not (0<=i<j<len(rows)) or [k for k,(a,b) in enumerate(zip(rows[i],rows[j])) if a!=b]!=[q]:
            raise ValueError("private witness mismatch")
    # Independent cut check via repeated component merging, not traversal.
    for blocked in [-1]+list(range(len(rows[0]))):
        groups=[{i} for i in range(len(rows))]
        for q,i,j in edges:
            if q==blocked:
                continue
            a=next(g for g in groups if i in g)
            b=next(g for g in groups if j in g)
            if a is b:
                raise ValueError("cycle")
            groups.remove(a)
            groups.remove(b)
            groups.append(a|b)
        target=[set(range(len(rows)))] if blocked==-1 else [
            {i for i,r in enumerate(rows) if r[blocked]==v} for v in (0,1)]
        if {frozenset(g) for g in groups}!={frozenset(g) for g in target}:
            raise ValueError("cut certificate mismatch")
    return True

def structural_compile(matrix,certificate):
    rows=validate(matrix)
    verify_tree(rows,certificate)
    # Build recursively from the acquired edge-cut representation.
    # This is balanced edge splitting, not a new optimality theorem.
    edges=certificate["edges"]
    def build(ids):
        if len(ids)==1:
            return {"model":next(iter(ids))}
        choices=[]
        for q,i,j in edges:
            if i in ids and j in ids:
                a={k for k in ids if rows[k][q]==0}
                b=ids-a
                if a and b:
                    choices.append((max(len(a),len(b)),q,a,b))
        if not choices:
            raise ValueError("disconnected representation")
        _,q,a,b=min(choices,key=lambda p:p[:2])
        return {"query":q,"branches":[build(a),build(b)]}
    return build(set(range(len(rows))))

def balanced_compile(matrix):
    rows=validate(matrix)
    def build(ids):
        if len(ids)==1:
            return {"model":ids[0]}
        choices=[]
        for q in range(len(rows[0])):
            a=[i for i in ids if not rows[i][q]]
            b=[i for i in ids if rows[i][q]]
            if a and b:
                choices.append((max(len(a),len(b)),q,a,b))
        _,q,a,b=min(choices,key=lambda p:p[:2])
        return {"query":q,"branches":[build(a),build(b)]}
    return build(list(range(len(rows))))

def verify_program(matrix,program):
    rows=validate(matrix)
    seen=set()
    worst=0
    def visit(node,ids,used):
        nonlocal worst
        if set(node)=={"model"}:
            if len(ids)!=1 or node["model"]!=ids[0] or ids[0] in seen:
                raise ValueError("invalid program leaf")
            seen.add(ids[0])
            worst=max(worst,len(used))
            return
        if set(node)!={"query","branches"} or type(node["query"]) is not int or not 0<=node["query"]<len(rows[0]) or node["query"] in used or len(node["branches"])!=2:
            raise ValueError("invalid program")
        q=node["query"]
        for v in (0,1):
            part=[i for i in ids if rows[i][q]==v]
            if not part:
                raise ValueError("noninformative program branch")
            visit(node["branches"][v],part,used|{q})
    visit(program,list(range(len(rows))),set())
    if seen!=set(range(len(rows))):
        raise ValueError("incomplete program")
    return {"worst_clean_cost":worst,"worst_one_erasure_cost":worst+1,
            "leaves":len(seen),"sha256":digest(program)}

def fixed_optimum(matrix,erasures):
    rows=validate(matrix)
    if type(erasures) is not int or erasures not in (0,1):
        raise ValueError("invalid erasure envelope")
    diffs=[sum(1<<q for q,(a,b) in enumerate(zip(u,v)) if a!=b)
           for u,v in combinations(rows,2)]
    compulsory={d.bit_length()-1 for d in diffs if d.bit_count()==1}
    n=len(rows[0])
    # For this laboratory every query must be present at least e+1 times.
    # Reject unsupported matrices rather than claiming a general optimum.
    if len(compulsory)!=n:
        return None
    return tuple(q for q in range(n) for _ in range(erasures+1))

def precheck(matrix):
    rows=validate(matrix)
    design=fixed_optimum(rows,0)
    if design is None:
        return {"status":"UNSUPPORTED_FIXED_BOUND"}
    exact=Exact(rows)
    try:
        optimum,_=exact.solve((1<<len(rows))-1)
        program=exact.compile()
    except Exhausted:
        return {"status":"UNRESOLVED_PLANNER"}
    proof=verify_program(rows,program)
    if proof["worst_clean_cost"]!=optimum:
        raise ValueError("adaptive certificate mismatch")
    # An adversary can erase the first query, leaving full initial ambiguity.
    # Retrying the first erased query attains optimum+1; no new observation
    # information is conveyed by the erasure itself.
    return {"status":"STRICT_GAP" if optimum<len(design) else "NO_GAP",
            "fixed_clean":len(design),"adaptive_clean":optimum,
            "fixed_erasure":2*len(design),"adaptive_erasure":optimum+1,
            "strict_clean_gap":optimum<len(design),"strict_erasure_gap":optimum+1<2*len(design),
            "information_floor":(len(rows)-1).bit_length(),"exact_work":exact.work}

def run(matrix,arm,measure,erasures,budget,program=None,design=None):
    rows=validate(matrix)
    if arm not in ARMS or type(erasures) is not int or erasures not in (0,1) or type(budget) is not int or not 0<=budget<=2*MAX_QUERIES:
        raise ValueError("invalid execution contract")
    ids=list(range(len(rows)))
    trace=[]
    used_erasure=0
    node=program
    for step in range(budget):
        if len(ids)<=1:
            break
        if arm=="fixed":
            if design is None or step>=len(design):
                break
            q=design[step]
        else:
            if not isinstance(node,dict) or "query" not in node:
                raise ValueError("missing adaptive program")
            q=node["query"]
        if type(q) is not int or not 0<=q<len(rows[0]):
            raise ValueError("invalid measurement query")
        r=measure(q)
        if r is not None and (type(r) is not int or r not in (0,1)):
            raise ValueError("invalid measurement")
        before=len(ids)
        if r is None:
            used_erasure+=1
        else:
            ids=[i for i in ids if rows[i][q]==r]
            if arm!="fixed":
                node=node["branches"][r]
        trace.append({"query":q,"response":r,"before":before,"after":len(ids)})
        if used_erasure>erasures:
            break
    status=("OUTSIDE_ENVELOPE" if used_erasure>erasures else "NO_MODEL" if not ids else
            "UNIQUE_BOUNDED" if len(ids)==1 else "UNRESOLVED_BUDGET")
    body={"arm":arm,"erasures":erasures,"budget":budget,"spent":len(trace),"trace":trace,
          "status":status,"survivors":ids,"model":ids[0] if status=="UNIQUE_BOUNDED" else None,
          "matrix_sha256":digest(rows)}
    return dict(body,sha256=digest(body))

def audit(matrix,report,reserved):
    rows=validate(matrix)
    if report["arm"] not in ARMS or type(report["erasures"]) is not int or report["erasures"] not in (0,1) or type(report["budget"]) is not int or not 0<=report["budget"]<=2*MAX_QUERIES:
        raise ValueError("invalid reported execution contract")
    if report["matrix_sha256"]!=digest(rows) or digest({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("report binding")
    if type(reserved) is not int or not 0<=reserved<len(rows):
        raise ValueError("invalid reference")
    history=[]
    ids=list(range(len(rows)))
    erasures=0
    for e in report["trace"]:
        q,r=e["query"],e["response"]
        if type(q) is not int or not 0<=q<len(rows[0]) or r is not None and (type(r) is not int or r not in (0,1)) or e["before"]!=len(ids):
            raise ValueError("invalid transcript")
        if len(ids)<=1 or erasures>report["erasures"]:
            raise ValueError("continued past terminal state")
        history.append((q,r))
        erasures+=r is None
        ids=[i for i,row in enumerate(rows) if all(v is None or row[k]==v for k,v in history)]
        if e["after"]!=len(ids):
            raise ValueError("survivor count mismatch")
    if ids!=report["survivors"] or len(history)!=report["spent"] or len(history)>report["budget"]:
        raise ValueError("accounting mismatch")
    status=("OUTSIDE_ENVELOPE" if erasures>report["erasures"] else "NO_MODEL" if not ids else
            "UNIQUE_BOUNDED" if len(ids)==1 else "UNRESOLVED_BUDGET")
    if report["status"]!=status or report["model"]!=(ids[0] if status=="UNIQUE_BOUNDED" else None):
        raise ValueError("incorrect verdict")
    if status!="UNIQUE_BOUNDED":
        return "ABSTAIN"
    return "EVALUATION_MATCH" if report["model"]==reserved else "EVALUATION_MISMATCH"
