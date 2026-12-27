"""Gauge chart flag encoding under an explicit missing-high-marker contract.

No claim the actual public DQI carry obeys this new contract. Circuit synthesis
below is a deliberately bounded, exact reversible existence construction, not
an optimized 24-wire competitive circuit.
"""
from collections import Counter


def gauge(x,y):
    if not x and not y:raise ValueError('zero carry')
    return (x,y,0) if x else (y,0,1)


def marker(a,kind):
    if kind=='diagonal':return a
    if kind=='zero':return 0
    if kind=='one':return 1
    raise ValueError('marker family')


def allowed(x,y,kind):
    return bool(x or y) and (not x or y!=marker(x,kind))


def encode(x,y,kind):
    if not allowed(x,y,kind):raise ValueError('outside admitted marker contract')
    if x:return x,y
    return y,marker(y,kind)


def decode(a,h,kind):
    if not a:raise ValueError('zero normalized low word')
    return (0,a) if h==marker(a,kind) else (a,h)


def controlled_x(n,controls,target):
    """Ancilla-free NCT decomposition, using only existing inactive dirty wires.

    Split the control product A*B and toggle a borrowed dirty bit d by A;
    toggling target by B*d before/after that action cancels unknown d. Both
    subcalls have strictly fewer controls. All dirty bits are restored.
    """
    controls=tuple(controls)
    if len(set(controls+(target,)))!=len(controls)+1 or any(not 0<=i<n for i in controls+(target,)):
        raise ValueError('invalid controls')
    k=len(controls)
    if k<=2:return [({0:'X',1:'CX',2:'CCX'}[k],*controls,target)]
    spare=next((i for i in range(n) if i not in controls and i!=target),None)
    if spare is None:raise ValueError('no borrowed wire')
    s=(k+1)//2;A=controls[:s];B=controls[s:]
    left=controlled_x(n,A,spare);right=controlled_x(n,(*B,spare),target)
    return left+right+left+right


def evaluate(n,gates,x):
    for op,*q in gates:
        if op not in ('X','CX','CCX') or len(q)!= {'X':1,'CX':2,'CCX':3}[op] or len(set(q))!=len(q) or any(not 0<=i<n for i in q):raise ValueError('gate')
        if all(x>>j&1 for j in q[:-1]):x^=1<<q[-1]
    return x


def canonical_three(n):
    if n<4:raise ValueError('need four wires')
    def face(target,ignored):
        controls=[i for i in range(n) if i not in (target,ignored)];neg=[('X',i) for i in controls]
        return neg+controlled_x(n,controls,target)+neg[::-1]
    A=face(0,1);B=face(2,3)
    return A+B+A+B


def linear_map(n,a,b,c):
    """Affine CNOT/X map taking distinct a,b,c to 0,1,4."""
    x=b^a;y=c^a;ops=[('X',i) for i in range(n) if a>>i&1]
    def cx(i,j):
        nonlocal x,y
        if x>>i&1:x^=1<<j
        if y>>i&1:y^=1<<j
        ops.append(('CX',i,j))
    def swap(i,j):
        if i!=j:cx(i,j);cx(j,i);cx(i,j)
    p=(x&-x).bit_length()-1;swap(p,0)
    for j in range(1,n):
        if x>>j&1:cx(0,j)
    # x=e0. Use a y bit other than bit0, which exists because x,y are independent.
    p=next(i for i in range(1,n) if y>>i&1);swap(p,2)
    for j in range(n):
        if j!=2 and y>>j&1:cx(2,j)
    if (x,y)!=(1,4):raise AssertionError('affine map failed')
    return ops


def three_cycle(n,a,b,c):
    """Synthesize a->b->c->a by affine conjugation of a double-face commutator."""
    T=linear_map(n,a,b,c);G=canonical_three(n)
    if evaluate(n,G,0)!=1:G=G[::-1]
    return T+G+T[::-1]


def paired_transpositions(n,a,b,c,d):
    """Synthesize sequential transpositions (a b) then (c d), even permutation."""
    if {a,b}=={c,d}:return []
    both={a,b,c,d};mapping={x:x for x in both}
    for x in both:
        y=b if x==a else a if x==b else x
        mapping[x]=d if y==c else c if y==d else y
    if len(both)==3:
        x=next(iter(both));return three_cycle(n,x,mapping[x],mapping[mapping[x]])
    # (a b)(c d) = (a c b) then (a c d) with orientation selected by exact checks.
    # Search six possible first cycles and second cycles over this four-state support.
    import itertools
    for p in itertools.permutations(sorted(both),3):
        for q in itertools.permutations(sorted(both),3):
            def apply(v,cycle):return cycle[(cycle.index(v)+1)%3] if v in cycle else v
            if all(apply(apply(x,p),q)==mapping[x] for x in both):
                return three_cycle(n,*p)+three_cycle(n,*q)
    raise AssertionError('double transposition decomposition')


def marker_circuit(m,kind):
    """Exact bounded full permutation using only the two m-bit carry halves.

    Swap (0,a) with (a,marker(a)) for every a!=0. Those marker inputs are
    excluded by the contract. The natural extension is odd; swap two *excluded
    outputs* afterward to make it even, retaining the exact admitted map.
    """
    if not 2<=m<=4:raise ValueError('bounded synthesis supports m=2..4')
    n=2*m;q=1<<m
    trans=[(a<<m,a|(marker(a,kind)<<m)) for a in range(1,q)]
    trans.append((0,1<<m))  # both output images of excluded input states
    result=[]
    for i in range(0,len(trans),2):result+=paired_transpositions(n,*trans[i],*trans[i+1])
    return result


def check_small(m,kind):
    q=1<<m;n=2*m;g=marker_circuit(m,kind);seen=set();accepted=0
    for xx in range(q):
        for yy in range(q):
            inp=xx|(yy<<m);out=evaluate(n,g,inp);seen.add(out)
            if evaluate(n,g[::-1],out)!=inp:raise AssertionError('not reversible')
            if allowed(xx,yy,kind):
                a,h=encode(xx,yy,kind)
                original=gauge(xx,yy)
                if (a,h)!= (out&(q-1),out>>m) or a!=original[0] or decode(a,h,kind)!=(xx,yy) or int(h==marker(a,kind))!=original[2]:
                    raise AssertionError('admitted-domain mismatch')
                accepted+=1
    if len(seen)!=q*q:raise AssertionError('not bijective')
    return {'m':m,'kind':kind,'admitted':accepted,'all_basis_states':q*q,'width':n,'scratch':0,
            'gate_counts':dict(Counter(g[0] for g in g)),'gates':g}


def dirty_chain(n,controls,target,dirty):
    """Linear-size borrowed-bit multi-controlled X, no clean scratch.

    Forward/reverse chain with and without the first prefix-product toggle;
    their XOR on target cancels every borrowed initial-value term. Each pass
    restores all dirty bits. Positive control cost 4k-8 CCX for k>=3.
    """
    controls=tuple(controls);dirty=tuple(dirty);k=len(controls)
    if k<=2:return controlled_x(n,controls,target)
    if len(dirty)<k-2 or len(set(controls+(target,)+dirty))!=len(controls)+1+len(dirty) or any(not 0<=i<n for i in controls+(target,)+dirty):
        raise ValueError('bad dirty chain')
    chain=[('CCX',controls[0],controls[1],dirty[0])]
    chain += [('CCX',dirty[i-1],controls[i+1],dirty[i]) for i in range(1,k-2)]
    top=('CCX',dirty[k-3],controls[-1],target)
    short=chain[1:]
    return chain+[top]+chain[::-1]+short+[top]+short[::-1]


def reserved_bit_circuit(m):
    """No extra carry wires; conditional contract high MSB=0 when x!=0.

    High MSB is flag in the encoding, while original low payload is exactly
    the old gauge's low payload. Zero-low branch permits *any* nonzero y.
    """
    if not 2<=m<=24:raise ValueError('degree')
    n=2*m;f=n-1;msb=m-1
    neg=[('X',i) for i in range(m)]
    chain=dirty_chain(n,tuple(range(m)),f,tuple(range(m,n-1)))
    g=[('CX',f,msb)]+neg+chain+neg[::-1]
    for i in range(m-1):
        j=m+i;g += [('CX',j,i),('CCX',f,i,j),('CX',j,i)]
    return g


def check_reserved(m):
    if not 2<=m<=5:raise ValueError('bounded full-basis replay')
    q=1<<m;n=2*m;g=reserved_bit_circuit(m);seen=set();accepted=0;bad=0;marker=q//2
    for x in range(q):
        for y in range(q):
            inp=x|(y<<m);out=evaluate(n,g,inp);seen.add(out)
            if evaluate(n,g[::-1],out)!=inp:raise AssertionError('not reversible')
            if (x or y) and (not x or not y&marker):
                low,high=out&(q-1),out>>m
                a,b,f=gauge(x,y)
                if low!=a or high!=(marker if f else b) or bool(high&marker)!=bool(f):raise AssertionError('reserved marker contract')
                accepted+=1
            elif x and y&marker and (out&(q-1),out>>m)!=(x,y):bad+=1
    if len(seen)!=q*q:raise AssertionError('not bijective')
    return {'m':m,'all_basis_states':q*q,'admitted':accepted,'width':n,'scratch':0,
            'gate_counts':dict(Counter(g[0] for g in g)),'outside_contract_counterexamples':bad,'gates':g}
