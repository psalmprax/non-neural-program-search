"""Opt-in 8-line bit-vector CEGIS with a multi-target inverse suffix frontier.

The native xe prefix search sees examples only, never the reference expression.
For each reversible tail op using a known original input, invert the output
vector. Matching one prefix target reconstructs a full candidate; a Z3
counterexample independently refines the shared frontier. This is deliberately
incomplete for arbitrary programs and does not establish global shortestness.
"""
from collections import deque
import random,time
import voc_b64 as V
import xe
from superopt import run_prog,to_z3,text
N={n:i for i,n in enumerate(V.NAMES)}
UNARY={'NOT':'NOT','NEG':'NEG','INC':'DEC','DEC':'INC'}
def actions(nin):
    yield from ((name,-1,0) for name in UNARY)
    for i in range(nin):
        yield ('ADD',i,0)
        yield ('SUB',i,0)
        yield ('SUB',i,1)
        yield ('XOR',i,0)
def invert(action,ys,ins):
    name,i,role=action
    if i<0:return tuple(V.apply(N[UNARY[name]],[y]) for y in ys)
    if name=='ADD':return tuple(V.s64(y-x[i]) for y,x in zip(ys,ins))
    if name=='SUB' and role==0:return tuple(V.s64(y+x[i]) for y,x in zip(ys,ins))
    if name=='SUB' and role==1:return tuple(V.s64(x[i]-y) for y,x in zip(ys,ins))
    if name=='XOR':return tuple(V.s64(y^x[i]) for y,x in zip(ys,ins))
    raise ValueError(action)
def suffix_frontier(outs,ins,nin,max_depth=3,max_targets=8192):
    if not 0<=max_depth<=4 or not 1<=max_targets<=32768:raise ValueError('suffix budget')
    root=tuple(outs);table={root:()};todo=deque([root]);work=0
    while todo:
        t=todo.popleft();path=table[t]
        if len(path)>=max_depth:continue
        for a in actions(nin):
            work+=1;v=invert(a,t,ins)
            if v in table:continue
            if len(table)>=max_targets:return table,work,True
            table[v]=(a,)+path;todo.append(v)
    return table,work,False
def append_suffix(prefix,path,nin,start_input=None):
    out=list(prefix)
    if not out and start_input is None:raise ValueError('empty prefix needs input')
    prev=nin+len(out)-1 if out else start_input
    for name,i,role in path:
        args=(prev,) if i<0 else (i,prev) if role else (prev,i)
        out.append((N[name],args));prev=nin+len(out)-1
    return out
def _z3_prove(reference,candidate,nin,timeout_ms):
    import z3
    ctx=z3.Context();xs=[z3.BitVec(f'x{i}',64,ctx) for i in range(nin)]
    s=z3.Solver(ctx=ctx);s.set(timeout=max(1,int(timeout_ms)))
    s.add(to_z3(reference,xs)!=to_z3(candidate,xs));r=s.check()
    if r==z3.unsat:return 'proved',None
    if r==z3.sat:
        m=s.model();return 'counterexample',tuple(V.s64(m.eval(x,model_completion=True).as_long()) for x in xs)
    return 'unknown',None
def search_task(reference,nin,mode,seed=0,total_max=8,wall=1.5,max_exec=300000,max_values=160000,suffix_depth=3,initial_examples=6):
    """Matched wall and vector-operation caps; every admitted result proves
    same reference on ALL 64-bit inputs. The target spec is only consulted
    for initial outputs, CEGIS counterexample and formal check.
    """
    if mode not in ('stage','long_direct','inverse_suffix'):raise ValueError('mode')
    if not 1<=nin<=2 or not 1<=total_max<=8 or not 1<=initial_examples<=24:raise ValueError('domain')
    rng=random.Random(seed);ins=[]
    while len(ins)<initial_examples:
        x=tuple(V.sample_inputs(rng,['I']*nin))
        if x not in ins:ins.append(x)
    E=xe.Engine(V,long_programs=mode!='stage')
    E.set_partner(True);E.lib.xe_set_max_values(max_values)
    start=time.perf_counter();cpu_start=time.process_time();work=0;native_work=0;reverse_work=0;rounds=[];last=None
    status='budget';proof_time=0.;forward_time=0.;backward_time=0.
    while len(ins)<=24 and work<max_exec:
        if time.perf_counter()-start>=wall:break
        ys=[run_prog(reference,x) for x in ins];task={'sig':['I']*nin,'ins':[list(x) for x in ins],'outs':ys,'out_type':'I'}
        r=None;program=None;table=None;tw=0;btime=0.
        if mode=='inverse_suffix':
            t=time.perf_counter();table,tw,truncated=suffix_frontier(ys,ins,nin,suffix_depth);btime=time.perf_counter()-t;backward_time+=btime;work+=tw;reverse_work+=tw
            # zero-line prefix: input projection already in frontier.
            for j in range(nin):
                vv=tuple(x[j] for x in ins)
                if vv in table and 0<len(table[vv])<=total_max:
                    program=append_suffix([],table[vv],nin,j);break
        remain=min(wall-(time.perf_counter()-start),wall)
        if program is None and remain>0 and work<max_exec:
            t=time.perf_counter()
            if mode=='inverse_suffix':
                targets=list(table);paths=list(table.values());lengths=list(map(len,paths))
                r=E.search_multitarget(task,targets,lengths,total_max=total_max,maxl=max(1,total_max-suffix_depth),max_exec=max_exec-work,time_limit=remain)
                if r['prog'] is not None:
                    i=r['multi_hit'];program=append_suffix(r['prog'],paths[i] if i>=0 else (),nin)
            else:
                r=E.search(task,maxl=min(total_max,6) if mode=='stage' else total_max,max_exec=max_exec-work,time_limit=remain)
                program=r['prog']
            forward_time+=time.perf_counter()-t;work+=r['exec'];native_work+=r['exec']
            if r.get('error'):status='engine_error';last=r;break
        last=r
        rec={'examples':len(ins),'native_exec':r['exec'] if r else 0,'reverse_vectors':tw,'frontier_size':len(table) if table is not None else 0,'native_values':r['values'] if r else 0,'native_cpu':r['cpu'] if r else 0.,'candidate_lines':len(program) if program else None}
        if not program:
            rounds.append(rec);status='no_fit_within_budget';break
        assert len(program)<=total_max and all(run_prog(program,x)==y for x,y in zip(ins,ys))
        remain=wall-(time.perf_counter()-start)
        if remain<=0:rounds.append(rec);status='fit_unproved_budget';break
        t=time.perf_counter();p,cex=_z3_prove(reference,program,nin,max(1,int(remain*1000)));proof_time+=time.perf_counter()-t;rec['proof']=p;rounds.append(rec)
        if p=='proved':
            status='proved';return {'mode':mode,'status':status,'program':program,'lines':len(program),'program_text':text(program,nin),'spent_wall':time.perf_counter()-start,'spent_cpu':time.process_time()-cpu_start,'native_exec':native_work,'reverse_vectors':reverse_work,'total_vector_work':work,'proof_wall':proof_time,'forward_wall':forward_time,'backward_wall':backward_time,'rounds':rounds,'samples':ins}
        if p!='counterexample' or cex in ins or len(ins)>=24:
            status='proof_timeout_or_cap';break
        ins.append(cex)
    return {'mode':mode,'status':status,'program':None,'lines':None,'spent_wall':time.perf_counter()-start,'spent_cpu':time.process_time()-cpu_start,'native_exec':native_work,'reverse_vectors':reverse_work,'total_vector_work':work,'proof_wall':proof_time,'forward_wall':forward_time,'backward_wall':backward_time,'rounds':rounds,'samples':ins}
