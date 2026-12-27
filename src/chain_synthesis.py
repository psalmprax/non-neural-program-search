"""Exact bounded shortest search for the reversible known-input chain grammar.
Actual voc_b64 operators; arbitrary full DAG programs are not covered. Uses
complete bidirectional BFS on concrete example tuples. CEGIS upgrades a fit to
all-input equality, and completed BFS proves no shorter chain fits even those
examples, hence no shorter exact chain exists in this grammar.
"""
from collections import deque
import random,time
import voc_b64 as V
from superopt import run_prog,text
from long_superopt import actions,invert,append_suffix,_z3_prove,N
def step(a,v,ins):
    name,i,role=a
    if i<0:return tuple(V.apply(N[name],[x]) for x in v)
    return tuple(V.apply(N[name],[inp[i],x] if role else [x,inp[i]]) for x,inp in zip(v,ins))
def _bfs(seeds,ops,depth,backward,ins,budget):
    seen={};q=deque();work=0
    for v,path in seeds:
        if v not in seen:seen[v]=path;q.append(v)
    levels=[len(seen)]
    while q:
        v=q.popleft();path,root=seen[v]
        if len(path)>=depth:continue
        for a in ops:
            if work>=budget:return seen,work,False,levels
            work+=1;w=invert(a,v,ins) if backward else step(a,v,ins)
            if w in seen:continue
            pp=(a,)+path if backward else path+(a,)
            seen[w]=(pp,root);q.append(w)
    return seen,work,True,levels
def solve_examples(ins,outs,nin,limit=8,max_work=500000):
    if not 1<=nin<=2 or not 1<=limit<=8:raise ValueError('grammar cap')
    ops=tuple(actions(nin));d=limit//2;e=limit-d
    A,wa,oka,_=_bfs([(tuple(x[i] for x in ins),((),i)) for i in range(nin)],ops,d,False,ins,max_work)
    B,wb,okb,_=_bfs([(tuple(outs),((),None))],ops,e,True,ins,max_work-wa)
    work=wa+wb
    if not oka or not okb:return {'status':'budget','work':work,'frontier':[len(A),len(B)]}
    matches=A.keys()&B.keys()
    if not matches:return {'status':'no_fit_complete','work':work,'frontier':[len(A),len(B)]}
    y=min(matches,key=lambda v:(len(A[v][0])+len(B[v][0]),A[v][1],A[v][0],B[v][0],v))
    ap,i=A[y];bp,_=B[y];path=ap+bp
    # zero-length result represented as identity input, supported separately.
    if not path:return {'status':'identity','start':i,'path':path,'lines':0,'work':work,'frontier':[len(A),len(B)]}
    return {'status':'fit','start':i,'path':path,'program':append_suffix([],path,nin,i),'lines':len(path),'work':work,'frontier':[len(A),len(B)],'minimum_fit_length':len(path),'complete':True}
def solve(reference,nin,seed,limit=8,max_work=500000,wall=2.0):
    r=random.Random(seed);ins=[]
    while len(ins)<8:
        x=tuple(V.sample_inputs(r,['I']*nin))
        if x not in ins:ins.append(x)
    start=time.perf_counter();work=0;rounds=[]
    while len(ins)<=24 and work<max_work and time.perf_counter()-start<wall:
        outs=[run_prog(reference,x) for x in ins]
        a=solve_examples(ins,outs,nin,limit,max_work-work);work+=a['work'];rounds.append({k:v for k,v in a.items() if k not in ('program','path')})
        if a['status']!='fit':return {'status':a['status'],'work':work,'wall':time.perf_counter()-start,'rounds':rounds,'samples':ins}
        prog=a['program'];assert all(run_prog(prog,x)==y for x,y in zip(ins,outs))
        rem=wall-(time.perf_counter()-start)
        if rem<=0:break
        p,cex=_z3_prove(reference,prog,nin,1000*rem)
        if p=='proved':return {'status':'proved','minimum_chain_length':len(prog),'minimum_fit_length':a['minimum_fit_length'],'program':prog,'program_text':text(prog,nin),'path':a['path'],'start_input':a['start'],'work':work,'wall':time.perf_counter()-start,'samples':ins,'rounds':rounds}
        if p!='counterexample' or cex in ins:return {'status':'unresolved_proof','work':work,'wall':time.perf_counter()-start,'rounds':rounds,'samples':ins}
        ins.append(cex)
    return {'status':'budget','work':work,'wall':time.perf_counter()-start,'rounds':rounds,'samples':ins}
