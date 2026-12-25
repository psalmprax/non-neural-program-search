"""Fraction-free locator + in-place Chien recurrence.
Advancing each locator/evaluator term multiplies by a declared fixed field
constant (linear over GF(2)), not a variable-by-variable product. This is a
classical reference and a reversible scheduling contract, not a full decoder.
"""
from scientia_x.omega_projective_rs import locator
import numpy as np
def decode(field,syndrome,m=None):
    s=list(map(int,syndrome));coeff,receipt=locator(field,s);L=len(coeff)-1
    m=field.order if m is None else m
    if not 0<m<=field.order:raise ValueError('length')
    omega=[0]*len(s)
    for i,a in enumerate(coeff):
        for j,b in enumerate(s[:len(s)-i]):omega[i+j]^=field.scalar(a,b)
    if any(omega[L:]):raise ValueError('evaluator tail')
    a=np.asarray(coeff,dtype=np.int64);b=np.asarray(omega[:L],dtype=np.int64)
    A=field.anti[(-np.arange(len(a)))%field.order];B=field.anti[(-np.arange(len(b)))%field.order]
    errors={};cnt=0
    for j in range(m):
        if not int(np.bitwise_xor.reduce(a)):
            if not L:raise ValueError('constant locator')
            odd=int(np.bitwise_xor.reduce(a[1::2]))
            den=field.scalar(odd,int(field.anti[j%field.order]))
            if not den:raise ValueError('singular root')
            num=int(np.bitwise_xor.reduce(b));e=field.div(num,den)
            if not e:raise ValueError('zero error')
            errors[j]=e
        if j+1<m:
            a=field.mul(a,A);b=field.mul(b,B);cnt+=max(0,len(a)-1)+max(0,len(b)-1)
    if len(errors)!=L:raise ValueError('root count')
    want=np.zeros(len(s),dtype=np.int64)
    for j,e in errors.items():want^=field.mul(e,field.anti[(np.arange(1,len(s)+1)*j)%field.order])
    if list(map(int,want))!=s:raise ValueError('syndrome restoration')
    return errors,{**receipt,'root_scan_variable_products':0,'root_scan_constant_linear_updates':cnt,'root_divisions':len(errors)}
