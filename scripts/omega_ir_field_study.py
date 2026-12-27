"""Reproduce the bounded GF4096 projective basis search with pinned siblings.

Usage: PYTHONPATH=src:<GTC>/src:<APEDP> python scripts/omega_ir_field_study.py
       <LOOP>/docs/evidence/omega-gf12-rank42-baseline.json <output.json>
"""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter
from scientia_x.omega_ir_field_search import candidates, gf4_candidates
from axiom_gtc.omega_dataflow_frames import compile_shared
from apedp_dyn.omega_field_isotopy_certificate import product, verify_terms
from apedp_dyn.omega_trace_certificate import verify_compiled


def study(source, generators=8, shortlist=864, family="gf8-projective"):
    start = perf_counter()
    base = json.loads(source.read_text())
    if base['modulus'] != 4179 or len(base['terms']) != 42:
        raise ValueError('unexpected baseline')
    T = [[product(1<<i,1<<j,base['modulus']) for j in range(12)] for i in range(12)]
    ps = ('original','reverse','greedy','near')
    seeds = (0,1,2)
    def evaluate(terms):
        proof = verify_terms(T,terms)
        scored=[]
        for p in ps:
            for s in seeds:
                g=compile_shared(12,12,terms,policy=p,seed=s)
                scored.append((len(g),p,s,g))
        _,p,s,g=min(scored,key=lambda x:x[:3])
        comp=verify_compiled(T,[1<<i for i in range(12)],g)
        return {'terms':terms,'policy':p,'seed':s,'certificate':proof,'compiled':comp,'gates':g,'count':len(g)}
    b = evaluate(base['terms'])
    if family not in ("gf8-projective","gf4-crt"):raise ValueError("unknown family")
    all_candidates = list((candidates if family=="gf8-projective" else gf4_candidates)(generators))
    field_key="points" if family=="gf8-projective" else "quadratics"
    ranked = sorted(all_candidates,key=lambda x:(x['independent_frame_cx'],x['root'],x['w'],x[field_key]))
    # Verify all candidates, including the uncompiled screen, against a separate implementation.
    for r in ranked:
        verify_terms(T,r['terms'])
    outcomes=[]
    # Every candidate and baseline receives the same 12 lowering choices.
    for r in ranked[:shortlist]:
        sc=evaluate(r['terms']); outcomes.append({**r,**sc})
    best=min(outcomes,key=lambda x:(x['count'],x['independent_frame_cx'],x['root'],x['w'],x[field_key]))
    bad=[list(t) for t in best['terms']];bad[0][2]^=1
    bad_gates=list(best['gates']);bad_gates.pop(next(i for i,g in enumerate(bad_gates) if g[0]=='CCX'))
    negatives={}
    for key,check in [('mutated_tensor',lambda:verify_terms(T,bad)),('removed_ccx',lambda:verify_compiled(T,[1<<i for i in range(12)],bad_gates))]:
        try:check()
        except ValueError as ex:negatives[key]=str(ex)
        else:raise AssertionError('negative control accepted: '+key)
    return {'scope':'Pinned DQI GF4096 polynomial primitive; no transformed decoder or official score','family':family,
            'baseline_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
            'baseline':b,'candidate':best,'candidates_exactly_checked':len(ranked),
            'shortlist_compiled':len(outcomes),'policies':list(ps),'seeds':list(seeds),
            'baseline_independent_frame_cx':2*sum(a.bit_count()+b.bit_count()+c.bit_count()-3 for a,b,c in base['terms']),
            'shortlist':[{k:r[k] for k in ('root','w',field_key,'independent_frame_cx','count','policy','seed')} for r in outcomes],
            'negative_controls':negatives,'wall_seconds':perf_counter()-start,'complete_decoder_emitted':False}


def add_comparator(result,path):
    """Independently verify the stronger contemporaneous R1 GTC artifact."""
    artifact=json.loads(path.read_text()); T=artifact['source_tensor']
    if T!=[[product(1<<i,1<<j,4179) for j in range(12)]for i in range(12)]:
        raise ValueError('GTC comparator has different field coordinates')
    verify_terms(T,artifact['terms'])
    cert=verify_compiled(T,[1<<i for i in range(12)],artifact['gates'])
    result['gtc_r1_comparator']={'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                                 'certificate':cert,'count':len(artifact['gates']),
                                 'field':artifact['field']}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('source',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--generators',type=int,default=8);parser.add_argument('--shortlist',type=int,default=864)
    parser.add_argument('--gtc-comparator',type=Path)
    parser.add_argument('--family',choices=('gf8-projective','gf4-crt'),default='gf8-projective')
    args=parser.parse_args();result=study(args.source,args.generators,args.shortlist,args.family)
    if args.gtc_comparator:
        add_comparator(result,args.gtc_comparator)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print({k:result[k] for k in ('candidates_exactly_checked','shortlist_compiled','negative_controls','wall_seconds')})
    print(result['baseline']['compiled'],result['candidate']['compiled'])
