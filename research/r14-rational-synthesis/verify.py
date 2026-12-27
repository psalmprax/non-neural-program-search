"""Independent exact certificate checker: no imports from discovery solver.
Checks all grammar templates via linear-combination witnesses or complete
affine solution spaces; exact cross-polynomial functional quotient.
"""
from fractions import Fraction as Q
import itertools,json,hashlib
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
ROOT=Path(__file__).resolve().parent
M=[(0,0),(1,0),(0,1),(2,0),(1,1),(0,2),(2,1),(1,2)]
GRAMMAR=set((a,b,d) for a,b in itertools.combinations(range(8),2) for d in (1,2,3,4,5))
def mon(p,i):return p[0]**M[i][0]*p[1]**M[i][1]
def vfield(st,w,p):
    a,b,d=st;den=1+w[2]*mon(p,d)
    if den==0:return None
    return (w[0]*mon(p,a)+w[1]*mon(p,b))/den
def coeffs(st,w,constant):
    a,b,d=st
    return [(M[a],w[0]),(M[b],w[1])],[((0,0),Q(constant)),(M[d],w[2])]
def equivalent(s,w,t,v,constant_v=1):
    a,b=coeffs(s,w,1);c,d=coeffs(t,v,constant_v)
    # Independent convolution with signed coefficient contributions.
    terms={}
    for P,R,sign in ((a,d,1),(c,b,-1)):
        for (i,j),x in P:
            for (k,l),y in R:terms[i+k,j+l]=terms.get((i+k,j+l),Q(0))+sign*x*y
    return all(x==0 for x in terms.values())
def determinant(A):
    if not A:return Q(1)
    n=len(A);ans=Q(0)
    for p in itertools.permutations(range(n)):
        inv=sum(p[i]>p[j] for i in range(n) for j in range(i+1,n))
        prod=Q((-1)**inv)
        for i,j in enumerate(p):prod*=A[i][j]
        ans+=prod
    return ans
def rank(A):
    if not A:return 0
    for k in range(min(len(A),len(A[0])),0,-1):
        for ir in itertools.combinations(range(len(A)),k):
            for ic in itertools.combinations(range(len(A[0])),k):
                if determinant([[A[i][j] for j in ic] for i in ir]):return k
    return 0
def qpair(p):return tuple(map(Q,p))
def check(case):
    c=case['certificate'];obs=[(qpair(p),Q(t)) for p,t in c['observations']];ch=[(qpair(p),Q(t)) for p,t in c['challenge']]
    truth=tuple(case['truth_structure']);tw=list(map(Q,case['truth_coefficients']));mode=case['mode']
    # Audit synthetic observations independently including alias controls.
    if mode=='outside':
        poss=[i for i in range(8) if i not in truth[:2] and all(vfield(truth,tw,p)+Q(2,7)*mon(p,i)==t for p,t in obs+ch)]
        assert poss
    elif mode=='alias':
        for p,t in obs+ch:
            x=p[0];prod=Q(1)
            for a in [-1,Q(-1,2),0,Q(1,2),1]:prod*=x-a
            assert vfield(truth,tw,p)+prod/7==t
    else:
        assert all(vfield(truth,tw,p)==t for p,t in obs+ch)
    assert set(tuple(h['st']) for h in c['structures'])==GRAMMAR and len(c['structures'])==len(GRAMMAR)
    fixed=[];unresolved=[];quotients=0;counts={}
    for h in c['structures']:
        s=tuple(h['st']);a,b,d=s
        A=[[mon(p,a),mon(p,b),-v*mon(p,d)] for p,v in obs];B=[v for p,v in obs]
        status=h['status'];counts[status]=counts.get(status,0)+1
        if status in ('inconsistent','pole'):
            u=list(map(Q,h['witness']));assert len(u)==len(obs)
            z=[sum(u[i]*A[i][j] for i in range(len(u))) for j in range(3)];rhs=sum(u[i]*B[i] for i in range(len(u)))
            if status=='inconsistent':assert z==[0,0,0] and rhs!=0
            else:
                p=qpair(h['point']);assert p in [x for x,v in obs] and z==[0,0,mon(p,d)] and rhs==-1
            continue
        assert status=='consistent'
        w=list(map(Q,h['base']));null=[list(map(Q,v)) for v in h['null']]
        assert len(w)==3 and all(len(v)==3 for v in null)
        assert all(sum(a*b for a,b in zip(row,w))==v for row,v in zip(A,B))
        assert all(sum(a*b for a,b in zip(row,v))==0 for row in A for v in null)
        assert rank(A)+len(null)==3 and rank(null)==len(null)
        assert all(vfield(s,w,p)==t for p,t in obs)
        is_fixed=all(equivalent(s,w,s,v,0) for v in null)
        assert is_fixed==h['fixed']
        if not is_fixed:unresolved.append((s,w));continue
        if null:quotients+=1
        if not any(equivalent(s,w,t,v) for t,v in fixed):fixed.append((s,w))
    status='none' if not fixed and not unresolved else 'unique' if len(fixed)==1 and not unresolved else 'ambiguous'
    if status=='unique':
        s,w=fixed[0]
        if any(vfield(s,w,p)!=t for p,t in ch):status='challenge_rejected'
        else:
            assert case['accepted']
            if mode in ('in','ambiguous'):assert equivalent(s,w,truth,tw)
            else:raise AssertionError('false acceptance')
    assert status==c['status']==case['status']
    if case['correct']:assert status=='unique' and mode=='in'
    return {'status':status,'mislabeled_ambiguous_unique_truth':int(mode=='ambiguous' and status=='unique'),'quotient_resolved':quotients,'proof_rows':len(GRAMMAR),'template_statuses':counts}
def check_all():
    r=json.loads((ROOT/'receipt.json').read_text());cases=json.loads((ROOT/'test-cases.json').read_text())[r['selected_policy']]+json.loads((ROOT/'negative-cases.json').read_text())
    extra=[]
    if (ROOT/'continuous-cases.json').exists():
        extra+=json.loads((ROOT/'continuous-cases.json').read_text())['kronecker']+json.loads((ROOT/'continuous-negative.json').read_text())
    if (ROOT/'fresh-cases.json').exists():
        extra+=json.loads((ROOT/'fresh-cases.json').read_text())['full_kronecker']
        for f in ('fresh-negative.json','fresh-replication.json','fresh-repair.json'):extra+=json.loads((ROOT/f).read_text())
    if (ROOT/'explicit-ambiguity-controls.json').exists():
        extra+=json.loads((ROOT/'explicit-ambiguity-controls.json').read_text())
    cases+=extra
    out=[check(c) for c in cases];numerical=[]
    for c in (x for x in cases if x['correct']):
        truth=tuple(c['truth_structure']);tw=list(map(Q,c['truth_coefficients']));s=tuple(c['recovered']['st']);w=list(map(Q,c['recovered']['w']))
        # Independent floating ODE trajectory check (not claim of physical experiment).
        def rhs(st,co):
            a,b,d=st;u,v,h=map(float,co)
            def f(t,z):
                x,y=z
                def B(i):return x**M[i][0]*y**M[i][1]
                return [.1*y,(u*B(a)+v*B(b))/(1+h*B(d))]
            return f
        init=np.array([.17,-.21]);pts=np.linspace(0,.3,13)
        A=solve_ivp(rhs(truth,tw),(0,.3),init,t_eval=pts,rtol=1e-10,atol=1e-12)
        B=solve_ivp(rhs(s,w),(0,.3),init,t_eval=pts,rtol=1e-10,atol=1e-12)
        assert A.success and B.success
        err=float(abs(A.y-B.y).max());assert err<1e-8;numerical.append(err)
    report={'certificates':len(out),'exact_template_certificates':sum(x['proof_rows'] for x in out),'accepted':sum(x['status']=='unique' for x in out),'rejected_or_abstained':sum(x['status']!='unique' for x in out),'quotient_resolved_parameter_ambiguous_templates':sum(x['quotient_resolved'] for x in out),'original_mislabeled_ambiguous_controls_exact_truth_recovered':sum(x['mislabeled_ambiguous_unique_truth'] for x in out),'independent_ode_trajectories':len(numerical),'max_ode_trajectory_error':max(numerical,default=0),'verification':'independent exact determinant rank, witness linear combinations, nullspace completeness, signed polynomial cross-convolution, challenge values and synthetic truth re-evaluated. No solver imports.'}
    (ROOT/'verification.json').write_text(json.dumps(report,indent=2)+'\n');print(report,flush=True)
if __name__=='__main__':check_all()
