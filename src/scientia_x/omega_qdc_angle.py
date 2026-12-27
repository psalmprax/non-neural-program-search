"""Experimental meet-in-middle discrete SU(2) synthesis, proposals only.
Numerical nearest-neighbor search does NOT certify accuracy. APEDP rational
interval verifier checks the result, including absolute global phase.
"""
import numpy as np
from scipy.spatial import cKDTree
from functools import lru_cache

INV={'S':'SDG','SDG':'S','T':'TDG','TDG':'T'}

def inverse(g):return tuple(('G'+str(-int(op[1])%8),) if op.startswith('G') else (INV.get(op,op),0) for op,*q in reversed(g))

def matrix(g):
    omega=np.exp(1j*np.pi/4);H=np.array([[1,1],[1,-1]],complex)/np.sqrt(2);ops={'H':H,'T':np.diag([1,omega]),'TDG':np.diag([1,omega.conjugate()]),'S':np.diag([1,1j]),'SDG':np.diag([1,-1j])};a=np.eye(2,dtype=complex)
    for op,*_ in g:a=(a*omega**int(op[1])) if op.startswith('G') else ops[op]@a
    return a

def point(a):return np.stack([a[...,0,0].real,a[...,0,0].imag,a[...,0,1].real,a[...,0,1].imag],axis=-1)

@lru_cache(maxsize=3)
def library(depth):
    if type(depth) is not int or not 1<=depth<=10:raise ValueError('search depth')
    # Each generator determinant is +1, with exact eighth-root global phase.
    H=(('H',0),('G2',));S=(('S',0),('G7',));M=(('T',0),('H',0),('T',0),('H',0),('G7',));gg=(H,inverse(H),S,inverse(S),M,inverse(M));gm=[matrix(g) for g in gg]
    seen={};mats=[np.eye(2,dtype=complex)];words=[()];seen[tuple(np.round(point(mats[0]),11))]=0;front=[0]
    for _ in range(depth):
        nxt=[]
        for i in front:
            for k,(g,m) in enumerate(zip(gg,gm)):
                if words[i] and k==(words[i][-1]^1):continue
                A=m@mats[i];key=tuple(np.round(point(A),11))
                if key in seen:continue
                seen[key]=len(mats);nxt.append(len(mats));mats.append(A);words.append(words[i]+(k,))
        front=nxt
        if len(mats)>250000:raise ValueError('angle search memory bound')
    return np.asarray(mats),tuple(words),gg,cKDTree(point(np.asarray(mats)))

def propose_rz(num,den,depth=7,top=8):
    if type(num) is not int or type(den) is not int or not 1<=den<=1000000 or not -den<=num<=den or not 1<=top<=32:raise ValueError('angle target')
    # A target is B A; query nearest B to target A^dagger for every A.
    mats,words,gg,tree=library(depth);theta=np.pi*num/den;target=np.diag([np.exp(-.5j*theta),np.exp(.5j*theta)]);need=target@mats.conj().transpose(0,2,1);d,js=tree.query(point(need),k=1);order=np.argsort(d)[:top];out=[]
    for i in order:
        seq=words[int(i)]+words[int(js[i])];g=tuple(g for k in seq for g in gg[k]);out.append((float(d[i]),g))
    return {'library_size':len(mats),'proposals':out,'depth':depth}
