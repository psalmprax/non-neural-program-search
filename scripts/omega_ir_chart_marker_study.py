"""Conditional, exact reversible chart marker study on source-identified gauge.

External code is read and hashed only, never imported or executed.
"""
import argparse
import hashlib
import io
import json
from collections import Counter
from pathlib import Path
import zipfile
from scientia_x.omega_ir_chart_marker import (allowed,marker,check_small,check_reserved,
    reserved_bit_circuit,dirty_chain,evaluate,gauge)
from apedp_dyn.omega_qdc_virtual import simulate


def study(archive,source_receipt):
    p=json.loads(source_receipt.read_text())
    if p['binary_sha256']!='3c03fa53dd86be8e2ea3caa5d37597d371bc49426605a57a6ae8d31adc3c2ef3' or p['chart_flag_wire']!=874:
        raise ValueError('unexpected public gauge')
    code='generators/dqi/repo/tools/dqi_pair_v12/confluent_ext.py';nested='generators/dqi/repo/tools/dqi_public_syed_v12/dqi_source_zip';rolling='dqi_source/src/controller_work/night_c27/controller/rolling_tail.py'
    with zipfile.ZipFile(archive) as z,zipfile.ZipFile(io.BytesIO(z.read(nested))) as inner:
        a=z.read(code);b=inner.read(rolling)
    actual={code:hashlib.sha256(a).hexdigest(),nested+':'+rolling:hashlib.sha256(b).hexdigest()}
    if actual!=p['source_member_sha256']:raise ValueError('source hashes mismatch')
    for key in (b'gauge = Tail.gauge_prefix(builder, carry)',b'carry[:12])',b'Tail.gauge_return(builder, carry, gauge)',b'carry <- d/n',b'b.swap(W1, carry)'):
        if key not in a:raise ValueError('source contract mismatch')
    for key in (b'The 24-bit carry must be nonzero',b'zero_xor(builder, carry[:12], flag[0])',b'builder.cswap(flag[0], carry[:12], carry[12:])'):
        if key not in b:raise ValueError('gauge source mismatch')
    # The published fallback/last-unit contract admits arbitrary nonzero pivots
    # as a *word-level abstraction*. It does not imply actual DQI reachability.
    fiber=[]
    for m in (2,3,4,12):
        q=1<<m
        fiber.append({'m':m,'nonzero_pairs':q*q-1,'same_low_nonzero_capacity':q*(q-1),'deficit':q-1,
                      'per_low_unrestricted_inputs':q+1,'per_low_high_capacity':q,
                      'marker_restricted_inputs':q*(q-1),
                      'outside_marker_collisions':sum(gauge(a,marker(a,'zero'))[:2]==gauge(0,a)[:2] for a in range(1,q))})
    small=[check_small(m,k) for m in (2,3,4) for k in ('zero','one','diagonal')]
    reserved=[check_reserved(m) for m in (2,3,4,5)]
    m=12;n=2*m;f=n-1;positive=dirty_chain(n,tuple(range(m)),f,tuple(range(m,n-1)))
    events=[(49,tuple(q),None,None) for _,*q in positive]
    vals,phase=simulate(events,{})
    expected={i:({1<<i,(1<<m)-1} if i==f else {1<<i}) for i in range(n)}
    if phase or any(vals.get(i,{1<<i})!=v for i,v in expected.items()):raise ValueError('dirty chain ANF')
    negative=events[:-1];bad,_=simulate(negative,{})
    if all(bad.get(i,{1<<i})==v for i,v in expected.items()):raise AssertionError('missing CCX accepted')
    gates=reserved_bit_circuit(12);counts=Counter(g[0] for g in gates)
    # Exact zero-low case proof uses Boolean top bit t, after CX x_top=t;
    # negative zero predicate is 1^t, hence stored flag t^(1^t)=1.
    # Ordinary x !=0 has y_top=0, CX no-op, negative predicate false, f=0.
    # Remaining Fredkin gates move lower bits according to f and never alter t.
    q=1<<m;top=q//2;bad_in=1|(top<<m);bad_out=evaluate(n,gates,bad_in)
    if bad_out&(q-1)==1:raise AssertionError('expected non-admitted counterexample')
    return {'scope':'Conditional marker representation, no legal carry domain established; no full decoder',
            'source_receipt_sha256':hashlib.sha256(source_receipt.read_bytes()).hexdigest(),'source_member_sha256':actual,
            'binary_sha256':p['binary_sha256'],'chart_flag_wire':p['chart_flag_wire'],'old_idle_events':p['idle_gap_events'],
            'fiber_necessity_sufficiency':'For every a!=0, |{y:(a,y) legal}|+1_{(0,a) legal}<=2^m; a marker is available iff the inequality holds.',
            'fiber_cardinality':fiber,'generic_marker_small':small,'reserved_bit_small':reserved,
            'reserved_bit_contract':'original x!=0 implies high MSB(y)=0; (0,y!=0) arbitrary',
            'candidate24':{'width':24,'scratch':0,'admitted_inputs':(q-1)*(q//2+1),'case_proof':{'ordinary':'x!=0 and y_top=0 makes the zero toggle and controlled swaps inactive','zero_low':'after CX x_top=t, zero toggle 1^t, flag becomes t^(1^t)=1; swap lower pairs'},
                           'positive_dirty_chain_independent_anf':{'status':'EXACT_ARBITRARY_INPUT_ANF','n':n,'controls':m,'dirty_bits_restored':m-2,'CCX':len(events),'phase_zero':True},
                           'mutation_rejected':'missing_borrowed_chain_CCX','prefix_gate_counts':dict(counts),'return_gate_counts':dict(counts),
                           'pair_ccx':2*counts['CCX'],'reported_source_pair_ccx':45,'extra_ccx':2*counts['CCX']-45,'gates':gates,
                           'outside_contract_counterexample':{'input':[1,top],'output':[bad_out&(q-1),bad_out>>m],'old_low':1}},
            'actual_reachability_proven':False,'whole_decoder_emitted':False}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('archive',type=Path);parser.add_argument('source_receipt',type=Path);parser.add_argument('output',type=Path)
    a=parser.parse_args();r=study(a.archive,a.source_receipt);a.output.write_text(json.dumps(r,separators=(',',':'))+'\n')
    print(r['candidate24']['prefix_gate_counts'],r['candidate24']['positive_dirty_chain_independent_anf'],r['candidate24']['outside_contract_counterexample'])
