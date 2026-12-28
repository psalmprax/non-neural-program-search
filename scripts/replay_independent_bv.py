"""Re-prove every admitted B64 program in explicitly selected frozen stage receipts.
No default search changes, no use of sampled equality as proof. Separate solver
encodings and all SAT witnesses independently evaluated.
"""
from pathlib import Path
import argparse,collections,hashlib,importlib.metadata,json,random,sys,time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from scientia_x.independent_bv_verify import (BACKENDS,OP_NAMES,check_equivalence,integer_eval,parse_text,validate)


def read(path):
    raw=path.read_bytes()
    return json.loads(raw),hashlib.sha256(raw).hexdigest()


def sha_program(p):
    return hashlib.sha256(json.dumps(p,separators=(',',':')).encode()).hexdigest()


def z3_check(a,b,nin,timeout):
    # Existing stage encoder is a deliberately different comparison, not
    # imported by the independent checker or either of its encoders.
    import z3
    from superopt import to_z3
    t=time.perf_counter();ctx=z3.Context();xs=[z3.BitVec(f'z{i}',64,ctx) for i in range(nin)]
    s=z3.Solver(ctx=ctx);s.set(timeout=timeout);s.add(to_z3(a,xs)!=to_z3(b,xs));r=str(s.check())
    w=[s.model().eval(x,model_completion=True).as_long() for x in xs] if r=='sat' else None
    if r=='sat':assert integer_eval(a,w)!=integer_eval(b,w)
    return {'status':r,'counterexample':w,'seconds':time.perf_counter()-t}


def artifacts(root):
    records=[];hashes={};skipped=collections.Counter()
    for prefix in ('long_programs','long_chain'):
        f=root/'results'/f'{prefix}_frozen_v1.json';r=root/'results'/f'{prefix}_receipt_v1.json'
        fixture,fh=read(f);receipt,rh=read(r)
        if fh!=receipt['fixture_sha256']:raise ValueError("fixture hash mismatch")
        if len(fixture['cases'])!=len(receipt['rows']):raise ValueError("row coverage mismatch")
        for p,h in ((f,fh),(r,rh)):hashes[str(p.relative_to(root))]=h
        seen=set()
        for case,row in zip(fixture['cases'],receipt['rows']):
            if case['id']!=row['id'] or row['id'] in seen:raise ValueError("case alias or misalignment")
            seen.add(row['id'])
            arms=row['arms'] if prefix=='long_programs' else {'chain':row['chain'],'native_long':row['native_long']}
            for arm,a in arms.items():
                if a['status']!='proved':
                    skipped[prefix]+=1;continue
                nin=case['nin'];ref=validate(case['reference'],nin);candidate=validate(a['program'],nin)
                records.append((prefix,row['id'],arm,nin,ref,candidate))
    for name in ('test','dev_seed1','dev_seed2'):
        file=root/'results'/'study34'/f'{name}.json';d,h=read(file);hashes[str(file.relative_to(root))]=h
        if d['n']!=len(d['rows']):raise ValueError("study34 coverage mismatch")
        seen=set()
        for row in d['rows']:
            if row['id'] in seen:raise ValueError("duplicate study34 row")
            seen.add(row['id'])
            nin=row['nin'];ref=parse_text(row['target'],nin)
            for arm,a in row['arms'].items():
                if a['status']!='proved':
                    skipped[f'study34/{name}']+=1;continue
                candidate=parse_text(a['program'],nin)
                records.append((f'study34/{name}',row['id'],arm,nin,ref,candidate))
    return records,hashes,dict(skipped)


def opcode_controls(timeout):
    """Concrete semantic anchor for all ABI opcodes, including unused ones."""
    rng=random.Random(741862)
    vals=[0,1,2,63,64,65,127,128,(1<<63)-1,1<<63,(1<<63)+1,(1<<64)-1,(1<<64)-2,0x5555555555555555,0xAAAAAAAAAAAAAAAA]
    vals += [rng.getrandbits(64) for _ in range(17)]
    rows=[]
    for f,name in enumerate(OP_NAMES):
        nin=1 if f<=20 else 2;p=((f,tuple(range(nin))),)
        samples=[(x,) if nin==1 else (x,vals[(i*7+3)%len(vals)]) for i,x in enumerate(vals)]
        r={'opcode':name,'vectors':len(samples)}
        for b,cls in BACKENDS.items():
            enc=cls(timeout)
            differences=[]
            for xs in samples:
                result=enc.program(p,[enc.val(x) for x in xs])
                differences.append(enc.neq(result,enc.val(integer_eval(p,xs))))
            status,_=enc.solve(enc.any(differences),[])
            r[b]=status
        rows.append(r)
    return rows


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path);parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--timeout-ms',type=int,default=5000)
    args=parser.parse_args();t=time.perf_counter()
    records,hashes,skipped=artifacts(args.root.resolve())
    results=[]
    for corpus,id,arm,nin,ref,candidate in records:
        # Distinct output control is always non-equivalent modulo 2^64.
        neg=candidate+((0,(nin+len(candidate)-1,)),)
        row={'corpus':corpus,'id':id,'arm':arm,'nin':nin,'reference_sha256':sha_program(ref),'candidate_sha256':sha_program(candidate),
            'reference_lines':len(ref),'candidate_lines':len(candidate),'positive':{},'negative':{}}
        for name in (*BACKENDS,'z3'):
            for key,other in (('positive',candidate),('negative',neg)):
                res=z3_check(ref,other,nin,args.timeout_ms) if name=='z3' else check_equivalence(ref,other,nin,name,args.timeout_ms)
                row[key][name]=res
        results.append(row)
        if len(results)%20==0:print(f'checked {len(results)}/{len(records)}',flush=True)
    controls=opcode_controls(args.timeout_ms)
    group=collections.defaultdict(list)
    for row in results:group[row['corpus']].append(row)
    summary={}
    for corpus,rs in group.items():
        summary[corpus]={'admitted_artifacts':len(rs),'all_three_positive_unsat':sum(all(x['status']=='unsat' for x in r['positive'].values()) for r in rs),
                        'all_three_negative_sat':sum(all(x['status']=='sat' for x in r['negative'].values()) for r in rs),
                        'positive':{s:dict(collections.Counter(r['positive'][s]['status'] for r in rs)) for s in (*BACKENDS,'z3')},
                        'negative':{s:dict(collections.Counter(r['negative'][s]['status'] for r in rs)) for s in (*BACKENDS,'z3')}}
    out={'scope':'B64 all-input equivalence, long fixtures archived reference, study34 archived planted target (not regenerated MBA expression); dedicated NOT-output negative controls; solver UNSAT decisions not externally checked proof certificates.',
        'solver_versions':{k:importlib.metadata.version(k) for k in ('bitwuzla','cvc5','z3-solver')},'timeout_ms':args.timeout_ms,
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'checker_sha256':hashlib.sha256((ROOT/'src/scientia_x/independent_bv_verify.py').read_bytes()).hexdigest(),
        'hashes':hashes,'nonproved_arms_excluded':skipped,'summary':summary,
        'opcode_controls':controls,'seconds':time.perf_counter()-t,'rows':results}
    args.out.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in out.items() if k not in ('rows','opcode_controls')},indent=2),flush=True)
if __name__=='__main__':main()
