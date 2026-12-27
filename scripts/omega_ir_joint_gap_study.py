"""Joint selection and exact endpoint proof on first two actual R4 projected windows.

Candidate intervals refer to one exact stream, never R4 virtual or LOOP-local streams.
The pressure objective is one authenticated historical source witness, not global width.
"""
import argparse
import collections
import gzip
import hashlib
import json
from pathlib import Path
from itertools import combinations
from functools import lru_cache
from apedp_dyn.omega_qdc_certificate import digest
from apedp_dyn.omega_qdc_measurement import verify_instrument, Algebra, _instrument
from omega_ir_gap_study import step,value,measurement_bridge


def controls(h):
    return _controls(tuple(h['after']))


@lru_cache(maxsize=4096)
def _controls(masks):
    out=set()
    for mask in masks:
        while mask:
            bit=mask&-mask;out.add(bit.bit_length()-1);mask^=bit
    return frozenset(out)


def valid_order(chosen):
    """Return per-coordinate restore order, or reject dependency/interval conflict."""
    by_end=collections.defaultdict(list)
    for i,h in enumerate(chosen):by_end[h['gap'][1]].append(i)
    for i,j in combinations(range(len(chosen)),2):
        x,y=chosen[i],chosen[j];a,b=x['gap'];c,d=y['gap']
        if x['q']==y['q'] and max(a,c)<min(b,d):return None
        if y['q'] in controls(x) and c<b<d:return None
        if x['q'] in controls(y) and a<d<b:return None
    endpoints={}
    for t,ids in by_end.items():
        remaining=set(ids);order=[]
        while remaining:
            blocked={i for i in remaining if any(chosen[j]['q'] in controls(chosen[i]) for j in remaining-{i})}
            choices=remaining-blocked
            if not choices:return None
            i=min(choices,key=lambda k:chosen[k]['q']);remaining.remove(i);order.append(i)
        endpoints[t]=order
    return endpoints


def objective(chosen,witness,live,radius=500):
    count=len({h['q'] for h in chosen if h['q'] in live and h['gap'][0]<=witness<h['gap'][1]})
    coverage=sum(max(0,min(witness+radius,h['gap'][1])-max(witness-radius,h['gap'][0])) for h in chosen)
    return count,coverage,-sum(h['ccx_added'] for h in chosen),-sum(h['instruction_added'] for h in chosen),-len(chosen)


def choose(candidates,witness,live,ccx_budget,bit_budget=6,op_budget=128,beam=64):
    """Bounded reproducible beam over candidate subsets; no global optimality."""
    ordered=sorted(candidates,key=lambda h:(-int(h['q'] in live and h['gap'][0]<=witness<h['gap'][1]),-max(0,min(witness+500,h['gap'][1])-max(witness-500,h['gap'][0])),h['ccx_added'],h['q'],h['gap']))
    states=[()];evaluated=0
    for h in ordered:
        expanded=list(states)
        for s in states:
            if len(s)>=bit_budget:continue
            v=s+(h,)
            if -objective(v,witness,live)[2]>ccx_budget or -objective(v,witness,live)[3]>op_budget:continue
            evaluated+=1
            if valid_order(v) is not None:expanded.append(v)
        states=sorted(expanded,key=lambda x:objective(x,witness,live),reverse=True)[:beam]
    return states[0],evaluated


def independent_endpoint(events,depths,h,end):
    q=h['q'];a=h['gap'][0];prem=h['clean_premise']
    if not prem<=a<end<=h['gap'][1]:raise ValueError('subinterval boundary')
    if any(q in e[1] for e in events[a:end]) or depths[a] or depths[end]:raise ValueError('non-idle or guard')
    p={1<<h.get('relation_seed',q)}
    for j in range(prem,a):p=step(p,events[j],depths[j],True)
    fa=value(p,q)
    if fa!=set(h['before']):raise ValueError('start relation mismatch')
    for j in range(a,end):p=step(p,events[j],depths[j],True)
    f=value(p,q)
    if not f or len(f)>24:raise ValueError('endpoint not reconstructible')
    proof,src,can=measurement_bridge(f,q)
    return {**h,'gap':[a,end],'after':sorted(f),'ccx_added':sum(m.bit_count()==2 for m in f),'instruction_added':len(f)+2,
            'certificate':proof,'proof_source':src,'proof_candidate':can,'shortened':end!=h['gap'][1]}


def verify_joint(data,width,source,candidate):
    """Independent APEDP instrument internals with explicit finite exact cap.

    Default 96-term opaque algebra may abstain on compound dependencies.
    Here the 4096-term cap is hard; no opaque values may be admitted.
    """
    k=sum(g[0] in ('HMR','RANDOM') for g in source)
    if k!=sum(g[0] in ('HMR','RANDOM') for g in candidate):raise ValueError('branch shape')
    A=Algebra(cap=4096);inputs=[A.atom() for _ in range(data)];branches=[A.atom() for _ in range(k)]
    x=_instrument(width,data,source,A,inputs,branches);y=_instrument(width,data,candidate,A,inputs,branches)
    if A.opaque:raise ValueError('joint symbolic cap exceeded')
    if x!=y:raise ValueError('joint branchwise instrument mismatch')
    return {'status':'EXACT_BRANCHWISE_KRAUS_COLUMNS','data':data,'source_width':width,'candidate_width':width,
            'measurements':k,'opaque':0,'term_cap':4096,'source_sha256':digest([width,source]),'candidate_sha256':digest([width,candidate])}

def prove_simultaneous(hs):
    """Matched physical measurement/recompute bridge for same-endpoint releases."""
    qs={h['q'] for h in hs};data=sorted(set().union(*(controls(h) for h in hs))-qs);ordered_data={q:i for i,q in enumerate(data)}
    order=valid_order(hs)
    if order is None or len(order)!=1:raise ValueError('not common endpoint')
    ids=next(iter(order.values()));mp={**ordered_data,**{hs[i]['q']:len(data)+j for j,i in enumerate(ids)}}
    prep=[]
    for i in ids:
        h=hs[i]
        for m in h['after']:
            v=[mp[j] for j in range(m.bit_length()) if m>>j&1]
            prep.append(({0:'X',1:'CX',2:'CCX'}[len(v)],*v,mp[h['q']]))
    source=prep+[('RANDOM',i) for i in ids]+prep[::-1]
    candidate=prep+[('HMR',mp[hs[i]['q']],i) for i in ids]
    for i in ids:
        h=hs[i];candidate.extend(g for g in prep if g[-1]==mp[h['q']]);candidate.append(('IF',i,'Z',mp[h['q']]))
    candidate+=prep[::-1]
    proof=verify_joint(len(data),len(mp),source,candidate)
    try:verify_joint(len(data),len(mp),source,[g for g in candidate if g[:2]!=('IF',ids[-1])])
    except ValueError as ex:negative=str(ex)
    else:raise AssertionError('joint missing phase accepted')
    return {'wire_map':mp,'proof':proof,'source':source,'candidate':candidate,'omitted_phase':negative}


def verify_schedule(events,chosen):
    order=valid_order(chosen)
    if order is None:raise ValueError('joint schedule conflict')
    # Fresh bits are abstract local IDs above all observed native IDs. Full KMB
    # integration must allocate globally fresh bits and reverify their lifetimes.
    first_bit=1+max((v for e in events for v in e[2:] if v is not None),default=-1)
    begins=collections.defaultdict(list)
    for i,h in enumerate(chosen):begins[h['gap'][0]].append(i)
    active=set();out=[];schedule=[]
    for i in range(len(events)+1):
        for k in order.get(i,[]):
            h=chosen[k];q=h['q']
            if q not in active or controls(h)&active:raise ValueError('unavailable recomputation support')
            for m in h['after']:
                cs=tuple(j for j in range(m.bit_length()) if m>>j&1)
                out.append(({0:17,1:33,2:49}[len(cs)],cs+(q,),None,None))
            out.append((144,(q,),None,first_bit+k));active.remove(q);schedule.append([i,'restore',q,first_bit+k])
        for k in begins.get(i,[]):
            q=chosen[k]['q']
            if q in active:raise ValueError('released wire already inactive')
            out.append((80,(q,),first_bit+k,None));active.add(q);schedule.append([i,'measure',q,first_bit+k])
        if i<len(events):
            if active&set(events[i][1]):raise ValueError('original gate on released wire')
            out.append(events[i])
    if active:raise ValueError('unrestored released wire')
    return {'candidate_sha256':digest(out),'candidate_events':len(out),'schedule':schedule,'fresh_bits':len(chosen),
            'extra_instructions':len(out)-len(events),'extra_ccx':sum(e[0]==49 for e in out)-sum(e[0]==49 for e in events)}


def study(source,receipts):
    doc=json.load(gzip.open(source,'rt'));inputs=[json.load(open(p)) for p in receipts];rows=[]
    sourcehash=hashlib.sha256(source.read_bytes()).hexdigest()
    if any(d['receipt_sha256']!=sourcehash for d in inputs):raise ValueError('different source traces')
    for row in doc['rows'][:2]:
        raw=[e for s in row['proposal']['steps'] for e in s['pre']+s['body']]+row['proposal']['tail']
        if digest(raw)!=row['relation_certificate']['candidate_sha256']:raise ValueError('source trace SHA')
        events=[(e[0],tuple(e[1]),e[2],e[3]) for e in raw];depth=0;depths=[]
        for e in events:
            depths.append(depth);depth+=int(e[0]==129)-int(e[0]==1)
        windows=[next(w for w in d['windows'] if w['witness_original']==row['witness']) for d in inputs];witness=windows[0]['witness_candidate_coord'];live=set(windows[0]['historically_live_at_witness'])
        if any(w['trace_sha256']!=digest(raw) or w['witness_candidate_coord']!=witness or set(w['historically_live_at_witness'])!=live for w in windows):raise ValueError('coordinate mismatch')
        pool={}
        for w in windows:
            for h in w['certified_gaps']:
                k=(h['q'],*h['gap'])
                if k not in pool or (h['ccx_added'],h['instruction_added'])<(pool[k]['ccx_added'],pool[k]['instruction_added']):pool[k]=h
        crossing=[h for h in pool.values() if h['q'] in live and h['gap'][0]<=witness<h['gap'][1]]
        # Shorten a pressure interval to a conflicting earlier recomputation
        # boundary. This permits topological restore across a common endpoint.
        for h in crossing:
            for g in crossing:
                t=g['gap'][1]
                if h['q'] in controls(g) and witness<t<h['gap'][1]:
                    try:c=independent_endpoint(events,depths,h,t)
                    except ValueError:continue
                    pool[(c['q'],*c['gap'])]=c
        results=[]
        for budget in (0,8,16,24,32,64):
            chosen,attempts=choose(list(pool.values()),witness,live,budget)
            # Independently re-verify the actual relation and branch protocol
            # of every selected interval, and then the composed native schedule.
            checked=[independent_endpoint(events,depths,h,h['gap'][1]) for h in chosen]
            schedule=verify_schedule(events,checked);oc=objective(checked,witness,live)
            common=[];by=collections.defaultdict(list)
            for h in checked:by[h['gap'][1]].append(h)
            for hs in by.values():
                if len(hs)>1:common.append(prove_simultaneous(hs))
            results.append({'ccx_budget':budget,'beam_attempts':attempts,'pointwise_before':len(live),'pointwise_after':len(live)-oc[0],
                            'released_at_witness':oc[0],'wire_event_coverage':oc[1],'selected':checked,'native_schedule':schedule,
                            'same_endpoint_joint_instruments':common})
        rows.append({'witness_original':row['witness'],'trace_sha256':digest(raw),'witness_candidate_coord':witness,'prior_projected_at_witness':len(live),
                     'candidate_pool':len(pool),'pressure_crossing_unshortened':len(crossing),'frontier':results})
    return {'scope':'Exact first two R4 projected streams, local witnessed pressure only','source_sha256':sourcehash,
            'receipts':[hashlib.sha256(p.read_bytes()).hexdigest() for p in receipts],'windows':rows,'whole_decoder_emitted':False}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('receipts',nargs='+',type=Path)
    a=p.parse_args();r=study(a.source,a.receipts);a.output.write_text(json.dumps(r,separators=(',',':'))+'\n')
    print([(w['witness_original'],w['candidate_pool'],[(f['ccx_budget'],f['pointwise_after'],f['wire_event_coverage'],f['native_schedule']['extra_ccx'],f['native_schedule']['extra_instructions']) for f in w['frontier']])for w in r['windows']])
