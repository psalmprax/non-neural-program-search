"""Independent little-endian bit-level Tseitin encoding for B64/diagonal circuits.

Produces DIMACS miters. A SAT solver is not the certificate checker. Literal 1
is hardwired true, -1 false. Structural interning preserves all Boolean gates.
"""
from .independent_bv_verify import validate, MASK
from .independent_phase_verify import validate as validate_phase

class CNF:
    def __init__(self):self.n=1;self.clauses=[[1]];self.memo={}
    def fresh(self):self.n+=1;return self.n
    def inputs(self,n):return tuple(self.fresh() for _ in range(n))
    def gate(self,kind,a,b):
        if kind=='and':
            if a==-1 or b==-1 or a==-b:return -1
            if a==1:return b
            if b==1 or a==b:return a
        elif kind=='xor':
            if a==b:return -1
            if a==-b:return 1
            if a==1:return -b
            if b==1:return -a
            if a==-1:return b
            if b==-1:return a
        else:raise ValueError('gate')
        a,b=sorted((a,b));key=kind,a,b
        if key in self.memo:return self.memo[key]
        v=self.fresh();self.memo[key]=v
        if kind=='and':self.clauses.extend([[-v,a],[-v,b],[v,-a,-b]])
        else:self.clauses.extend([[-a,-b,-v],[a,b,-v],[-a,b,v],[a,-b,v]])
        return v
    def AND(self,a,b):return self.gate('and',a,b)
    def XOR(self,a,b):return self.gate('xor',a,b)
    def OR(self,a,b):return -self.AND(-a,-b)
    def fold(self,func,xs,identity):
        r=identity
        for x in xs:r=func(r,x)
        return r
    def any(self,xs):return self.fold(self.OR,xs,-1)
    def all(self,xs):return self.fold(self.AND,xs,1)
    def mux(self,c,a,b):return self.XOR(b,self.AND(c,self.XOR(a,b)))
    @staticmethod
    def val(v,n=64):return tuple(1 if (v>>i)&1 else -1 for i in range(n))
    def add(self,a,b,carry=-1):
        out=[]
        for x,y in zip(a,b):
            s=self.XOR(x,y);out.append(self.XOR(s,carry));carry=self.OR(self.AND(x,y),self.AND(carry,s))
        return tuple(out)
    def mul(self,a,b):
        # Sort operands for symmetry. Truncated schoolbook product, modulo 2^w.
        a,b=sorted((a,b),key=lambda w:(sum(abs(x)==1 for x in w),w));n=len(a);r=self.val(0,n)
        for i,y in enumerate(b):
            if y!=-1:r=self.add(r,(-1,)*i+tuple(self.AND(y,x) for x in a[:n-i]))
        return r
    def shift(self,a,k,kind):
        n=len(a)
        if kind=='left':return (-1,)*k+a[:n-k]
        return a[k:]+(a[-1] if kind=='signed' else -1,)*k
    def comparison(self,a,b,signed=False):
        if signed:a=a[:-1]+(-a[-1],);b=b[:-1]+(-b[-1],)
        less=-1
        for x,y in zip(a,b):less=self.OR(self.AND(-x,y),self.AND(-self.XOR(x,y),less))
        return less
    def instruction(self,f,x,y=None):
        n=len(x);v=self.val
        if f==0:return tuple(-a for a in x)
        if f==1:return self.add(tuple(-a for a in x),v(0,n),1)
        if f in (2,3):return self.add(x,v(1 if f==2 else MASK,n))
        if f==4:return self.shift(x,1,'left')
        if f in (5,6,7,8,9,10,11,12,13,14):
            return self.shift(x,{5:1,6:1,7:2,8:4,9:8,10:16,11:32,12:56,13:63,14:63}[f],'signed' if f in (6,14) else 'right')
        if 15<=f<=18:return tuple(self.AND(a,b) for a,b in zip(x,v((1,0x5555555555555555,0x3333333333333333,0x0F0F0F0F0F0F0F0F)[f-15],n)))
        if f==19:return self.mul(x,v(0x0101010101010101,n))
        if f==20:return (-self.any(x),)+(-1,)*(n-1)
        if f in (21,22,23,24):return tuple((self.AND if f in (21,24) else self.OR if f==22 else self.XOR)(a,-b if f==24 else b) for a,b in zip(x,y))
        if f==25:return self.add(*sorted((x,y)))
        if f==26:return self.add(x,tuple(-a for a in y),1)
        if f==27:return self.mul(x,y)
        if 28<=f<=30:
            for i,c in enumerate(y[:6]):x=tuple(self.mux(c,a,b) for a,b in zip(self.shift(x,1<<i,('left','right','signed')[f-28]),x))
            return x
        if f in (31,32,33):return ((self.comparison(x,y,f==32) if f!=33 else -self.any(self.XOR(a,b) for a,b in zip(x,y))),)+(-1,)*(n-1)
        raise ValueError('opcode')
    def program(self,p,inputs):
        env=list(inputs)
        for f,args in validate(p,len(inputs)):env.append(self.instruction(f,*[env[a] for a in args]))
        return env[-1]
    def mismatch(self,a,b):self.clauses.append([self.any(self.XOR(x,y) for x,y in zip(a,b))])
    def dimacs(self):return (f'p cnf {self.n} {len(self.clauses)}\n'+''.join(' '.join(map(str,c))+' 0\n' for c in self.clauses)).encode('ascii')

def b64_miter(left,right,nin):
    c=CNF();xs=[c.inputs(64) for _ in range(nin)];c.mismatch(c.program(left,xs),c.program(right,xs));return c,xs

def phase_miter(n,table,gates,phase):
    validate_phase(n,table,gates,phase);c=CNF();xs=c.inputs(n);wire=list(xs);p=c.val(phase,3)
    for op,*q in gates:
        if op=='CX':wire[q[1]]=c.XOR(wire[q[0]],wire[q[1]])
        else:
            t=wire[q[0]] if op=='P8' else c.all(wire[i] for i in q)
            exponent=q[1] if op=='P8' else 4;p=c.add(p,tuple(c.AND(t,b) for b in c.val(exponent,3)))
    # Match the entire exact phase table, including global phase and wire restoration.
    ref=tuple(c.any(c.all(x if (i>>j)&1 else -x for j,x in enumerate(xs)) for i,v in enumerate(table) if (v>>k)&1) for k in range(3))
    c.mismatch(tuple(wire)+p,xs+ref);return c,xs
