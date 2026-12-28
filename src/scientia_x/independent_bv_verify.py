"""Research-only all-input verification of the committed 64-bit B64 DSL.

Two independently written encoders target Bitwuzla and cvc5. The native
searcher, voc_b64, and superopt are intentionally not imported. The independent
integer evaluator is used to validate each SAT witness. No UNKNOWN is admitted.
The ABI is frozen from dom_b64.h in the reviewed stage checkout.
"""
from __future__ import annotations

import re
import time

MASK=(1<<64)-1
OP_NAMES=("NOT","NEG","INC","DEC","SHL1","SHR1","SAR1","SHR2","SHR4","SHR8","SHR16","SHR32","SHR56","SHR63","SAR63","AND1","AND55","AND33","AND0F","MUL01","ISZERO","AND","OR","XOR","ANDN","ADD","SUB","MUL","SHL_BY","SHR_BY","SAR_BY","ULT","SLT","EQ")
MAX_LINES=512


def validate(program,nin):
    if type(nin) is not int or not 1<=nin<=32 or not isinstance(program,(list,tuple)) or len(program)>MAX_LINES:
        raise ValueError("invalid input count or program length")
    checked=[]
    for i,step in enumerate(program):
        if not isinstance(step,(list,tuple)) or len(step)!=2:
            raise ValueError("invalid instruction")
        f,args=step
        if type(f) is not int or not 0<=f<len(OP_NAMES) or not isinstance(args,(list,tuple)):
            raise ValueError("unknown opcode")
        if len(args)!=(1 if f<=20 else 2) or any(type(a) is not int or not 0<=a<nin+i for a in args):
            raise ValueError("arity or forward reference")
        checked.append((f,tuple(args)))
    return tuple(checked)


def parse_text(text,nin):
    """Parse only the archived assignment grammar, never eval Python."""
    if type(text) is not str or len(text)>65536:raise ValueError("program text")
    if text=="":return validate([],nin)
    out=[]
    for i,ins in enumerate(text.split("; ")):
        m=re.fullmatch(r"t(0|[1-9][0-9]*) = ([A-Z0-9_]+)\((.+)\)",ins)
        if not m or int(m.group(1))!=i or m.group(2) not in OP_NAMES:
            raise ValueError("noncanonical assignment")
        args=[]
        for a in m.group(3).split(", "):
            x=re.fullmatch(r"([xt])(0|[1-9][0-9]*)",a)
            if not x:raise ValueError("noncanonical operand")
            j=int(x.group(2))
            if x.group(1)=="x":
                if j>=nin:raise ValueError("input index")
                args.append(j)
            else:
                if j>=i:raise ValueError("temporary index")
                args.append(nin+j)
        out.append((OP_NAMES.index(m.group(2)),args))
    return validate(out,nin)


def _signed(x):return x-(1<<64) if x>>63 else x


def integer_eval(program,inputs):
    """Independent unsigned Python integer semantics, normalized modulo 2^64."""
    if any(type(x) is not int for x in inputs):raise ValueError("noninteger value")
    p=validate(program,len(inputs))
    env=[x&MASK for x in inputs]
    for f,idx in p:
        x=env[idx[0]];y=env[idx[1]] if len(idx)==2 else 0
        if f==0:r=MASK^x
        elif f==1:r=(-x)% (1<<64)
        elif f==2:r=x+1
        elif f==3:r=x-1
        elif f==4:r=2*x
        elif f in (5,7,8,9,10,11,12,13):
            r=x//(1<<{5:1,7:2,8:4,9:8,10:16,11:32,12:56,13:63}[f])
        elif f==6:r=_signed(x)//2
        elif f==14:r=-int(x>=1<<63)
        elif 15<=f<=18:r=x&{15:1,16:0x5555555555555555,17:0x3333333333333333,18:0x0F0F0F0F0F0F0F0F}[f]
        elif f==19:r=x*0x0101010101010101
        elif f==20:r=int(x==0)
        elif f==21:r=x&y
        elif f==22:r=x|y
        elif f==23:r=x^y
        elif f==24:r=x&(MASK^y)
        elif f==25:r=x+y
        elif f==26:r=x-y
        elif f==27:r=x*y
        elif f==28:r=x*(1<<(y%64))
        elif f==29:r=x//(1<<(y%64))
        elif f==30:r=_signed(x)//(1<<(y%64))
        elif f==31:r=int(x<y)
        elif f==32:r=int(_signed(x)<_signed(y))
        elif f==33:r=int(x==y)
        else:raise AssertionError
        env.append(r&MASK)
    return env[-1]


class BitwuzlaEncoding:
    """Direct word-vector opcodes, with six-bit mask for register shifts."""
    def __init__(self,timeout_ms):
        import bitwuzla as bz
        self.bz=bz;self.tm=bz.TermManager();self.sort=self.tm.mk_bv_sort(64)
        options=bz.Options();options.set(bz.Option.PRODUCE_MODELS,True)
        options.set(bz.Option.TIME_LIMIT_PER,timeout_ms)
        self.solver=bz.Bitwuzla(self.tm,options)
    def val(self,v):return self.tm.mk_bv_value(self.sort,str(v&MASK),10)
    def var(self,k):return self.tm.mk_const(self.sort,f"b_{k}")
    def op(self,k,*args):return self.tm.mk_term(getattr(self.bz.Kind,k),list(args))
    def word_bool(self,p):return self.op("ITE",p,self.val(1),self.val(0))
    def instruction(self,f,x,y=None):
        k=self.op;v=self.val
        if f==0:return k("BV_NOT",x)
        if f==1:return k("BV_NEG",x)
        if f==2:return k("BV_INC",x)
        if f==3:return k("BV_DEC",x)
        if f==4:return k("BV_SHL",x,v(1))
        if f in (5,7,8,9,10,11,12,13):
            return k("BV_SHR",x,v({5:1,7:2,8:4,9:8,10:16,11:32,12:56,13:63}[f]))
        if f in (6,14):return k("BV_ASHR",x,v(1 if f==6 else 63))
        if 15<=f<=18:return k("BV_AND",x,v((1,0x5555555555555555,0x3333333333333333,0x0F0F0F0F0F0F0F0F)[f-15]))
        if f==19:return k("BV_MUL",x,v(0x0101010101010101))
        if f==20:return self.word_bool(k("EQUAL",x,v(0)))
        if f in (21,22,23,25,26,27):
            return k({21:"BV_AND",22:"BV_OR",23:"BV_XOR",25:"BV_ADD",26:"BV_SUB",27:"BV_MUL"}[f],x,y)
        if f==24:return k("BV_AND",x,k("BV_NOT",y))
        if 28<=f<=30:return k(("BV_SHL","BV_SHR","BV_ASHR")[f-28],x,k("BV_AND",y,v(63)))
        if f>=31:return self.word_bool(k({31:"BV_ULT",32:"BV_SLT",33:"EQUAL"}[f],x,y))
        raise ValueError("unsupported operation")
    def program(self,p,inputs):
        vals=list(inputs)
        for f,args in p:vals.append(self.instruction(f,*[vals[a] for a in args]))
        return vals[-1]
    def neq(self,x,y):return self.op("DISTINCT",x,y)
    def any(self,xs):
        return xs[0] if len(xs)==1 else self.op("OR",*xs)
    def solve(self,formula,inputs):
        self.solver.assert_formula(formula);status=str(self.solver.check_sat()).lower()
        model=[int(self.solver.get_value(x).value(10)) for x in inputs] if status=="sat" else None
        return status,model


class CVC5Encoding:
    """Separately encoded structural semantics: extract/concat fixed shifts,
    two's-complement identities, six-bit extraction for variable shifts,
    bit concatenation for comparison results and constant masks."""
    def __init__(self,timeout_ms):
        import cvc5
        self.c=cvc5;self.tm=cvc5.TermManager();self.s=self.tm.mkBitVectorSort(64)
        self.solver=cvc5.Solver(self.tm)
        self.solver.setLogic("QF_BV");self.solver.setOption("produce-models","true")
        self.solver.setOption("tlimit-per",str(timeout_ms))
    def val(self,v,n=64):return self.tm.mkBitVector(n,str(v&((1<<n)-1)),10)
    def var(self,k):return self.tm.mkConst(self.s,f"c_{k}")
    def k(self,op,*args):return self.tm.mkTerm(getattr(self.c.Kind,op),*args)
    def index(self,op,x,*i):return self.tm.mkTerm(self.tm.mkOp(getattr(self.c.Kind,op),*i),x)
    def extract(self,x,hi,lo):return self.index("BITVECTOR_EXTRACT",x,hi,lo)
    def concat(self,a,b):return self.k("BITVECTOR_CONCAT",a,b)
    def zext(self,x,n):return self.index("BITVECTOR_ZERO_EXTEND",x,n)
    def right(self,x,n,signed=False):
        a=self.extract(x,63,n)
        if signed:return self.index("BITVECTOR_SIGN_EXTEND",a,n)
        return self.concat(self.val(0,n),a)
    def word_bool(self,p):
        b=self.k("ITE",p,self.val(1,1),self.val(0,1))
        return self.concat(self.val(0,63),b)
    def instruction(self,f,x,y=None):
        k=self.k;v=self.val
        if f==0:return k("BITVECTOR_XOR",x,v(MASK))
        if f==1:return k("BITVECTOR_ADD",k("BITVECTOR_NOT",x),v(1))
        if f==2:return k("BITVECTOR_ADD",v(1),x)
        if f==3:return k("BITVECTOR_ADD",x,v(MASK))
        if f==4:return self.concat(self.extract(x,62,0),v(0,1))
        if f in (5,7,8,9,10,11,12,13):
            return self.right(x,{5:1,7:2,8:4,9:8,10:16,11:32,12:56,13:63}[f])
        if f in (6,14):return self.right(x,1 if f==6 else 63,True)
        if f==15:return self.zext(self.extract(x,0,0),63)
        if f==16:return k("BITVECTOR_AND",v(MASK//3),x)
        if f==17:return k("BITVECTOR_AND",v(MASK//5),x)
        if f==18:return k("BITVECTOR_AND",v(MASK//17),x)
        if f==19:return k("BITVECTOR_MULT",v(MASK//255),x)
        if f==20:return self.word_bool(k("EQUAL",v(0),x))
        if f==21:return k("BITVECTOR_AND",y,x)
        if f==22:return k("BITVECTOR_OR",y,x)
        if f==23:return k("BITVECTOR_XOR",y,x)
        if f==24:return k("BITVECTOR_XOR",x,k("BITVECTOR_AND",x,y))
        if f==25:return k("BITVECTOR_ADD",y,x)
        if f==26:return k("BITVECTOR_ADD",x,k("BITVECTOR_NEG",y))
        if f==27:return k("BITVECTOR_MULT",y,x)
        if 28<=f<=30:return k(("BITVECTOR_SHL","BITVECTOR_LSHR","BITVECTOR_ASHR")[f-28],x,self.zext(self.extract(y,5,0),58))
        if f==31:return self.word_bool(k("BITVECTOR_UGT",y,x))
        if f==32:return self.word_bool(k("BITVECTOR_SGT",y,x))
        if f==33:return self.word_bool(k("EQUAL",y,x))
        raise ValueError("unsupported operation")
    def program(self,p,inputs):
        vals=list(inputs)
        for f,args in p:
            a=vals[args[0]]
            vals.append(self.instruction(f,a,vals[args[1]] if len(args)==2 else None))
        return vals[-1]
    def neq(self,x,y):return self.k("NOT",self.k("EQUAL",x,y))
    def any(self,xs):return xs[0] if len(xs)==1 else self.k("OR",*xs)
    def solve(self,formula,inputs):
        self.solver.assertFormula(formula);res=self.solver.checkSat()
        status="sat" if res.isSat() else "unsat" if res.isUnsat() else "unknown"
        model=[int(self.solver.getValue(x).getBitVectorValue(10)) for x in inputs] if status=="sat" else None
        return status,model


BACKENDS={"bitwuzla":BitwuzlaEncoding,"cvc5":CVC5Encoding}

def check_equivalence(left,right,nin,backend,timeout_ms=5000):
    """Return proof-query disposition; SAT requires independently checked witness."""
    if type(timeout_ms) is not int or not 1<=timeout_ms<=60000:raise ValueError("timeout")
    a,b=validate(left,nin),validate(right,nin)
    if backend not in BACKENDS:raise ValueError("unknown backend")
    t=time.perf_counter();enc=BACKENDS[backend](timeout_ms)
    xs=[enc.var(i) for i in range(nin)]
    status,w=enc.solve(enc.neq(enc.program(a,xs),enc.program(b,xs)),xs)
    if status=="sat" and (w is None or integer_eval(a,w)==integer_eval(b,w)):
        raise AssertionError("solver produced no valid counterexample")
    if status not in ("sat","unsat","unknown"):raise RuntimeError("unrecognized backend result")
    return {"status":status,"counterexample":w,"seconds":time.perf_counter()-t}
