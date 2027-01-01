"""Finite prime-power joint eigenspace certificates, not global reciprocity."""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from hashlib import sha256
import json
from math import gcd,isqrt
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .core import EvidenceLedger

SCHEMA = "scientia-x.integral-joint-action.v1"
MAX_ROWS = 256
MAX_DIMENSION = 64
MAX_PRIME = 65521
MAX_INTEGER_BITS = 4096

Matrix=tuple[tuple[int,...],...]
Vector=tuple[int,...]

def identity(n:int)->Matrix:
    return tuple(tuple(int(i==j) for j in range(n)) for i in range(n))

def matmul(a:Matrix,b:Matrix,q:int)->Matrix:
    return tuple(tuple(sum(x*y for x,y in zip(row,col))%q for col in zip(*b)) for row in a)

def mv(a:Matrix,b:Vector,q:int)->Vector:
    return tuple(sum(x*y for x,y in zip(row,b))%q for row in a)

def prime_power(p:int,k:int)->int:
    if type(p) is not int or not 2 <= p <= MAX_PRIME or any(p%i==0 for i in range(2,isqrt(p)+1)) or type(k) is not int or not 1<=k<=8:
        raise ValueError("prime and exponent 1..8 required")
    return p**k

def matrix(rows)->Matrix:
    if not isinstance(rows,(list,tuple)) or not 1<=len(rows)<=MAX_ROWS or any(not isinstance(r,(list,tuple)) or not 1<=len(r)<=MAX_ROWS for r in rows):
        raise ValueError("matrix row budget or type invalid")
    a=tuple(tuple(r) for r in rows)
    if not 1<=len(a[0])<=MAX_ROWS or any(len(r)!=len(a[0]) or any(type(x) is not int or x.bit_length()>MAX_INTEGER_BITS for x in r) for r in a):
        raise ValueError("nonempty rectangular integer matrix required")
    return a

def _query(ops,labels,p,k,order):
    prime_power(p,k)
    if not isinstance(ops,(list,tuple)) or not isinstance(labels,(list,tuple)) or not 1<=len(ops)<=32:
        raise ValueError("operator family budget or type invalid")
    if any(not isinstance(t,(list,tuple)) or not 1<=len(t)<=MAX_DIMENSION for t in ops):
        raise ValueError("operator shape or dimension budget exceeded")
    if sum(map(len,ops))>MAX_ROWS:
        raise ValueError("stack row budget exceeded")
    a=tuple(matrix(t) for t in ops)
    if len(a)!=len(labels) or type(order) is not int or not 1<=order<=16 or any(type(x) is not int or x.bit_length()>MAX_INTEGER_BITS for x in labels):
        raise ValueError("operator/label shapes or order invalid")
    n=len(a[0])
    if n>MAX_DIMENSION or n*len(a)>MAX_ROWS or any(len(t)!=n or len(t[0])!=n for t in a):
        raise ValueError("equal square matrices within budget required")
    return a,tuple(labels)

def stack(ops,labels,p,k,order=1)->Matrix:
    """Stack simultaneous power-kernel constraints over Z/p^k."""
    q=prime_power(p,k)
    a,labels=_query(ops,labels,p,k,order)
    n=len(a[0])
    if any(matmul(t,s,q)!=matmul(s,t,q) for i,t in enumerate(a) for s in a[:i]):
        raise ValueError("operators do not commute modulo p^k")
    out=[]
    for t,lam in zip(a,labels):
        delta=tuple(tuple((v-int(i==j)*lam)%q for j,v in enumerate(r)) for i,r in enumerate(t))
        power=identity(n)
        for _ in range(order): power=matmul(power,delta,q)
        out.extend(power)
    return tuple(out)

@dataclass(frozen=True)
class JointActionCertificate:
    diagonal:Matrix
    left:Matrix
    right:Matrix
    left_inverse:Matrix
    right_inverse:Matrix
    count:int
    generators:tuple[Vector,...]
    orders:tuple[int,...]
    primitive_count:int

def diagonal_certificate(a:Matrix,p:int,k:int)->JointActionCertificate:
    q=prime_power(p,k); a=matrix(a); m,n=len(a),len(a[0])
    if m>MAX_ROWS or n>MAX_DIMENSION: raise ValueError("budget exceeded")
    d=[list(x%q for x in row) for row in a]
    u=[list(r) for r in identity(m)]; ui=[list(r) for r in identity(m)]
    v=[list(r) for r in identity(n)]; vi=[list(r) for r in identity(n)]
    def swap_rows(i,j):
        d[i],d[j]=d[j],d[i]; u[i],u[j]=u[j],u[i]
        for r in ui:r[i],r[j]=r[j],r[i]
    def swap_cols(i,j):
        for b in (d,v):
            for r in b:r[i],r[j]=r[j],r[i]
        vi[i],vi[j]=vi[j],vi[i]
    def row_scale(i,z):
        d[i]=[x*z%q for x in d[i]];u[i]=[x*z%q for x in u[i]]
        zinv=pow(z,-1,q)
        for r in ui:r[i]=r[i]*zinv%q
    def row_add(i,j,z):
        d[i]=[(x+z*y)%q for x,y in zip(d[i],d[j])]
        u[i]=[(x+z*y)%q for x,y in zip(u[i],u[j])]
        for r in ui:r[j]=(r[j]-z*r[i])%q
    def col_add(i,j,z):
        for b in (d,v):
            for r in b:r[i]=(r[i]+z*r[j])%q
        vi[j]=[(x-z*y)%q for x,y in zip(vi[j],vi[i])]
    for t in range(min(m,n)):
        choices=[(gcd(d[i][j],q),i,j) for i in range(t,m) for j in range(t,n) if d[i][j]]
        if not choices: break
        piv,i,j=min(choices)
        swap_rows(t,i);swap_cols(t,j)
        row_scale(t,pow(d[t][t]//piv,-1,q))
        assert d[t][t]==piv
        for i in range(t+1,m):
            assert d[i][t]%piv==0
            row_add(i,t,-(d[i][t]//piv))
        for j in range(t+1,n):
            assert d[t][j]%piv==0
            col_add(j,t,-(d[t][j]//piv))
    dd=matrix(d);vv=matrix(v)
    orders=tuple(gcd(dd[j][j],q) if j<m else q for j in range(n))
    count=1
    for z in orders:count*=z
    gs=tuple(tuple(vv[i][j]*(q//orders[j])%q for i in range(n)) for j in range(n))
    primitive_count=count-count//(p**orders.count(q))
    cert=JointActionCertificate(dd,matrix(u),vv,matrix(ui),matrix(vi),count,gs,orders,primitive_count)
    if not verify(a,p,k,cert):raise ArithmeticError("certificate failed independent matrix replay")
    return cert

def verify(a:Matrix,p:int,k:int,c:JointActionCertificate)->bool:
    """Verify invertible transforms, diagonal image, canonical orders, generators."""
    try:
        q=prime_power(p,k);a=matrix(a);m,n=len(a),len(a[0])
        if m>MAX_ROWS or n>MAX_DIMENSION or type(c.count) is not int or type(c.primitive_count) is not int: return False
        if type(c.orders) is not tuple or len(c.orders)!=n or any(type(x) is not int or not 1<=x<=q for x in c.orders):return False
        if any(type(x) is not tuple or len(x)!=nr or any(type(r) is not tuple or len(r)!=nc or any(type(y) is not int or not 0<=y<q for y in r) for r in x) for x,nr,nc in (
            (c.diagonal,m,n),(c.left,m,m),(c.right,n,n),
            (c.left_inverse,m,m),(c.right_inverse,n,n),(c.generators,n,n))):return False
        if any(matmul(x,y,q)!=identity(len(x)) or matmul(y,x,q)!=identity(len(x)) for x,y in ((c.left,c.left_inverse),(c.right,c.right_inverse))): return False
        if matmul(matmul(c.left,a,q),c.right,q)!=c.diagonal:return False
        if any(x and (i!=j or x!=gcd(x,q)) for i,r in enumerate(c.diagonal) for j,x in enumerate(r)):return False
        orders=tuple(gcd(c.diagonal[j][j],q) if j<m else q for j in range(n))
        count=1
        for z in orders:count*=z
        gs=tuple(tuple(c.right[i][j]*(q//orders[j])%q for i in range(n)) for j in range(n))
        return c.count==count and c.orders==orders and c.generators==gs and c.primitive_count==count-count//(p**orders.count(q)) and all(not any(mv(a,g,q)) for g in gs)
    except (ValueError,TypeError,IndexError,AttributeError):return False

def joint_certificate(ops,labels,p,k,order=1)->JointActionCertificate:
    """Generate an exact invertible-diagonalization witness, then replay it."""
    return diagonal_certificate(stack(ops,labels,p,k,order),p,k)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _query_digest(ops, labels, p, k, order):
    operators, labels = _query(ops, labels, p, k, order)
    return sha256(_canonical({"operators":operators,"labels":labels,"prime":p,"depth":k,"order":order}).encode()).hexdigest()


def _status(c,order):
    if c.primitive_count:
        return "PRIMITIVE_EIGENVECTOR" if order==1 else "PRIMITIVE_POWER_KERNEL"
    return "TORSION_ONLY" if c.count>1 else "ZERO_KERNEL"


def build_joint_action_evidence(ops,labels,p,k,order=1)->dict:
    """Return a versioned, JSON-native certificate bound to the exact ordered query."""
    c=joint_certificate(ops,labels,p,k,order)
    return json.loads(_canonical({"schema":SCHEMA,"query_sha256":_query_digest(ops,labels,p,k,order),
                                  "certificate":asdict(c),"status":_status(c,order)}))


def _matrix_payload(x,nr,nc,q):
    if not isinstance(x,list) or len(x)!=nr:
        raise ValueError("invalid witness rows")
    if any(not isinstance(r,list) or len(r)!=nc or any(type(v) is not int or not 0<=v<q for v in r) for r in x):
        raise ValueError("invalid witness entries")
    return tuple(tuple(r) for r in x)


def _parse_certificate(value,m,n,q):
    if type(value) is not dict or set(value)!={f.name for f in fields(JointActionCertificate)}:
        raise ValueError("unknown/missing certificate fields")
    if any(type(value[f]) is not int or not 0<=value[f]<=q**n for f in ("count","primitive_count")):
        raise ValueError("invalid certificate cardinality")
    orders=value["orders"]
    if not isinstance(orders,list) or len(orders)!=n or any(type(x) is not int or not 1<=x<=q for x in orders):
        raise ValueError("invalid generator orders")
    return JointActionCertificate(
        _matrix_payload(value["diagonal"],m,n,q),_matrix_payload(value["left"],m,m,q),
        _matrix_payload(value["right"],n,n,q),_matrix_payload(value["left_inverse"],m,m,q),
        _matrix_payload(value["right_inverse"],n,n,q),value["count"],
        _matrix_payload(value["generators"],n,n,q),tuple(orders),value["primitive_count"]
    )


def verify_joint_action_evidence(ops,labels,p,k,evidence,order=1)->bool:
    """Fail closed on stale, malformed or mathematically invalid external evidence.

    Reconstructs constraints from the caller's trusted ordered input, not a
    matrix purportedly supplied by a proposer. No diagonal search is rerun.
    """
    try:
        if type(evidence) is not dict or set(evidence)!={"schema","query_sha256","certificate","status"}:
            return False
        if evidence["schema"]!=SCHEMA or evidence["query_sha256"]!=_query_digest(ops,labels,p,k,order):
            return False
        a=stack(ops,labels,p,k,order);q=prime_power(p,k)
        c=_parse_certificate(evidence["certificate"],len(a),len(a[0]),q)
        return evidence["status"]==_status(c,order) and verify(a,p,k,c)
    except (ValueError,TypeError,IndexError,AttributeError,OverflowError):
        return False


def verify_primitive_vector(ops,labels,p,k,vector)->bool:
    """Check a concrete proposed primitive common eigenvector directly."""
    try:
        a=stack(ops,labels,p,k);q=prime_power(p,k);n=len(a[0])
        if not isinstance(vector,(list,tuple)) or len(vector)!=n or any(type(x) is not int or not 0<=x<q for x in vector):
            return False
        return any(x%p for x in vector) and not any(mv(a,tuple(vector),q))
    except (ValueError,TypeError,IndexError,AttributeError):
        return False


def admit_joint_operator_candidate(ops,labels,p,k,evidence,*,order=1,candidate_id="",candidate_vector=None,ledger:EvidenceLedger | None=None)->bool:
    """Program-search guard for existence of a primitive common eigenvector.

    If candidate_vector is supplied, independently check that exact vector;
    candidate_id alone labels a search proposition, not a vector proof.

    Torsion-only and zero-kernel results remain valid negative evidence, not
    primitive-eigenvector admissions. Optional ledger records the verdict, not
    observational truth or global reciprocity. Power kernels are never promoted
    to eigenvectors.
    """
    if type(candidate_id) is not str or len(candidate_id)>256:
        raise ValueError("invalid candidate identifier")
    verified=verify_joint_action_evidence(ops,labels,p,k,evidence,order)
    accepted=verified and order==1 and evidence["status"]=="PRIMITIVE_EIGENVECTOR"
    if candidate_vector is not None:
        accepted=accepted and verify_primitive_vector(ops,labels,p,k,candidate_vector)
    if ledger is not None:
        try:
            query_digest=_query_digest(ops,labels,p,k,order)
        except (ValueError,TypeError,IndexError,AttributeError):
            query_digest=None
        ledger.append("integral_joint_action.candidate_admission",{
            "candidate_id":candidate_id,
            "checker_id":SCHEMA,
            "query_sha256":query_digest,
            "certificate_sha256":sha256(_canonical(evidence).encode()).hexdigest() if verified else None,
            "status":evidence["status"] if verified else "INVALID_EVIDENCE",
            "accepted":accepted,
            "candidate_vector_sha256":sha256(_canonical(candidate_vector).encode()).hexdigest() if accepted and candidate_vector is not None else None,
            "scope":"finite primitive common eigenvector modulo p^k"
        })
    return accepted


def verify_joint_chart(ops,transformed,chart,chart_inverse,p,k)->bool:
    """Check all ordered operators under one invertible integral chart.

    Matching separate spectra, or even joint kernel cardinalities, is not
    sufficient to assert action equivalence. The chart and inverse must replay. This checks simultaneous similarity,
    not commutation of the operators.
    """
    try:
        q=prime_power(p,k)
        if any(not isinstance(x,(list,tuple)) or not 1<=len(x)<=32 for x in (ops,transformed)):
            return False
        before,_=_query(ops,[0]*len(ops),p,k,1)
        after,_=_query(transformed,[0]*len(transformed),p,k,1)
        g,gi=matrix(chart),matrix(chart_inverse);n=len(before[0])
        if len(before)!=len(after) or any(len(t)!=n or len(t[0])!=n for t in (*after,g,gi)):
            return False
        return matmul(g,gi,q)==identity(n) and matmul(gi,g,q)==identity(n) and all(
            matmul(g,t,q)==matmul(u,g,q) for t,u in zip(before,after))
    except (ValueError,TypeError,IndexError,AttributeError):
        return False
