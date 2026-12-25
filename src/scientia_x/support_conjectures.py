"""Small explicit combinatorial conjecture grammar.

Search is finite and transparent; surviving candidates are not proofs.
A caller provides independently generated coefficient observations.
"""
from math import comb

def closed(m,t,k):return comb(m-k-1,t-k)&1 if k<m else 1
def maximal(m,t,k):return int(k==t)
def direct(m,t,k):return comb(m-k,t-k)&1
def all_sizes(m,t,k):return 1
def sum_form(m,t,k):return sum(comb(m-k,j) for j in range(t-k+1))&1

GRAMMAR={'maximal_only':maximal,'unshifted_binomial':direct,'all_support_sizes':all_sizes,
         'shifted_binomial':closed,'binomial_partial_sum':sum_form}

def conjectures(training,holdout,observations):
    training,holdout=tuple(training),tuple(holdout);records=[]
    for name,fn in GRAMMAR.items():
        fail=None;trials=0
        for m,t in training:
            want=observations(m,t);c=[0]+[fn(m,t,k) for k in range(1,t+1)];trials+=1
            if c!=want:
                w=next(w for w in range(1,t+1) if not sum(c[k]*comb(m-w,k-w) for k in range(w,t+1))&1)
                fail=dict(m=m,t=t,weight=w,coefficients=c);break
        row=dict(candidate=name,training_checked=trials,counterexample=fail)
        if fail is None:
            checked=0
            for m,t in holdout:
                c=[0]+[fn(m,t,k) for k in range(1,t+1)];checked+=1
                if c!=observations(m,t):
                    row['holdout_counterexample']=dict(m=m,t=t,coefficients=c);break
            row['holdout_checked']=checked
        records.append(row)
    return records
