"""Deterministic bounded search for a sparse Walsh phase representation.
Selection is guided by coefficient magnitude and independently evaluated
pointwise error. It is not a proof of minimum support.
"""
import numpy as np

def fwht(x):
    y=np.array(x,dtype=np.float64,copy=True)
    if y.ndim!=1 or not y.size or y.size&(y.size-1):raise ValueError("power-of-two vector required")
    for k in range(y.size.bit_length()-1):
        a=y.reshape(-1,2,1<<k);l=a[:,0,:].copy();r=a[:,1,:].copy()
        a[:,0,:]=l+r;a[:,1,:]=l-r
    return y

def invert(masks,values,n):
    arr=np.zeros(n);arr[masks]=values
    return fwht(arr)

def sparse_walsh(values,tolerance):
    """Fit legal prefix of a dyadic vector; exact integer certificate separate.
    Every accepted support is explicitly checked; binary search is a
    heuristic because cancellation can make support-error nonmonotone.
    """
    vals=np.asarray(values,dtype=float);tol=np.asarray(tolerance,dtype=float);N=len(vals)
    if tol.ndim!=1 or not len(tol) or len(tol)>N or np.any(tol<=0):raise ValueError("invalid tolerance")
    c=fwht(vals)/N
    order=np.argsort(np.abs(c))[::-1]
    k=int(np.searchsorted(np.cumsum(np.abs(c[order[::-1]])),tol.min()))
    hi=max(1,N-k);lo=1
    while lo<hi:
        mid=(lo+hi)//2
        pred=invert(order[:mid],c[order[:mid]],N)[:len(tol)]
        if np.max(np.abs(vals[:len(tol)]-pred)/tol)<=1:hi=mid
        else:lo=mid+1
    masks=order[:hi];coeff=c[masks]
    err=float(np.max(np.abs(vals[:len(tol)]-invert(masks,coeff,N)[:len(tol)])/tol))
    if err>1+1e-5:raise ArithmeticError("sparse fit violates error budget")
    return masks,coeff,err
