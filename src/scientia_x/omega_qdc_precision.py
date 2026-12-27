"""Experimental commutator refinement of numerical SU(2) proposals.
No numerical equivalence or precision claim: downstream rational verifier
measures the *absolute* operator-norm upper bound.
"""
import numpy as np
from .omega_qdc_angle import library,matrix,point,inverse

SIGMA=np.asarray([[[0,1],[1,0]],[[0,-1j],[1j,0]],[[1,0],[0,-1]]],complex)
I=np.eye(2,dtype=complex)
def axis(U):return np.array([(np.trace(s@U).imag/2) for s in SIGMA])
def unitary(a,b):return a*I+1j*np.tensordot(b,SIGMA,axes=1)
def nearest(target,depth):
    mats,words,gg,tree=library(depth)
    need=target@mats.conj().transpose(0,2,1);d,js=tree.query(point(need),k=1);i=int(np.argmin(d));j=int(js[i])
    return tuple(g for k in words[i]+words[j] for g in gg[k])
def commutator_targets(U):
    a=float(np.clip(np.trace(U).real/2,-1,1));b=axis(U);bn=np.linalg.norm(b)
    if bn<1e-13:return None
    phi=np.arcsin(np.clip(((1-a)/2)**.25,0,1));V=unitary(np.cos(phi),np.array([np.sin(phi),0,0]));W=unitary(np.cos(phi),np.array([0,np.sin(phi),0]))
    C=V@W@V.conj().T@W.conj().T;u=axis(C);u/=np.linalg.norm(u);v=b/bn;dot=float(np.clip(u@v,-1,1));cross=np.cross(u,v)
    if np.linalg.norm(cross)<1e-12:
        if dot>0:R=I
        else:
            c=np.cross(u,[1,0,0] if abs(u[0])<.9 else [0,1,0]);c/=np.linalg.norm(c);R=unitary(0,-c)
    else:
        c=cross/np.linalg.norm(cross);ang=np.arccos(dot);R=unitary(np.cos(ang/2),-np.sin(ang/2)*c)
    V=R@V@R.conj().T;W=R@W@R.conj().T
    if np.linalg.norm(V@W@V.conj().T@W.conj().T-U)>1e-7:raise ValueError('numerical commutator construction')
    return V,W
def refine(target,depth=9,level=1):
    if not 0<=level<=2:raise ValueError('refinement level')
    if not level:return nearest(target,depth)
    # Recursively refine base approximation and the two commutator factors.
    a=refine(target,depth,level-1);res=target@matrix(a).conj().T
    vw=commutator_targets(res)
    if vw is None:return a
    V,W=vw;v=refine(V,depth,level-1);w=refine(W,depth,level-1)
    g=a+inverse(w)+inverse(v)+w+v
    return g if np.linalg.norm(matrix(g)-target)<np.linalg.norm(matrix(a)-target) else a
def propose_precision(num,den,depth=9,level=2):
    if type(num) is not int or type(den) is not int or not 1<=den<=1000000 or not -den<=num<=den:raise ValueError('angle target')
    theta=np.pi*num/(2*den);target=np.diag([np.exp(-1j*theta),np.exp(1j*theta)])
    return refine(target,depth,level)
