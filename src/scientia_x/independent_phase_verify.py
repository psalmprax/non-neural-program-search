"""Finite exact diagonal phase-circuit verifier; independent of synthesis code.

Uses a direct integer basis evaluator and (optionally) two separately encoded
SMT miters. No global phase is discarded. Domain is P8/CX/CZ/CCZ, 1..8 wires.
"""
import time


def validate(n,phases,gates,phase):
    if type(n) is not int or not 1<=n<=8 or not isinstance(phases,(list,tuple)) or len(phases)!=(1<<n):
        raise ValueError("invalid width/table")
    if type(phase) is not int or not 0<=phase<8 or any(type(p) is not int or not 0<=p<8 for p in phases):
        raise ValueError("invalid phase")
    if not isinstance(gates,(list,tuple)) or len(gates)>32768:raise ValueError("gate limit")
    for gate in gates:
        if not isinstance(gate,(list,tuple)) or not gate:raise ValueError("gate")
        typ,*arg=gate
        if typ not in ("P8","CX","CZ","CCZ"):raise ValueError("unsupported gate")
        if len(arg)!=(3 if typ=="CCZ" else 2) or any(type(q) is not int for q in arg):raise ValueError("arity")
        wires=arg[:1] if typ=="P8" else arg
        if len(set(wires))!=len(wires) or any(not 0<=q<n for q in wires):raise ValueError("wire")
        if typ=="P8" and not 0<=arg[1]<8:raise ValueError("phase exponent")


def basis_action(n,gates,phase,x):
    bits=[(x>>i)&1 for i in range(n)]
    p=phase
    for op,*arg in gates:
        if op=="CX":bits[arg[1]]^=bits[arg[0]]
        elif op=="P8":p+=arg[1]*bits[arg[0]]
        elif op=="CZ":p+=4*bits[arg[0]]*bits[arg[1]]
        elif op=="CCZ":p+=4*bits[arg[0]]*bits[arg[1]]*bits[arg[2]]
        else:raise ValueError("unsupported gate")
    return sum(bit<<i for i,bit in enumerate(bits)),p%8


def exact_table(n,phases,gates,phase):
    validate(n,phases,gates,phase)
    bad=[]
    for x,p in enumerate(phases):
        label,val=basis_action(n,gates,phase,x)
        if label!=x or val!=p:bad.append(x)
    return {'status':'equal' if not bad else 'counterexample','basis_states':len(phases),'counterexample':bad[0] if bad else None}


def bitwuzla_miter(n,phases,gates,phase,timeout_ms):
    import bitwuzla as bz
    tm=bz.TermManager();opt=bz.Options();opt.set(bz.Option.PRODUCE_MODELS,True);opt.set(bz.Option.TIME_LIMIT_PER,timeout_ms)
    s=bz.Bitwuzla(tm,opt)
    def val(v,w):return tm.mk_bv_value(tm.mk_bv_sort(w),v)
    def k(name,*args):return tm.mk_term(getattr(bz.Kind,name),list(args))
    def extract(x,i):return tm.mk_term(bz.Kind.BV_EXTRACT,[x],[i,i])
    def equal(x,y):return k("EQUAL",x,y)
    def zext(x,w):return tm.mk_term(bz.Kind.BV_ZERO_EXTEND,[x],[w])
    x=tm.mk_const(tm.mk_bv_sort(n),"basis");a=x;p=val(phase,3)
    for op,*arg in gates:
        if op=="CX":
            control=zext(extract(a,arg[0]),n-1) if n>1 else extract(a,arg[0])
            a=k("BV_XOR",a,k("BV_SHL",control,val(arg[1],n)))
        else:
            select=equal(extract(a,arg[0]),val(1,1))
            for q in (arg[1:] if op!="P8" else []):select=k("AND",select,equal(extract(a,q),val(1,1)))
            p=k("BV_ADD",p,k("ITE",select,val(arg[1] if op=="P8" else 4,3),val(0,3)))
    lookup=val(phases[-1],3)
    for i in reversed(range(len(phases)-1)):
        lookup=k("ITE",equal(x,val(i,n)),val(phases[i],3),lookup)
    s.assert_formula(k("OR",k("DISTINCT",a,x),k("DISTINCT",p,lookup)))
    r=str(s.check_sat()).lower()
    return r,int(s.get_value(x).value(10)) if r=="sat" else None


def cvc5_miter(n,phases,gates,phase,timeout_ms):
    import cvc5 as c
    tm=c.TermManager();s=c.Solver(tm);s.setLogic("QF_BV");s.setOption("produce-models","true");s.setOption("tlimit-per",str(timeout_ms))
    def k(name,*args):return tm.mkTerm(getattr(c.Kind,name),*args)
    def z(v):return tm.mkBitVector(3,v)
    def conjunction(xs):return xs[0] if len(xs)==1 else k("AND",*xs)
    def disjunction(xs):return xs[0] if len(xs)==1 else k("OR",*xs)
    a=[tm.mkConst(tm.getBooleanSort(),f"w{i}") for i in range(n)]
    x=list(a);p=z(phase)
    for op,*q in gates:
        if op=="CX":a[q[1]]=k("XOR",a[q[0]],a[q[1]])
        else:
            cond=a[q[0]] if op=="P8" else conjunction([a[i] for i in q])
            p=k("BITVECTOR_ADD",p,k("ITE",cond,z(q[1] if op=="P8" else 4),z(0)))
    # Independent reference representation: explicit guarded table mismatch,
    # not the nested bit-vector lookup of Bitwuzla.
    mismatch=[k("XOR",a[i],x[i]) for i in range(n)]
    for i,expected in enumerate(phases):
        terms=[x[j] if i&(1<<j) else k("NOT",x[j]) for j in range(n)]
        terms.append(k("DISTINCT",p,z(expected)))
        mismatch.append(conjunction(terms))
    s.assertFormula(disjunction(mismatch))
    result=s.checkSat();r="sat" if result.isSat() else "unsat" if result.isUnsat() else "unknown"
    w=sum((1<<i) for i,t in enumerate(x) if s.getValue(t).getBooleanValue()) if r=="sat" else None
    return r,w


def check(n,phases,gates,phase,backend,timeout_ms=5000):
    validate(n,phases,gates,phase)
    t=time.perf_counter()
    if backend=="bitwuzla":r,w=bitwuzla_miter(n,phases,gates,phase,timeout_ms)
    elif backend=="cvc5":r,w=cvc5_miter(n,phases,gates,phase,timeout_ms)
    else:raise ValueError("backend")
    if r=="sat" and (w is None or basis_action(n,gates,phase,w)==(w,phases[w])):raise AssertionError("invalid SAT witness")
    return {'status':r,'counterexample':w,'seconds':time.perf_counter()-t}
