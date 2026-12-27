"""Experimental parity-identity discovery, algorithm specifications and graph codes."""
from itertools import combinations
import random


def rank(rows):
    piv={}
    for r in rows:
        while r:
            j=r.bit_length()-1
            if j in piv:r^=piv[j]
            else:piv[j]=r;break
    return len(piv)

def xor_space(basis):
    s=[0]
    for b in basis:s += [v^b for v in s]
    return s

def reed_muller_reduce(terms,n,*,policy='coordinate',seed=0,steps=128):
    """Discover mod-8 zero phase polynomials: all 15 nonzero parities of a
    rank-four linear span sum to 0 modulo 8. Only improving odd-count moves.
    No verifier import; caller must independently verify emitted circuit.
    """
    t={int(m):k%8 for m,k in terms.items() if m and k%8};rng=random.Random(seed)
    if n<4:return t,[]
    moves=[];coord=[1<<i for i in range(n)]
    for _ in range(steps):
        odd=[m for m,k in t.items() if k&1]
        if len(odd)<8:break
        if policy=='coordinate':
            # Include support of active four-variable components.
            # Target coordinate four-spaces indicated by the actual support.
            # This avoids exponentially diluted random choices at wide disjoint blocks.
            supports=[m for m in odd if m.bit_count()==4]
            best=None
            for m in supports[:4096]:
                b=[1<<i for i in range(n) if m>>i&1];score=sum(t.get(v,0)&1 for v in xor_space(b)[1:])
                if score>7 and (best is None or score>best[0]):best=(score,b)
            if best:base=best[1]
            else:
                mask=rng.choice(odd);support=[1<<i for i in range(n) if mask>>i&1]
                base=rng.sample(support,4) if len(support)>=4 else support+rng.sample([b for b in coord if b not in support],4-len(support))
        elif policy=='active':base=rng.sample(odd,4)
        elif policy=='hybrid':base=rng.sample(odd,4) if rng.random()<.6 else rng.sample(coord,4)
        else:raise ValueError('policy')
        if rank(base)!=4:continue
        ss=xor_space(base)[1:];before=sum(t.get(m,0)&1 for m in ss)
        if before<=7:continue
        choices=[]
        for k in (1,7):
            candidate={**t}
            for m in ss:
                c=(candidate.get(m,0)+k)%8
                if c:candidate[m]=c
                else:candidate.pop(m,None)
            choices.append(candidate)
        t=min(choices,key=lambda a:(sum(k&1 for k in a.values()),len(a),sum(m.bit_count() for m in a)))
        moves.append({'basis':base,'odd_before':before,'odd_after':15-before})
    return t,moves

def graph_code(n,edges,word):
    """CWS graph + classical word (one logical qubit). Unsigned stabilizers
    returned as symplectic X | (Z << n); encoder supplies actual signs.
    """
    adj=[0]*n
    for a,b in edges:adj[a]^=1<<b;adj[b]^=1<<a
    pivot=(word&-word).bit_length()-1;rows=[]
    for i in range(n):
        if i==pivot:continue
        x=(1<<i)^((1<<pivot) if word>>i&1 else 0);z=adj[i]^(adj[pivot] if word>>i&1 else 0);rows.append(x|(z<<n))
    return rows,pivot

def distance_at_least_three(n,rows):
    """Fast discovery filter only; verifier computes actual distance."""
    s=set(xor_space(rows));mask=(1<<n)-1
    singles=[(a,(x<<a)|(z<<(n+a))) for a in range(n) for x,z in ((1,0),(0,1),(1,1))]
    def bad(e):return e not in s and all((((e&mask)&(r>>n)).bit_count()+((e>>n)&(r&mask)).bit_count())%2==0 for r in rows)
    if any(bad(e) for _,e in singles):return False
    return not any(bad(e^f) for (a,e),(b,f) in combinations(singles,2) if a!=b)

def discover_graph_codes(n,seed=0,budget=4096):
    rng=random.Random(seed);pairs=list(combinations(range(n),2));found=[];seen=set()
    for i in range(budget):
        # Randomize graph density and word, independent of any known code graph.
        prob=(.30,.50,.70)[i%3];edges=tuple(e for e in pairs if rng.random()<prob);word=rng.randrange(1,1<<n)
        if (edges,word) in seen:continue
        seen.add((edges,word));rows,pivot=graph_code(n,edges,word)
        if distance_at_least_three(n,rows):found.append({'n':n,'edges':edges,'word':word,'checks':rows,'logical_wire':pivot})
    return {'trials':budget,'distinct':len(seen),'candidates':found}
