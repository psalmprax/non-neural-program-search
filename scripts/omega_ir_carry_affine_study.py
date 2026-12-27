"""Cross-repo analysis of independent exact public artifact value-prefix receipts.

Does not execute the external source archive. Independent actual-circuit
certificates must be supplied by APEDP, along with exact legal error cases.
"""
import argparse,hashlib,json,zipfile
from pathlib import Path
from collections import Counter
from scientia_x.omega_ir_carry_reachability import legal_syndromes,carry_reference,DomainFailure
from scientia_x.omega_ir_carry_affine import rank_hypotheses

BINARY_SHA='3c03fa53dd86be8e2ea3caa5d37597d371bc49426605a57a6ae8d31adc3c2ef3'
SOURCE_FILE='generators/dqi/repo/tools/dqi_pair_v12/confluent_ext.py'
SOURCE_SHA='1c65ab0d826a091440ed63fdbce55ac3c2f01dedd337b1afa3444ce34a268da6'
PREFIX_EVENT=15160278

def analyze(path,archive,word_model=True):
    r=json.loads(path.read_text())
    if r['source_sha256']!=BINARY_SHA or r['prefix']['prefix_exclusive_event']!=PREFIX_EVENT:
        raise ValueError('actual binary/prefix identity mismatch')
    if r['field_modulus']!=0x1053 or r['primitive_element']!=2 or r['legal_weight_max']!=35:
        raise ValueError('benchmark field mismatch')
    with zipfile.ZipFile(archive) as z:
        a=z.read(SOURCE_FILE)
    if hashlib.sha256(a).hexdigest()!=SOURCE_SHA:raise ValueError('source mismatch')
    for word in (b'CARRY_ERASE = True',b'FIRST_TEST = 19',b'gauge = Tail.gauge_prefix(builder, carry)',b'carry <- d/n',b'b.swap(W1, carry)',b'e ^= sqrt(c1) n',b'confluent_U'):
        if word not in a:raise ValueError('word model contract missing')
    errors=r['panel_cases'];panels=r['panels'];rows=panels[0]['carry_rows']
    if any(p['carry_rows']!=rows for p in panels[1:]):raise ValueError('prefix value differs by sampled branch; cannot claim common row panel')
    if len(errors)!=len(rows):raise ValueError('case binding mismatch')
    for e in errors:legal_syndromes(e)
    for p in panels:
        x=p.get('first_counterexample')
        if x and list(legal_syndromes(x['sparse_errors']))!=x['syndromes']:
            raise ValueError('actual diagnostic syndrome does not match independent field')
    panel_results=[]
    for threshold in (0,17,34):
        if any(len(e)>=threshold and row[0]!=0 for e,row in zip(errors,rows)):
            panel_results.append(rank_hypotheses(rows,errors,threshold))
    comparison=[]
    if word_model:
        for i,(e,row) in enumerate(zip(errors,rows)):
            try:
                result=carry_reference(legal_syndromes(e));v=list(result['carry'])
                comparison.append({'index':i,'weight':len(e),'word_model_carry':v,'actual_carry':row[:2],'match':v==row[:2]})
            except DomainFailure as exc:
                comparison.append({'index':i,'weight':len(e),'domain_failure':str(exc),'actual_carry':row[:2]})
    summary=dict(Counter('domain_failure' if 'domain_failure' in x else 'match' if x['match'] else 'mismatch' for x in comparison))
    return {'receipt_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'source_sha256':SOURCE_SHA,'binary_sha256':BINARY_SHA,
            'prefix_exclusive_event':PREFIX_EVENT,'prefix_sha256':r['prefix']['prefix_sha256'],'independent_receipt_status':r['status'],
            'panel_cases':errors,'actual_carry_rows':rows,'sampled_value_panels_identical':len(panels),
            'full_decoder_control':r.get('full_decoder_control'),
            'affine_falsifiers':panel_results,'word_reference_scope':'source-derived unhoisted value recurrence checked by formal derivative Wronskian after each node; optimized full-gate agreement not assumed',
            'word_model_comparison':comparison,'word_model_comparison_counts':summary,'word_model_transfer_admitted':False,
            'full_phase_proof':False,'whole_decoder_emitted':False}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('receipt',type=Path);p.add_argument('archive',type=Path);p.add_argument('output',type=Path);p.add_argument('--skip-word-model',action='store_true');a=p.parse_args()
    result=analyze(a.receipt,a.archive,not a.skip_word_model);a.output.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(result['word_model_comparison_counts'],[(x['minimum_error_weight'],x['ordinary_nonzero_low_count'],x['high_affine']['rank'],x['carry_affine']['rank']) for x in result['affine_falsifiers']])
