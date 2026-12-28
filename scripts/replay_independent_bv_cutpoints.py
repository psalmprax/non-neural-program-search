"""Common-subexpression abstraction proves a stronger formula for hard miters.

Syntactically identical exact DSL subexpressions are replaced on both sides
by one fresh arbitrary 64-bit input each, deliberately dropping constraints.
UNSAT in the larger independent-input domain implies original equivalence.
SAT of the abstraction alone is NOT an original counterexample.
"""
import argparse,hashlib,json
from pathlib import Path
from replay_independent_bv import artifacts,ROOT,z3_check,check_equivalence,sha_program
from scientia_x.independent_bv_verify import validate


def expression(p,n):
    env=[("input",i) for i in range(n)]
    for op,args in validate(p,n):
        env.append(("op",op,tuple(env[i] for i in args)))
    return env[-1]

def nodes(e):
    if e[0]=="input":return set()
    result={e}
    for child in e[2]:result.update(nodes(child))
    return result

def size(e):
    return 0 if e[0]=="input" else 1+sum(size(x) for x in e[2])

def abstract_pair(left,right,nin):
    a=expression(left,nin);b=expression(right,nin)
    shared=nodes(a)&nodes(b)
    # Take only maximal common expressions, with deterministic structural order.
    selected=sorted((x for x in shared if not any(x!=y and x in nodes(y) for y in shared)),key=lambda x:(-size(x),repr(x)))
    if not selected:return None
    if nin+len(selected)>32:return None
    cut={x:nin+i for i,x in enumerate(selected)};total=nin+len(selected)
    def rebuild(root):
        p=[];memo={}
        def visit(e):
            if e in cut:return cut[e]
            if e[0]=="input":return e[1]
            if e in memo:return memo[e]
            args=tuple(visit(t) for t in e[2]);k=total+len(p);p.append((e[1],args));memo[e]=k;return k
        r=visit(root)
        # Ensure the DSL return is explicitly the intended leaf.
        if r!=total+len(p)-1:p.append((22,(r,r)))
        return validate(p,total)
    return total,rebuild(a),rebuild(b),selected

def main():
    p=argparse.ArgumentParser();p.add_argument('first_receipt',type=Path);p.add_argument('out',type=Path);p.add_argument('--timeout-ms',type=int,default=3000);a=p.parse_args()
    raw=a.first_receipt.read_bytes();data=json.loads(raw);actual,hashes,_=artifacts(ROOT);assert hashes==data['hashes']
    records={r[:3]:r[3:] for r in actual};rows=[]
    for row in data['rows']:
        if all(x['status']=='unsat' for x in row['positive'].values()):continue
        n,l,r=records[row['corpus'],row['id'],row['arm']]
        out=abstract_pair(l,r,n)
        result={'corpus':row['corpus'],'id':row['id'],'arm':row['arm'],'original_reference_sha256':sha_program(l),'original_candidate_sha256':sha_program(r)}
        if out is None:result['status']='no_abstraction'
        else:
            width,left,right,cut=out
            result.update(status='abstracted',original_inputs=n,abstract_inputs=width,common_subexpressions=cut,abstract_reference=left,abstract_candidate=right,checks={})
            for name in ('bitwuzla','cvc5','z3'):
                res=z3_check(left,right,width,a.timeout_ms) if name=='z3' else check_equivalence(left,right,width,name,a.timeout_ms)
                # Re-label abstract SAT; its witness need not be reachable.
                if res['status']=='sat':res['status']='abstract_sat_not_original_counterexample'
                result['checks'][name]=res
        rows.append(result);print(result,flush=True)
    rep={'scope':'Universal abstraction by exact common subexpressions; UNSAT on unconstrained fresh words implies equality after substitution. Original unabstracted UNKNOWN stays in first receipt.',
         'first_receipt_sha256':hashlib.sha256(raw).hexdigest(),'timeout_ms':a.timeout_ms,'rows':rows}
    a.out.write_text(json.dumps(rep,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
