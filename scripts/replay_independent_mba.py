"""Reconstruct Study34 seeded MBA specs, then independently verify target == spec.
The original archive records seed/target/spec-op-count, not the C expression
bytes or hashes; do not claim historical exact source-byte identity.
"""
import argparse,ast,collections,hashlib,json,re,sys,time,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from scientia_x.independent_bv_verify import BACKENDS,integer_eval,parse_text,validate,MASK
BIN={ast.Add:25,ast.Sub:26,ast.Mult:27,ast.BitAnd:21,ast.BitOr:22,ast.BitXor:23}
UN={ast.Invert:0,ast.USub:1}

def parse_c_expression(s,nin):
    if type(s) is not str or len(s)>100000: raise ValueError("spec")
    s=re.sub(r'\b([0-9]+)ull\b',r'\1',s)
    root=ast.parse(s,mode='eval').body
    def read(t):
        if isinstance(t,ast.Name):
            m=re.fullmatch(r'x(0|[1-9][0-9]*)',t.id)
            if not m or int(m.group(1))>=nin:raise ValueError("input")
            return ("input",int(m.group(1)))
        if isinstance(t,ast.Constant) and type(t.value) is int and 0<=t.value<=MASK:return ("const",t.value)
        if isinstance(t,ast.BinOp) and type(t.op) in BIN:return (BIN[type(t.op)],read(t.left),read(t.right))
        if isinstance(t,ast.UnaryOp) and type(t.op) in UN:return (UN[type(t.op)],read(t.operand))
        raise ValueError("unsupported C expression")
    return read(root)

def encode(tree,enc,xs):
    tag,*values=tree
    if tag=="input":return xs[values[0]]
    if tag=="const":return enc.val(values[0])
    return enc.instruction(tag,*[encode(t,enc,xs) for t in values])

def evaluate(tree,xs):
    tag,*values=tree
    if tag=="input":return xs[values[0]]&MASK
    if tag=="const":return values[0]
    a=[evaluate(x,xs) for x in values]
    return integer_eval(((tag,tuple(range(len(a)))),),a)

def verify(tree,target,nin,name,timeout):
    t=time.perf_counter();enc=BACKENDS[name](timeout)
    xs=[enc.var(i) for i in range(nin)]
    status,w=enc.solve(enc.neq(encode(tree,enc,xs),enc.program(target,xs)),xs)
    if status=="sat":assert integer_eval(target,w)!=evaluate(tree,w)
    return {'status':status,'counterexample':w,'seconds':time.perf_counter()-t}

def restore_without_solver_gating(mba_tasks,seed,n):
    # All three archived cohorts report zero unknown-at-generation exclusions.
    # Reconstruct the deterministic generator while skipping its time-sensitive
    # Z3 filter; independent proof checks below replace that filter.
    rng=random.Random(seed);seen=set();rows=[]
    while len(rows)<n:
        nin=rng.choice((1,2));L=rng.choice((1,2,3))
        prog,target=mba_tasks._random_target(nin,L,rng)
        probes=mba_tasks._probe(nin,rng)
        outs=tuple(mba_tasks._run(prog,p) for p in probes)
        if len(set(outs))==1 or any(outs==tuple(p[i] for p in probes) for i in range(nin)):continue
        if (nin,outs) in seen:continue
        spec=mba_tasks.obfuscate(target,rng.randint(2,4),rng)
        seen.add((nin,outs))
        rows.append({'id':f'S{seed}-{len(rows):03d}','nin':nin,'target_text':mba_tasks._text(prog,nin),
                     'target_lines':L,'spec_ops':mba_tasks.n_ops(spec),'spec':mba_tasks.to_c(spec)})
    return rows

def main():
    import mba_tasks
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--timeout-ms',type=int,default=3000);a=p.parse_args()
    rows=[];hashes={};start=time.perf_counter()
    for corpus in ('test','dev_seed1','dev_seed2'):
        f=ROOT/'results'/'study34'/f'{corpus}.json';raw=f.read_bytes();data=json.loads(raw)
        hashes[corpus]=hashlib.sha256(raw).hexdigest()
        if data.get('skipped_unknown_at_generation')!=0:raise ValueError("unreconstructable skipped cohort")
        restored=restore_without_solver_gating(mba_tasks,data['seed'],data['n'])
        if len(restored)!=len(data['rows']):raise ValueError("generation mismatch")
        for r,t in zip(data['rows'],restored):
            if (r['id'],r['nin'],r['target'],r['target_lines'],r['spec_ops'])!=(t['id'],t['nin'],t['target_text'],t['target_lines'],t['spec_ops']):
                raise ValueError("restored archive metadata mismatch")
            n=r['nin'];target=parse_text(r['target'],n);tree=parse_c_expression(t['spec'],n)
            row={'corpus':corpus,'id':r['id'],'reconstructed_spec_sha256':hashlib.sha256(t['spec'].encode()).hexdigest(),
                 'metadata_match':True,'checks':{b:verify(tree,target,n,b,a.timeout_ms) for b in BACKENDS}}
            rows.append(row)
        print(corpus,len(rows),flush=True)
    report={'scope':'Reconstructed MBA C expressions via exact current generator, matched seed/id/nin/target/spec-op-count; all archived skip counts zero, restored without time-sensitive Z3 gating; AST whitelist independently interpreted, all B64 wrap-around. Original spec byte hashes unavailable; target equivalence transitive with archived-program replay.',
            'generating_source_sha256':hashlib.sha256((ROOT/'src/mba_tasks.py').read_bytes()).hexdigest(),
            'receipt_hashes':hashes,'cases':len(rows),'timeout_ms':a.timeout_ms,
            'summary':{b:dict(collections.Counter(r['checks'][b]['status'] for r in rows)) for b in BACKENDS},
            'seconds':time.perf_counter()-start,'rows':rows}
    a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print({k:v for k,v in report.items() if k!='rows'})
if __name__=='__main__':main()
