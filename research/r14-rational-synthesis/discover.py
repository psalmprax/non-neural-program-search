"""Exact projective-nullspace discovery of sparse nonlinear rational vector fields.
All coefficients unrestricted rational; grammar bounds support, NOT coefficient list.
"""
from fractions import Fraction as F
import itertools,math,json,hashlib
import numpy as np
from functools import lru_cache
from collections import Counter
MON=((0,0),(1,0),(0,1),(2,0),(1,1),(0,2),(2,1),(1,2))
DEN=(1,2,3,4,5)
STRUCTURES=tuple((a,b,d) for a,b in itertools.combinations(range(len(MON)),2) for d in DEN)
GRID=tuple((F(a,2),F(b,2)) for a in range(-2,3) for b in range(-2,3))
G=np.array([[float(x),float(y)] for x,y in GRID])
@lru_cache(maxsize=2048)
def basis(p):
    x,y=p;return tuple(x**a*y**b for a,b in MON)
BASIS=tuple(basis(p) for p in GRID)
def row(st,p,value):
    a,b,d=st;v=basis(p);t=F(value)
    return [v[a],v[b],-t*v[d],t]
def rref(rows):
    # exact elimination with explicit linear-combination witnesses.
    R=[list(map(F,r)) for r in rows];n=len(R);U=[[F(i==j) for j in range(n)] for i in range(n)]
    piv=[];k=0
    for j in range(3):
        q=next((i for i in range(k,n) if R[i][j]),None)
        if q is None:continue
        R[k],R[q]=R[q],R[k];U[k],U[q]=U[q],U[k]
        f=R[k][j];R[k]=[v/f for v in R[k]];U[k]=[v/f for v in U[k]]
        for i in range(n):
            if i==k or not R[i][j]:continue
            f=R[i][j];R[i]=[x-f*y for x,y in zip(R[i],R[k])];U[i]=[x-f*y for x,y in zip(U[i],U[k])]
        piv.append(j);k+=1
        if k==n:break
    for i,r in enumerate(R):
        if not any(r[:3]) and r[3]:return {'status':'inconsistent','witness':U[i]}
    base=[F(0)]*3
    for i,j in enumerate(piv):base[j]=R[i][3]
    null=[]
    for j in range(3):
        if j in piv:continue
        v=[F(0)]*3;v[j]=F(1)
        for i,k in enumerate(piv):v[k]=-R[i][j]
        null.append(v)
    return {'status':'consistent','base':base,'null':null,'pivots':piv,'R':R,'U':U}
def polys(st,w,constant=True):
    a,b,d=st;N={MON[a]:F(w[0]),MON[b]:F(w[1])};D={(0,0):F(int(constant)),MON[d]:F(w[2])}
    return {k:v for k,v in N.items() if v},{k:v for k,v in D.items() if v}
def multiply(a,b):
    v={}
    for (i,j),x in a.items():
        for (k,l),y in b.items():v[i+k,j+l]=v.get((i+k,j+l),F(0))+x*y
    return {k:x for k,x in v.items() if x}
def eqfunc(a,b):return multiply(a[0],b[1])==multiply(b[0],a[1])
def rational_eval(st,w,p):
    a,b,d=st;v=basis(p);de=1+w[2]*v[d]
    if not de:return None
    return (w[0]*v[a]+w[1]*v[b])/de
def fixed_function(st,base,null):
    P=polys(st,base)
    return all(eqfunc(P,polys(st,v,False)) for v in null)
def solve(st,obs):
    rs=[row(st,p,t) for p,t in obs];h=rref(rs);h['st']=st
    if h['status']!='consistent':return h
    base,null=h['base'],h['null']
    # reject a support whose denominator is forced zero at ANY admitted datum:
    # project e2*phi(d) into row span, export a row-combination witness.
    for p,t in obs:
        d=basis(p)[st[2]]
        if 1+base[2]*d==0 and all(v[2]*d==0 for v in null):
            u=[F(0)]*len(rs)
            for i,j in enumerate(h['pivots']):
                if j==2:u=[d*x for x in h['U'][i]]
            assert all(sum(u[i]*rs[i][j] for i in range(len(rs)))==([F(0),F(0),d][j]) for j in range(3))
            assert sum(u[i]*rs[i][3] for i in range(len(rs)))==-1
            return {'st':st,'status':'pole','point':p,'witness':u}
    # choose a rational representative with denominator nonzero on every observation.
    if any(rational_eval(st,base,p) is None for p,t in obs):
        for k in range(1,2*len(obs)+8):
            w=[base[j]+sum(F(k)**(i+1)*v[j] for i,v in enumerate(null)) for j in range(3)]
            if all(rational_eval(st,w,p) is not None for p,t in obs):base=w;break
        else:raise RuntimeError('failed finite hyperplane avoidance')
        h['base']=base
    h['fixed']=fixed_function(st,base,null)
    return h
def hypotheses(obs,structures=STRUCTURES):
    return [solve(st,obs) for st in structures]
def equivalence_classes(hs):
    fixed=[];unresolved=[];buckets={};exceptional=[]
    # Safe hash filter: distinct finite sampled values prove inequivalence;
    # every colliding pair uses exact cross-polynomial equality. Pole-bearing
    # reps compare to all classes (removable singularities can differ).
    probes=((F(17,19),F(-11,23)),(F(-13,29),F(19,31)),(F(23,37),F(7,41)))
    for h in hs:
        if h['status']!='consistent':continue
        if not h['fixed']:unresolved.append(h);continue
        p=polys(h['st'],h['base']);key=tuple(rational_eval(h['st'],h['base'],q) for q in probes)
        inds=range(len(fixed)) if None in key else buckets.get(key,[])+exceptional
        if any(eqfunc(p,fixed[i][0]) for i in inds):continue
        idx=len(fixed);fixed.append((p,h))
        if None in key:exceptional.append(idx)
        else:buckets.setdefault(key,[]).append(idx)
    return [h for _,h in fixed],unresolved
def projection(h,v):
    # all coefficients in affine space -> project numerator/denominator linear
    # forms at this point; proportional forms mean response is fixed even if coeff ambiguous.
    a,b,d=h['st'];w=h['base'];n0=w[0]*v[a]+w[1]*v[b];d0=1+w[2]*v[d]
    n=[n0];de=[d0]
    for w in h['null']:
        n.append(w[0]*v[a]+w[1]*v[b]);de.append(w[2]*v[d])
    pivot=next((i for i,x in enumerate(de) if x),None)
    if pivot is None:return 'pole',None
    if all(n[j]*de[pivot]==n[pivot]*de[j] for j in range(len(n))):return 'fixed',n[pivot]/de[pivot]
    return 'free',None
def reduced_model_status(hs):
    fixed,free=equivalence_classes(hs)
    return ('none',None) if not fixed and not free else ('unique',fixed[0]) if len(fixed)==1 and not free else ('ambiguous',None)
def serialize(obj):
    if isinstance(obj,F):return str(obj)
    if isinstance(obj,dict):return {k:serialize(v) for k,v in obj.items() if k not in ('R','U','pivots')}
    if isinstance(obj,(tuple,list)):return [serialize(v) for v in obj]
    if isinstance(obj,np.integer):return int(obj)
    return obj
def cert(obs,hs,challenge):
    status,h=reduced_model_status(hs)
    if status=='unique' and any(rational_eval(h['st'],h['base'],p)!=t for p,t in challenge):status='challenge_rejected'
    return serialize({'status':status,'observations':obs,'challenge':challenge,'structures':hs,'selected':h})
def action_features(hs,obs,noisy,available):
    fixed,free=equivalence_classes(hs);H=fixed+free
    n=len(H)
    if not n:return np.empty((0,18)),[],[]
    #: noisy pilots only soft prior; exact survivor membership never comes from noisy fits.
    weights=[]
    for h in H:
        z=0.
        for p,t,s in noisy:
            v=rational_eval(h['st'],h['base'],p)
            z+=math.log1p(((float(v)-t)/s)**2) if v is not None else 8
        weights.append(max(.005,math.exp(-min(20,z)/(max(1,len(noisy))))))
    W=np.array(weights);W/=W.sum()
    last=np.array([[float(a),float(b)] for (a,b),_ in obs])
    x=[];details=[];qs=[]
    for qi in available:
        p=GRID[qi];v=BASIS[qi];proj=[projection(h,v) for h in H]
        freq=Counter(z for k,z in proj if k=='fixed');qweights={}
        nf=0;pf=0.;poles=0
        for (k,z),w in zip(proj,W):
            if k=='fixed':qweights[z]=qweights.get(z,0.)+w
            elif k=='free':nf+=1;pf+=w
            else:poles+=1
        fixed_mass=sum(qweights.values());entropy=-sum(w*math.log(max(w,1e-30)) for w in qweights.values())
        worst=(nf+max(freq.values(),default=0))/n
        # exact fixed response buckets, free projected families decrease a degree.
        exp_surv=nf/n+sum(c*c for c in freq.values())/n**2
        weighted_surv=pf+sum(w*w for w in qweights.values())
        values=np.array([float(z) for z in freq]) if freq else np.zeros(1)
        vv=np.clip(values,-30,30)
        xx,yy=map(float,p);dist=float(np.min(np.linalg.norm(last-G[qi],axis=1))) if len(last) else 1.
        feats=[xx,yy,xx*yy,xx*xx,yy*yy,dist/3,
               math.log1p(n)/6,len(free)/n,nf/n,poles/n,
               math.log1p(len(freq))/6,entropy/6,1-worst,1-exp_surv,1-weighted_surv,
               float(np.std(vv))/30, float(np.mean(abs(vv)))/30,
               len(noisy)/6]
        x.append(feats);details.append({'proj':proj,'n':n,'free':nf,'worst':worst,'expected':exp_surv,'weighted':weighted_surv,'entropy':entropy,'distance':dist,'qi':qi})
        qs.append(qi)
    return np.array(x,float),details,qs
def target_utilities(details,oracle):
    out=[]
    for d in details:
        t=oracle(GRID[d['qi']]);n=d['n']
        if t is None:out.append(-1.);continue
        # Elimination plus a smaller credit for one exact independent constraint
        # on an unresolved projected family. It is an action-training label only.
        elimin=sum(k=='pole' or (k=='fixed' and z!=t) for k,z in d['proj'])
        out.append((elimin+.25*d['free'])/n)
    return np.array(out)
