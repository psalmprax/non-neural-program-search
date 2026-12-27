"""Reproduce the legal 512-case input ledger and extend exact polynomial ranks.

The observed prefix rows were independently generated/replayed by APEDP. This
script checks all eight legal error-case hash panels, the rare chart witness
syndrome by a scalar GF recurrence, and independently certifies lifted ranks.
It does not run the external generator or claim full successful decoding of
all 512 cases.
"""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from scientia_x.omega_ir_carry_polynomial import compact_polynomial_certificate
from scientia_x.omega_ir_carry_reachability import legal_syndromes

ARTIFACT='3c03fa53dd86be8e2ea3caa5d37597d371bc49426605a57a6ae8d31adc3c2ef3'
PREFIX='b90c59b678de9376d286dc63014dba2255a8f72ba84001fa7bdd0b090ff4d4ff'
RUNTIME='d965e0ad42e7e3a147d4b28d6971a517f772dd79795cfc364be2fe9ffe3a7b80'

def run(path):
    raw=path.read_bytes();r=json.loads(raw)
    if r['artifact_sha256']!=ARTIFACT or r['runtime_sha256']!=RUNTIME or r['prefix']['prefix_sha256']!=PREFIX or r['prefix']['prefix_exclusive_event']!=15160278:raise ValueError("binary/runtime/prefix identity")
    if r['legal_weights']!=[34,35] or r['shot_count']!=512 or len(r['rows'])!=512 or len(r['batch_controls'])!=8:raise ValueError("panel size or scope")
    gen=np.random.default_rng(r['sparse_error_seed'])
    checked=[];cases=[]
    for b,control in enumerate(r['batch_controls']):
        if control['batch']!=b or not control['native_equals_runtime']:raise ValueError("independent native replay missing")
        batch=[]
        for i in range(64):
            weight=34+(i%2);p=gen.choice(4095,size=weight,replace=False);v=gen.integers(1,4096,size=weight)
            case=sorted((int(a),int(c)) for a,c in zip(p,v));legal_syndromes(case)
            batch.append(case)
        h=hashlib.sha256(json.dumps(batch,separators=(',',':')).encode()).hexdigest()
        if h!=control['error_words_sha256']:raise ValueError("legal input case binding")
        cases.extend(batch);checked.append({'batch':b,'sha256':h,'weight34':32,'weight35':32})
    all_rows=r['rows']
    for x,y,f in all_rows:
        if not (0<=x<4096 and 0<=y<4096 and f==int(x==0)):raise ValueError("carry flag")
    ordinary=[(i,x,y) for i,(x,y,f) in enumerate(all_rows) if x and not f]
    if len(ordinary)!=511 or r['ordinary_count']!=511 or r['zero_carry_count']!=0 or any(not x and not y for x,y,f in all_rows):raise ValueError("ordinary count")
    rare=[]
    for w in r['rare_chart_one_nonzero_high']:
        i=w['batch']*64+w['lane']
        if list(map(list,cases[i]))!=w['error_word'] or list(legal_syndromes(cases[i]))!=w['syndromes'] or [w['x'],w['y'],w['flag']]!=all_rows[i] or w['x']!=0 or not w['y'] or w['flag']!=1:raise ValueError("rare witness does not bind to legal cases")
        rare.append(w)
    if len(rare)!=1:raise ValueError("rare chart witness count")
    profiles=[]
    for side,n,vals in (('high',12,[(i,y) for i,x,y in ordinary]),('low',12,[(i,x) for i,x,y in ordinary]),('joint',24,[(i,x|(y<<12)) for i,x,y in ordinary])):
        for d in (1,2,3):
            c=compact_polynomial_certificate(vals,n,d);c['coordinate_group']=side
            rank=c['affine_feature_certificate']['rank']
            if side!='low' and d in (1,2) and rank!=r[('high' if n==12 else 'pair')+('_affine_rank' if d==1 else '_quadratic_affine_rank')]:raise ValueError("independent rank mismatch")
            profiles.append(c)
    return {'scope':'Actual legal high-weight prefix panel cross-checked native/official by APEDP; independent input hashes, rare syndrome, feature rank and nullspace by SCIENTIA-X',
            'source_receipt_sha256':hashlib.sha256(raw).hexdigest(),'artifact_sha256':ARTIFACT,'runtime_sha256':RUNTIME,'prefix_sha256':PREFIX,
            'prefix_exclusive_event':15160278,'sparse_error_seed':r['sparse_error_seed'],'batch_case_hashes_independently_reproduced':checked,
            'sample_size':512,'ordinary_count':511,'actual_rows':all_rows,'rare_chart_one_nonzero_high':rare,
            'feature_profiles':profiles,'full_decode_control_for_this_panel':False,'official_score_run':False,'whole_decoder_emitted':False}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('receipt',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    r=run(a.receipt);a.output.write_text(json.dumps(r,separators=(',',':'),sort_keys=True)+'\n')
    print([(x['coordinate_group'],x['original_width'],x['maximum_degree'],x['nonconstant_monomials'],x['affine_feature_certificate']['rank'],x['nullspace_dimension']) for x in r['feature_profiles']])
