"""Reproducible held-out path-sum benchmark with APEDP independent exact ring.

Exponential dense reference only runs at small widths. Large structured
answers are independently calculated by APEDP block/GHZ/graph references or
the closed form Walsh transform of an even path graph. No all-outcomes claim.
"""
import argparse,hashlib,json,random,time
from pathlib import Path
from apedp_dyn.vqc_exact_oracle import (DenseExact,ProductBlocksOracle,GHZOracle,
    DiagonalGraphOracle,Exact,ONE,omega,cyclo_sqrt_den_to_exact)
from scientia_x.quantum_path_discovery import compile_circuit,ResourceLimit
import scientia_x.quantum_path_discovery as solver_source
import apedp_dyn.vqc_exact_oracle as oracle_source

def timed(f):
    a=time.perf_counter();v=f();return v,time.perf_counter()-a

def digest(data):return hashlib.sha256(json.dumps(data,separators=(',',':'),sort_keys=True).encode()).hexdigest()

def ring(q):return cyclo_sqrt_den_to_exact(q.numerator,q.hadamards)

def query_row(c,mode,arg,oracle):
    call={'amplitude':c.amplitude,'marginal':c.marginal,'pauli':c.pauli}[mode]
    q,elapsed=timed(lambda:call(arg));want,ref=timed(oracle);got=ring(q)
    if got!=want:raise AssertionError((mode,arg,got,want))
    return {'mode':mode,'query':arg,'raw_numerator':q.numerator,'sqrt2_denominator_power':q.hadamards,
            'exact_reference':want.as_json(),'exact_equal':True,'query_seconds':elapsed,'reference_query_seconds':ref,
            'stats':q.stats}

def new_case(name,n,g,seed,initial=0):
    c,t=timed(lambda:compile_circuit(n,g,initial_basis=initial))
    row={'family':name,'seed':seed,'qubits':n,'gates':g,'gate_sha256':digest(g),'gate_count':len(g),
         'compile_seconds':t,'initial_basis':initial,'phase_terms':len(c.phase),'path_variables':c.hadamards,
         'packed_representation_payload_estimate_bytes':c.packed_payload_bytes(),
         'dense_complex128_equivalent_bytes':16*(1<<n),'queries':[]}
    return c,row

def small_panel(seed):
    r=random.Random(seed);results=[]
    for n in range(1,6):
        for trial in range(30):
            g=[]
            for _ in range(20):
                op=r.choice(['H','X','Y','S','T','TDG','SDG','Z','P8']+(['CNOT','CZ','SWAP'] if n>1 else [])+(['CCX','CCZ'] if n>2 else []))
                k=3 if op in ('CCX','CCZ') else 2 if op in ('CNOT','CZ','SWAP') else 1
                g.append((op,*r.sample(range(n),k),*([r.randrange(8)] if op=='P8' else [])))
            initial=r.randrange(1<<n)
            c,row=new_case('heldout_dense_mixed',n,g,[seed,n,trial],initial=initial)
            o,t=timed(lambda:DenseExact(n,initial).run(g));row['reference_build_seconds']=t
            for x in range(1<<n):row['queries'].append(query_row(c,'amplitude',x,lambda x=x:o.amplitude(x)))
            for _ in range(4):
                w=sorted(r.sample(range(n),r.randrange(n+1)));label=r.randrange(1<<len(w));assign={i:(label>>k)&1 for k,i in enumerate(w)}
                row['queries'].append(query_row(c,'marginal',assign,lambda w=w,label=label:o.marginal(w)[label]))
                p=[(i,r.choice(('X','Y','Z','I'))) for i in r.sample(range(n),r.randrange(n+1))]
                row['queries'].append(query_row(c,'pauli',p,lambda p=p:o.pauli(p)))
            results.append(row)
    return results

def path_q(x,n):return (x&(x>>1)).bit_count()%2

def path_inverse(s,n):
    # A parity adjacency matrix of the open path. n even makes it invertible.
    for a0 in (0,1):
        a=[a0,s&1]
        for j in range(1,n-1):a.append(((s>>j)&1)^a[-2])
        if a[n-2]==(s>>(n-1)&1):return sum(x<<j for j,x in enumerate(a))
    raise AssertionError('even path adjacency must be invertible')

def path_phase_pauli(p,n,path_order):
    local={j:i for i,j in enumerate(path_order)}
    p=[(local[j],s) for j,s in p]
    f=sum(1<<q for q,s in p if s in ('X','Y'));z=sum(1<<q for q,s in p if s in ('Y','Z'))
    y=path_inverse(f,n);ny=sum(s=='Y' for q,s in p)
    if y!=z:return Exact((0,0,0,0))
    return omega(2*ny+4*path_q(y,n))

def large_panel(seed):
    results=[]
    for n in (64,128):
        r=random.Random(seed+n)
        # Entangled disjoint 4-wire blocks, permuted globally, not a contiguous
        # tensor shortcut visible in the source gate ordering.
        blocks=[]
        for _ in range(n//4):
            g=[('H',i) for i in range(4)]+[('P8',i,r.randrange(8)) for i in range(4)]
            g += [('CCZ',*r.sample(range(4),3)),('CCX',*r.sample(range(4),3)),('H',r.randrange(4)),('CNOT',*r.sample(range(4),2)),('Y',r.randrange(4))]
            blocks.append((4,g))
        o,t=timed(lambda:ProductBlocksOracle(blocks))
        perm=list(range(n));r.shuffle(perm);inv={v:j for j,v in enumerate(perm)}
        g=[(a[0],*[perm[q] for q in a[1:-1]],a[-1]) if a[0]=='P8' else (a[0],*[perm[q] for q in a[1:]]) for a in o.circuit()]
        c,row=new_case('permuted_entangled_blocks',n,g,seed+n);row['reference_build_seconds']=t
        for trial in range(3):
            local=sum(r.choice([j for j in range(1<<s.n) if any(s.amplitude(j).c)])<<off for off,s in o.blocks)
            x=sum((local>>j&1)<<perm[j] for j in range(n))
            row['queries'].append(query_row(c,'amplitude',x,lambda local=local:o.amplitude(local)))
            w=r.sample(range(n),8);label=r.randrange(1<<8);assign={j:(label>>k)&1 for k,j in enumerate(w)}
            row['queries'].append(query_row(c,'marginal',assign,lambda w=w,label=label:o.marginal([inv[j] for j in w])[label]))
            p=[(j,r.choice(('X','Y','Z'))) for j in r.sample(range(n),8)]
            row['queries'].append(query_row(c,'pauli',p,lambda p=p:o.pauli([(inv[j],s) for j,s in p])))
        results.append(row)
        # Connected even path graph with a randomized physical ordering and
        # final H layer. Invertible adjacency => flat Walsh spectrum;
        # independent sign formula from x -> x + A^-1 s.
        perm=list(range(n));r.shuffle(perm)
        g=[('H',i) for i in range(n)]+[('CZ',a,b) for a,b in zip(perm,perm[1:])]+[('H',i) for i in range(n)]
        c,row=new_case('connected_permuted_postH_path',n,g,seed+n)
        for trial in range(3):
            s=r.getrandbits(n);x=sum((s>>j&1)<<perm[j] for j in range(n))
            a=path_inverse(s,n);expected=Exact(((-1)**path_q(a,n),0,0,0),n//2)
            row['queries'].append(query_row(c,'amplitude',x,lambda expected=expected:expected))
            w=r.sample(range(n),8);label=r.randrange(1<<8);assign={j:(label>>k)&1 for k,j in enumerate(w)}
            row['queries'].append(query_row(c,'marginal',assign,lambda:Exact(ONE,8)))
            z=r.getrandbits(n);f=((z<<1)^(z>>1))&((1<<n)-1)
            p=[(perm[j],'Y' if (f>>j&1) and (z>>j&1) else 'X' if f>>j&1 else 'Z') for j in range(n) if (f|z)>>j&1]
            row['queries'].append(query_row(c,'pauli',p,lambda p=p:path_phase_pauli(p,n,perm)))
        results.append(row)
        # Random dense diagonal graph with odd phases, full support and
        # genuinely nonlocal dependencies; APEDP closed-form control.
        edges=[tuple(r.sample(range(n),2)) for _ in range(4*n)];phases=[r.randrange(8) for _ in range(n)]
        o=DiagonalGraphOracle(n,edges,phases);g=o.circuit()
        c,row=new_case('heldout_nonaligned_diagonal_graph',n,g,seed+n)
        for trial in range(3):
            x=r.getrandbits(n)
            row['queries'].append(query_row(c,'amplitude',x,lambda x=x:o.amplitude(x)))
            w=r.sample(range(n),8);label=r.randrange(1<<8);assign={j:(label>>k)&1 for k,j in enumerate(w)}
            row['queries'].append(query_row(c,'marginal',assign,lambda w=w,label=label:o.marginal(w)[label]))
            p=[(j,r.choice(('X','Y','Z'))) for j in r.sample(range(n),8)]
            row['queries'].append(query_row(c,'pauli',p,lambda p=p:o.pauli(p)))
        results.append(row)
        # Long-range GHZ branch support is recognized as linear constraints.
        o=GHZOracle(n,r.randrange(8));c,row=new_case('heldout_ghz',n,o.circuit(),seed+n)
        for x in (0,(1<<n)-1,1):
            row['queries'].append(query_row(c,'amplitude',x,lambda x=x:o.amplitude(x)))
        for label in (0,255,1):
            w=r.sample(range(n),8);assign={j:(label>>k)&1 for k,j in enumerate(w)}
            row['queries'].append(query_row(c,'marginal',assign,lambda w=w,label=label:o.marginal(w)[label]))
        p=[(j,'X') for j in range(n)]
        row['queries'].append(query_row(c,'pauli',p,lambda:o.pauli(p)))
        results.append(row)
    return results

def negatives(seed):
    r=random.Random(seed);n=24
    g=[('H',i) for i in range(n)]+[('T',i) for i in range(n)]+[('CCZ',*r.sample(range(n),3)) for _ in range(40)]+[('H',i) for i in range(n)]
    c,row=new_case('negative_connected_nonlinear',n,g,seed)
    t=time.perf_counter()
    try:
        c.amplitude(0,branch_budget=100)
    except ResourceLimit as e:
        row['amplitude_rejected']={'reason':str(e),'branch_budget':100,'seconds':time.perf_counter()-t}
    else:raise AssertionError('negative exceeded expected admission')
    # A different aggregate can be much easier without claiming exact control
    # at this width: preserve raw result and route work, not an external proof.
    q,elapsed=timed(lambda:c.marginal({i:0 for i in range(4)},branch_budget=100))
    row['internal_marginal_only']={'raw_numerator':q.numerator,'sqrt2_denominator_power':q.hadamards,'query_seconds':elapsed,'stats':q.stats,'independent_large_reference':False}
    return row

def main(seed):
    a=small_panel(seed);b=large_panel(seed+101)
    return {'solver_sha256':hashlib.sha256(Path(solver_source.__file__).read_bytes()).hexdigest(),'oracle_sha256':hashlib.sha256(Path(oracle_source.__file__).read_bytes()).hexdigest(),'scope':'Exact selected amplitudes, marginal probabilities and Pauli expectation queries. No full vector for large cases, no hardware or quantum-advantage claim.',
            'small_cases':a,'large_cases':b,'negative':negatives(921),
            'summary':{'small_circuits':len(a),'large_circuits':len(b),'small_exact_queries':sum(len(x['queries']) for x in a),'large_exact_queries':sum(len(x['queries']) for x in b)}}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--seed',type=int,default=418210);a=p.parse_args()
    r=main(a.seed);a.out.write_text(json.dumps(r,separators=(',',':'))+'\n');print(r['summary'])
