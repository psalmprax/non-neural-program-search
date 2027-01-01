"""Deterministically compile a GF(2) matrix to a shared-XOR straight-line VM."""
from collections import Counter
from itertools import combinations

def compile_rows(width, rows, max_temporaries=512, *, max_total_temporaries=None):
    """Compile an exact GF(2) linear map to a shared-XOR program.

    ``max_temporaries`` is the legacy shared-expression search budget: it
    limits XOR intermediates chosen for reuse across output rows, not the
    output-fold register count. ``max_total_temporaries`` is an optional hard
    budget on *all* generated registers (one per emitted XOR, excluding the
    input registers). Refuse with ValueError if the bounded compiler cannot
    fit the requested total; this is not a proof of global impossibility.
    With no total budget, the legacy program and output ABI are unchanged.
    """
    if type(width)is not int or not 1<=width<=16384 or type(max_temporaries)is not int or not 0<=max_temporaries<=4096:raise ValueError("budget")
    if max_total_temporaries is not None and (type(max_total_temporaries)is not int or max_total_temporaries<0):raise ValueError("total temporary budget")
    rows=list(rows)
    if not rows or len(rows)>4096 or any(type(v)is not int or not 0<=v<1<<width for v in rows):raise ValueError("matrix")
    sets=[{i for i in range(width) if v>>i&1} for v in rows]
    naive=sum(max(0,len(s)-1) for s in sets)
    ops=[]
    # Enumerating all pairs in dense rows is unnecessary: use identical output
    # incidence signatures to share maximal groups, then bounded local search.
    shared_budget=max_temporaries if max_total_temporaries is None else min(max_temporaries,max_total_temporaries)
    while len(ops)<shared_budget:
        incidence={}
        for i,s in enumerate(sets):
            for v in s:incidence[v]=incidence.get(v,0)|(1<<i)
        buckets={}
        for v,key in sorted(incidence.items()):
            if key.bit_count()>1:buckets.setdefault(key,[]).append(v)
        best=None
        for key,vs in buckets.items():
            if len(vs)>1:
                k=(key.bit_count(),-vs[0],-vs[1])
                if best is None or k>best[0]:best=(k,vs[0],vs[1])
        if best is None:
            # bounded prefix of each row provides additional common pairs
            census=Counter(pair for s in sets for pair in combinations(sorted(s)[:32],2))
            if not census:break
            pair,count=min(census.items(),key=lambda z:(-z[1],z[0]))
            if count<2:break
            a,b=pair
        else:_,a,b=best
        t=width+len(ops);ops.append((a,b))
        for s in sets:
            if a in s and b in s:s.difference_update((a,b));s.add(t)
    # Each remaining row needs max(0, |row|-1) output-fold XOR registers.
    # Check before emitting them, so an over-budget program never escapes.
    required=len(ops)+sum(max(0,len(s)-1)for s in sets)
    if max_total_temporaries is not None and required>max_total_temporaries:
        raise ValueError(f"total temporary budget exceeded: need {required}, cap {max_total_temporaries}")
    outputs=[]
    for s in sets:
        if not s:outputs.append(-1);continue
        vs=sorted(s);a=vs[0]
        for b in vs[1:]:
            t=width+len(ops);ops.append((a,b));a=t
        outputs.append(a)
    if len(ops)>naive:raise AssertionError("non-regression")
    if len(ops)!=required:raise AssertionError("temporary accounting mismatch")
    return dict(width=width,ops=ops,outputs=outputs,naive=naive)

def run(program,word):
    width=program["width"]
    if type(word)is not int or not 0<=word<1<<width:raise ValueError("input")
    regs=[(word>>i)&1 for i in range(width)]
    for a,b in program["ops"]:
        if not 0<=a<len(regs) or not 0<=b<len(regs):raise ValueError("register address")
        regs.append(regs[a]^regs[b])
    if any(type(v)is not int or not -1<=v<len(regs) for v in program["outputs"]):raise ValueError("output address")
    return sum((regs[v] if v>=0 else 0)<<i for i,v in enumerate(program["outputs"]))

def columns(rows,width):
    # Exact inverse incidence: flipping a bit toggles only the corresponding
    # syndrome+logical column. No physics or unknown state copy implied.
    rows=list(rows)
    if type(width)is not int or not 1<=width<=16384 or any(type(v)is not int or not 0<=v<1<<width for v in rows):raise ValueError("matrix")
    return tuple(sum(((v>>i)&1)<<j for j,v in enumerate(rows)) for i in range(width))
