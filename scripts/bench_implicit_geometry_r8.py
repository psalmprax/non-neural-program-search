"""Fresh hidden nonlinear laws, independent continuum and rank verification.

Only rational coordinate observations are supplied to the discovery engine.
The oracle parameterizations, coefficients and variable permutation remain
with the evaluator. Large global finite-field rank is a matched exact
algebraic control; local sparse charts use a declared support restriction.
"""
import argparse,json,math,random,time
from pathlib import Path
from fractions import Fraction as Q
import numpy as np
import sympy as sp
from scipy.integrate import solve_ivp
from scientia_x.implicit_geometry import discover,monomials,mod_lift,rank_minor,PRIMES
from scientia_x.implicit_geometry_verify import verify

def model_case(family,seed,width=12):
    rng=random.Random(seed)
    # Eight independent rational controls, four dependent coordinates.
    free=width-4
    a,b,c,d,e,f,g,h=[rng.choice((-3,-2,-1,1,2,3)) for _ in range(8)]
    def structural(u):
        x,y,z,w,v,t,s,j=u[:8]
        if family=="independent":
            r=a*x*y+b*x*x+c
            q=(d*z**3+e*w+f)/(7+g*z*w)
            m=(h*v+t*t)/v
            k=(s*s+j*j+2)
        elif family=="coupled":
            r=a*x*y+b*x*x+c
            q=(d*r*r+e*z+f)/(7+g*r*z)
            m=h*q*w+v*v
            k=(t*t+s)/(9+j*j)
        elif family=="rational_curve":
            r=(1-x*x)/(1+x*x)
            q=2*x/(1+x*x)
            m=(a*y**3+b*z+c)/(7+d*y*z)
            k=e*w*v+f*w*w+g
        elif family=="vector_field":
            r=(a*x+b*x*x)/(7+abs(c)*x*x)
            q=d*y*z+e*y*y+f
            m=(g*w*v+h*v*v)/(9+w*w)
            k=(t*t+s)/(9+j*j)
        else:raise ValueError("family")
        return tuple(u)+(r,q,m,k)
    perm=list(range(width));rng.shuffle(perm)
    def measured(u):
        values=structural(u)
        return tuple(values[i] for i in perm)
    symbols=sp.symbols(f"u0:{free}",real=True)
    truth=measured(symbols)
    # Oracle equations in original variable order, then reorder.
    raw=sp.symbols(f"x0:{width}");x,y,z,w,v,t,s,j=raw[:8]
    r,q,m,k=raw[-4:]
    if family=="independent":
        eq=(r-a*x*y-b*x*x-c,(7+g*z*w)*q-d*z**3-e*w-f,v*m-h*v-t*t,k-s*s-j*j-2)
    elif family=="coupled":
        eq=(r-a*x*y-b*x*x-c,(7+g*r*z)*q-d*r*r-e*z-f,m-h*q*w-v*v,(9+j*j)*k-t*t-s)
    elif family=="rational_curve":
        # r/q relation plus the actual measured latent x. Two quadratic
        # generators define the parametrization, with extra cubic syzygies.
        eq=((1+x*x)*r-1+x*x,(1+x*x)*q-2*x,(7+d*y*z)*m-a*y**3-b*z-c,k-e*w*v-f*w*w-g)
    else:
        eq=((7+abs(c)*x*x)*r-a*x-b*x*x,q-d*y*z-e*y*y-f,(9+w*w)*m-g*w*v-h*v*v,(9+j*j)*k-t*t-s)
    new=sp.symbols(f"z0:{width}");mapping={raw[orig]:new[i] for i,orig in enumerate(perm)}
    eq=tuple(sp.expand(v.xreplace(mapping)) for v in eq)
    assert all(sp.cancel(v.subs(dict(zip(new,truth)),simultaneous=True))==0 for v in eq)
    return measured,new,truth,eq,perm,(a,b,c,d,e,f,g,h)


def observations(measured,free,seed,counts):
    rng=random.Random(seed);seen=set();blocks=[]
    for j,count in enumerate(counts):
        v=[]
        for _ in range(count*30):
            # Independent intervention regimes, no shared observations.
            lo,hi=((-5,5),(6,12),(-16,-7),(18,28))[min(j,3)]
            u=tuple(Q(rng.randint(lo,hi),rng.randint(1,5)) for _ in range(free))
            try:row=measured(u)
            except ZeroDivisionError:continue
            if row in seen or any(max(q.numerator.bit_length(),q.denominator.bit_length())>128 for q in row):continue
            seen.add(row);v.append(row)
            if len(v)==count:break
        if len(v)!=count:raise ValueError("observation generation exhausted")
        blocks.append(v)
    return blocks


def polynomial(record,variables):
    return sp.Add(*(int(c)*sp.prod(x**k for x,k in zip(variables,e)) for e,c in record))


def global_rank(rows,degree,expected_polys,vars):
    terms=monomials(len(vars),degree)
    start=time.perf_counter();p=next(p for p in PRIMES if all(q.denominator%p for row in rows for q in row))
    a=mod_lift(rows,terms,p);rr,cc=rank_minor(a,p)
    rank_time=time.perf_counter()-start
    # Compare independent symbolic polynomial multiples' span with the
    # global finite-degree observed kernel. Equality plus exact continuum
    # substitution certifies completion of the full observed relation space.
    index={e:j for j,e in enumerate(terms)};vectors=[]
    for expr in expected_polys:
        poly=sp.Poly(expr,*vars);d=poly.total_degree()
        if d>degree:continue
        for shift in monomials(len(vars),degree-d):
            row=np.zeros(len(terms),dtype=np.int64)
            for e,c in poly.terms():
                row[index[tuple(x+y for x,y in zip(e,shift))]]=int(c)%p
            vectors.append(row)
    genrank=len(rank_minor(np.array(vectors,dtype=np.int64),p)[1]) if vectors else 0
    return dict(columns=len(terms),rows=len(rows),rank=len(cc),nullity=len(terms)-len(cc),
        generator_multiple_rank=genrank,complete_global_observed_space=(genrank==len(terms)-len(cc)),
        global_rank_seconds=rank_time,prime=p)


def one(family,seed,width,k=3):
    measured,var,truth,expected,perm,coeff=model_case(family,seed,width)
    d=3
    # Small chart discovery: 44 observations cover all scope<=3 degree<=3
    # charts. Global monomial comparator gets >= number of columns.
    n_global=math.comb(width+d,d)+20
    train,adj,fwd,rep=observations(measured,width-4,seed+1000,(n_global,18,18,18))
    small=train[:44]
    start=time.perf_counter();cert=discover(small,degree=d,max_scope=k);discovery_time=time.perf_counter()-start
    start=time.perf_counter();report=verify(cert,small,adjudication=adj,forward=fwd,replication=rep);verification_time=time.perf_counter()-start
    candidates=[polynomial(q,var) for q in cert['generators']]
    admitted=[q for i,q in enumerate(candidates) if report['relations_status'][i]['admitted']]
    # Independent continuum proof via exact rational cancellation of the
    # oracle's unknown-to-proposer parameterization.
    exact=[sp.cancel(q.subs(dict(zip(var,truth)),simultaneous=True))==0 for q in admitted]
    if not all(exact):raise AssertionError("admitted equation failed exact continuum oracle")
    # Independent ideal membership of each planted relation (not merely
    # equality to a string or choice of basis).
    gb=sp.groebner(admitted,*var) if admitted else None
    recovered=[bool(gb is not None and gb.reduce(q)[1]==0) for q in expected]
    base=global_rank(train,d,admitted,var)
    # Same 44 rows, standard global degree-three matrix has at least
    # n_columns - 44 null directions, illustrating finite ambiguity.
    short=global_rank(small,d,admitted,var)
    print(family,seed,'admitted',len(admitted),'oracle',sum(recovered),'global',base['nullity'],base['generator_multiple_rank'],
          'sec',round(discovery_time,3),round(verification_time,3),round(base['global_rank_seconds'],3),flush=True)
    return dict(family=family,seed=seed,width=width,max_scope=k,coordinate_permutation=perm,train_rows=len(small),
        holdout_rows=len(adj)+len(fwd)+len(rep),discovery_seconds=discovery_time,verification_seconds=verification_time,
        oracle_relations=[str(q) for q in expected],discovered=[str(q) for q in admitted],oracle_recovered=recovered,
        continuum_identity_count=sum(exact),certificate=cert,verification=report,global_control=base,short_global_control=short)


def negatives(seed):
    rng=random.Random(seed);seen=set();blocks=[]
    # Independent full-dimensional rational noise-free point cloud: no
    # supported quadratic/cubic identity should pass rank admission.
    for n in (44,18,18,18):
        x=[]
        while len(x)<n:
            r=tuple(Q(rng.randint(-25,25),rng.randint(1,7)) for _ in range(8))
            if r not in seen:seen.add(r);x.append(r)
        blocks.append(x)
    a=discover(blocks[0],degree=3,max_scope=3)
    ar=verify(a,blocks[0],adjudication=blocks[1],forward=blocks[2],replication=blocks[3])
    # Confounded training/validation curve, but held-out intervention
    # breaks the false equality; no relation should be promoted.
    fit=[(Q(i),Q(i),Q(j),Q(k)) for i,j,k in ((rng.randrange(1,30),rng.randrange(1,40),rng.randrange(1,45)) for _ in range(44))]
    adj=[(Q(i),Q(i),Q(i+1),Q(i+2)) for i in range(101,119)]
    fwd=[(Q(i),Q(i+3),Q(i*i),Q(i**3)) for i in range(201,219)]
    rep=[(Q(i),Q(i+7),Q(i*i+1),Q(i**3+3)) for i in range(301,319)]
    b=discover(fit,degree=2,max_scope=2)
    br=verify(b,fit,adjudication=adj,forward=fwd,replication=rep)
    if ar['admitted'] or br['admitted']:raise AssertionError("false positive")
    return dict(full_dimensional=dict(certificate=a,verification=ar),confounded=dict(certificate=b,verification=br))


def trajectory(row,seed):
    # Extract the measured scalar state and derivative (known only to the
    # evaluator here). Compile the discovered implicit equation to a rate
    # by independent symbolic differentiation and compare fresh trajectories.
    perm=row['coordinate_permutation'];width=row['width']
    xi=perm.index(0);yi=perm.index(width-4)
    vars=sp.symbols(f"z0:{width}")
    target=next((polynomial(q,vars) for q in row['certificate']['generators']
                 if polynomial(q,vars).free_symbols=={vars[xi],vars[yi]}),None)
    if target is None:raise AssertionError("missing rate relation")
    x,y=vars[xi],vars[yi];a=sp.diff(target,y);b=target.subs(y,0)
    assert sp.diff(a,y)==0
    rate=sp.cancel(-b/a);truth,_vars,expressions,expected,_,_=model_case("vector_field",seed,width)
    expected_rel=next(q for q in expected if q.free_symbols=={x,y})
    expected_rate=sp.cancel(-expected_rel.subs(y,0)/sp.diff(expected_rel,y))
    assert sp.cancel(rate-expected_rate)==0
    f=sp.lambdify(x,rate,"numpy");g=sp.lambdify(x,expected_rate,"numpy")
    rng=random.Random(seed+33);errs=[]
    for _ in range(12):
        initial=rng.uniform(-2,2);times=np.linspace(0,2,61)
        sol=solve_ivp(lambda t,z:[float(f(z[0]))],(0,2),[initial],t_eval=times,rtol=1e-10,atol=1e-12)
        ref=solve_ivp(lambda t,z:[float(g(z[0]))],(0,2),[initial],t_eval=times,rtol=1e-10,atol=1e-12)
        if not sol.success or not ref.success:raise AssertionError("integration failed")
        errs.append(float(np.max(abs(sol.y-ref.y))))
    return dict(rate=str(rate),trajectories=12,points_per_trajectory=61,max_abs_error=max(errs),domain="synthetic exact rational vector field; denominator nonzero on real x")


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);p.add_argument('--cases',type=int,default=3);a=p.parse_args()
    rows=[]
    for j,family in enumerate(("independent","coupled","rational_curve","vector_field")):
        for i in range(a.cases):
            seed=924501+100*j+i;width=12 if i%2==0 else 13
            row=one(family,seed,width)
            if family=="vector_field":row['trajectory_check']=trajectory(row,seed)
            rows.append(row)
            a.out.write_text(json.dumps(dict(scope="fresh synthetic nonlinear laws, rank certificates and exact continuum oracle",rows=rows),indent=2)+'\n')
    neg=negatives(836510)
    a.out.write_text(json.dumps(dict(scope="Known-to-evaluator synthetic laws, blind local discovery, separate evidence blocks",rows=rows,negative_controls=neg),indent=2)+'\n')

if __name__=="__main__":main()
