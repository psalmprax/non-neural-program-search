"""Resolve direct MBA solver UNKNOWN by checking every actual rewrite in context.
Each local identity is proved with fresh arbitrary words for its operands.
The original AST trace is reconstructed from the archived zero-skipped RNG
sequence; every context and the exact reconstructed C expression are checked.
"""
import argparse,hashlib,json,random,time
from pathlib import Path
from replay_independent_mba import ROOT,parse_c_expression,encode,evaluate,verify
from scientia_x.independent_bv_verify import BACKENDS,parse_text,integer_eval

OPS={'add':25,'sub':26,'mul':27,'and':21,'or':22,'xor':23,'not':0,'neg':1}
def convert(e):
    if e[0]=='x':return ('input',e[1])
    if e[0]=='c':return ('const',e[1])
    if e[0] not in OPS:raise ValueError("operator")
    return (OPS[e[0]],*[convert(a) for a in e[1:]])

def c_syntax(tree):
    tag,*values=tree
    if tag in ('input','const'):return tree
    if tag==1:return (26,('const',0),c_syntax(values[0]))
    return (tag,*[c_syntax(x) for x in values])

def get(tree,path):
    for i in path:
        if not 1<=i<len(tree):raise ValueError("bad path")
        tree=tree[i]
    return tree

def replace(tree,path,value):
    if not path:return value
    i=path[0]
    if not 1<=i<len(tree):raise ValueError("bad path")
    return (*tree[:i],replace(tree[i],path[1:],value),*tree[i+1:])

def abstract(old,new):
    # Constant operands remain constants. Exact nonconstant operands become
    # fresh arbitrary words. The same subtree uses the same variable in both.
    unique=[]
    for operand in old[1:]:
        if operand[0]!='const' and operand not in unique:unique.append(operand)
    def sub(e):
        if e in unique:return ('input',unique.index(e))
        if e[0]=='const':return e
        if e[0]=='input':raise ValueError("unaccounted input")
        return (e[0],*[sub(x) for x in e[1:]])
    return max(1,len(unique)),sub(old),sub(new),unique

def local_proof(a,b,n,backend,timeout):
    start=time.perf_counter();enc=BACKENDS[backend](timeout)
    xs=[enc.var(i) for i in range(n)]
    status,w=enc.solve(enc.neq(encode(a,enc,xs),encode(b,enc,xs)),xs)
    if status=='sat':assert evaluate(a,w)!=evaluate(b,w)
    return {'status':status,'counterexample':w,'seconds':time.perf_counter()-start}

def restore(seed,n):
    import mba_tasks as m
    rng=random.Random(seed);seen=set();rows=[]
    while len(rows)<n:
        nin=rng.choice((1,2));L=rng.choice((1,2,3));prog,target=m._random_target(nin,L,rng)
        probes=m._probe(nin,rng);outs=tuple(m._run(prog,p) for p in probes)
        if len(set(outs))==1 or any(outs==tuple(p[i] for p in probes) for i in range(nin)):continue
        if (nin,outs) in seen:continue
        steps=rng.randint(2,4);spec=target;trace=[]
        for _ in range(steps):
            paths=m._paths(spec)
            if not paths:break
            path=rng.choice(paths);old=m._get(spec,path)
            new=rng.choice(m.RULES[old[0]])(*old[1:])
            trace.append((path,convert(old),convert(new)))
            spec=m._replace(spec,path,new)
        seen.add((nin,outs))
        rows.append({'id':f'S{seed}-{len(rows):03d}','nin':nin,'target':m._text(prog,nin),'target_lines':L,'spec_ops':m.n_ops(spec),'spec':m.to_c(spec),
                     'initial_tree':convert(target),'final_tree':convert(spec),'trace':trace})
    return rows

def main():
    p=argparse.ArgumentParser();p.add_argument('direct',type=Path);p.add_argument('out',type=Path);p.add_argument('--timeout-ms',type=int,default=3000);a=p.parse_args()
    raw=a.direct.read_bytes();direct=json.loads(raw);rows=[];start=time.perf_counter()
    pending={(r['corpus'],r['id']) for r in direct['rows'] if any(c['status']=='unknown' for c in r['checks'].values())}
    for corpus in ('test','dev_seed1','dev_seed2'):
        f=ROOT/'results'/'study34'/f'{corpus}.json';buf=f.read_bytes();data=json.loads(buf)
        assert hashlib.sha256(buf).hexdigest()==direct['receipt_hashes'][corpus] and data['skipped_unknown_at_generation']==0
        tasks=restore(data['seed'],data['n'])
        for r,t in zip(data['rows'],tasks):
            assert all(r[k]==t[k] for k in ('id','nin','target','target_lines','spec_ops'))
            if (corpus,r['id']) not in pending:continue
            n=t['nin'];target=parse_text(r['target'],n)
            initial=t['initial_tree'];current=initial
            row={'corpus':corpus,'id':r['id'],'reconstructed_spec_sha256':hashlib.sha256(t['spec'].encode()).hexdigest(),
                 'initial_target_checks':{b:verify(initial,target,n,b,a.timeout_ms) for b in BACKENDS},'edges':[]}
            for path,old,new in t['trace']:
                assert get(current,path)==old
                count,left,right,operands=abstract(old,new)
                row['edges'].append({'path':path,'old':old,'new':new,'abstract_inputs':count,'operands':operands,'abstract_left':left,'abstract_right':right,
                                     'checks':{b:local_proof(left,right,count,b,a.timeout_ms) for b in BACKENDS}})
                current=replace(current,path,new)
            assert current==t['final_tree'] and c_syntax(current)==parse_c_expression(t['spec'],n)
            assert row['reconstructed_spec_sha256']==next(r['reconstructed_spec_sha256'] for r in direct['rows'] if (r['corpus'],r['id'])==(corpus,t['id']))
            rows.append(row)
    report={'scope':'Exact reconstructed rewrite path, independent context check; local universally quantified operand-substitution proofs compose with initial target equality. No historical C byte archive.',
            'direct_receipt_sha256':hashlib.sha256(raw).hexdigest(),'timeout_ms':a.timeout_ms,'cases':len(rows),
            'checked_edges':sum(len(r['edges']) for r in rows),'summary':{b:sum(r['initial_target_checks'][b]['status']=='unsat' and all(e['checks'][b]['status']=='unsat' for e in r['edges']) for r in rows) for b in BACKENDS},
            'seconds':time.perf_counter()-start,'rows':rows}
    assert len(rows)==len(pending)
    a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print({k:v for k,v in report.items() if k!='rows'})
if __name__=='__main__':main()
