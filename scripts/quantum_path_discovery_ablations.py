"""Matched amplitude ablation: same affine compiler, exact Gray-code sum.

Gray-code phase enumeration is a bounded reference, not a naive full
statevector simulation. It toggles one free variable per assignment and
updates only incident monomials; the adaptive solver uses the same restricted
phase polynomial but discovers factors and Gauss cancellations.
"""
import argparse,json,random,time
from pathlib import Path
from scientia_x.quantum_path_discovery import compile_circuit,solve_affine,subst,bits,zeta,radd,ZERO

def gray_query(c,index,max_free=18):
    eq=[(m,(index>>j&1)^a) for j,(m,a) in enumerate(c.outputs)]
    solution=solve_affine(c.hadamards,eq)
    if solution is None:return ZERO,0
    active,mapping=solution;p=subst(c.phase,mapping,c.term_budget);vs=tuple(bits(active))
    if len(vs)>max_free:raise ValueError('enumerator free path cap')
    incident={j:[] for j in vs}
    for m,coef in p.items():
        for j in bits(m):incident[j].append((m,coef))
    x=0;phase=p.get(0,0);count=[0]*8;count[phase]+=1
    for i in range(1,1<<len(vs)):
        j=vs[(i&-i).bit_length()-1];old=x;x^=1<<j
        for m,k in incident[j]:
            before=(old&m)==m;after=(x&m)==m
            if before!=after:phase=(phase+(k if after else -k))%8
        count[phase]+=1
    out=ZERO
    for k,num in enumerate(count):
        out=radd(out,tuple(a*num for a in zeta(k)))
    return out,1<<len(vs)

def study(seed):
    r=random.Random(seed);rows=[]
    for n in (8,12,16):
        for family in ('product_interference','connected_clifford','local_ccz'):
            before=[('H',i) for i in range(n)]
            middle={'product_interference':[('P8',i,r.choice((1,3,5,7))) for i in range(n)],
                'connected_clifford':[('CZ',i,i+1) for i in range(n-1)]+[('S',i) for i in range(0,n,3)],
                'local_ccz':[('CCZ',i,i+1,i+2) for i in range(0,n-2,3)]}[family]
            g=before+middle+[('H',i) for i in range(n)]
            q=r.getrandbits(n);t=time.perf_counter();c=compile_circuit(n,g);compile_seconds=time.perf_counter()-t
            a=time.perf_counter();exact=c.amplitude(q);adaptive_seconds=time.perf_counter()-a
            a=time.perf_counter();control,num=gray_query(c,q);gray_seconds=time.perf_counter()-a
            if exact.numerator!=control:raise AssertionError('exact gray sum disagreement')
            rows.append({'family':family,'qubits':n,'gates':g,'basis_query':q,'compile_seconds':compile_seconds,
                'adaptive_seconds':adaptive_seconds,'gray_seconds':gray_seconds,'gray_assignments':num,
                'adaptive_stats':exact.stats,'numerator':exact.numerator,'sqrt2_denominator_power':exact.hadamards,
                'exact_equal':True})
    return {'scope':'Same restricted polynomial, exact adaptive query vs bounded incremental Gray-code enumeration; not arbitrary dense simulator comparison','seed':seed,'rows':rows}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--seed',type=int,default=91921);a=p.parse_args()
    r=study(a.seed);a.out.write_text(json.dumps(r,separators=(',',':'))+'\n')
    print([(x['family'],x['qubits'],round(x['gray_seconds']/x['adaptive_seconds'],2)) for x in r['rows']])
