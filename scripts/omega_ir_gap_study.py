"""Measure/recompute at actual disjoint idle gaps in five certified R11 windows.

Discovery propagates known-zero Boolean relations in current wire coordinates.
APEDP's separate Set/ANF substitution and branchwise instrument checker verify
survivors. The physical protocol uses one additional fresh classical bit.
"""
import argparse
import bisect
import collections
import gzip
import hashlib
import json
from pathlib import Path
from apedp_dyn.omega_qdc_certificate import digest
from apedp_dyn.omega_qdc_virtual import subst
from apedp_dyn.omega_qdc_measurement import verify_instrument


def toggles(e):
    op,qs,_,_=e
    if op in (17,33,49):return [(qs[-1],sum(1<<j for j in qs[:-1]))]
    if op==34:
        a,b=qs;return [(b,1<<a),(a,1<<b),(b,1<<a)]
    if op==50:
        c,a,b=qs;return [(b,1<<a),(a,(1<<c)|(1<<b)),(b,1<<a)]
    return []


def changes(e):
    op,qs,_,_=e; op &=127
    if op in (17,33,49):return 1<<qs[-1]
    if op==34:return sum(1<<q for q in qs)
    if op==50:return sum(1<<q for q in qs[1:])
    if op==80:return 1<<qs[0]
    return 0


def substitute_local(poly,q,mon):
    bit=1<<q;out=set(poly)
    for term in poly:
        if term&bit:
            new=(term^bit)|mon
            if new in out:out.remove(new)
            else:out.add(new)
    if len(out)>96:raise ValueError('discovery cap')
    return out


def step(poly,e,depth,independent=False):
    change=changes(e)
    if not any(t&change for t in poly):return poly
    if depth or e[0]&128 or e[0]==80:raise ValueError('guarded or measured dependency')
    for q,mon in toggles(e):
        if independent:poly=subst(poly,{q:{1<<q,mon}})
        else:poly=substitute_local(poly,q,mon)
    if len(poly)>96:raise ValueError('relation cap')
    return poly


def value(poly,q):
    bit=1<<q
    if bit not in poly or any(m&bit and m!=bit for m in poly):return None
    f=poly^{bit}
    if any(v.bit_count()>2 for v in f):return None
    return f


def measurement_bridge(f,q):
    wires=sorted({w for m in f for w in range(m.bit_length()) if m>>w&1});mp={w:i for i,w in enumerate(wires)};t=len(wires)
    prep=[]
    for m in sorted(f):
        cs=[mp[w] for w in wires if m>>w&1];prep.append(({0:'X',1:'CX',2:'CCX'}[len(cs)],*cs,t))
    # The source branch adds a genuinely independent classical outcome; both
    # branches restore q's known value before a common clean uncompute.
    source=prep+[('RANDOM',0)]+prep[::-1]
    candidate=prep+[('HMR',t,0)]+prep+[('IF',0,'Z',t)]+prep[::-1]
    proof=verify_instrument(len(wires),t+1,source,t+1,candidate)
    return proof,source,candidate


def scan(path,min_gap=32,historical=None,focus_count=None,radius=None,cross_relations=False):
    doc=json.load(gzip.open(path,'rt'));windows=[];negative=None
    historical_rows=None
    if historical:
        h=json.load(gzip.open(historical,'rt'))
        if any(h[k]!=doc[k] for k in ('source_sha256','lifetimes_sha256')):
            raise ValueError('historical source/lifetime hash mismatch')
        historical_rows={r['witness']:r for r in h['windows']}
    for row in doc['rows'][:focus_count]:
        raw=[];known=collections.defaultdict(list);step_offsets=[]
        for s in row['proposal']['steps']:
            step_offsets.append(len(raw));known[len(raw)].extend(s['open']);raw.extend(s['pre']+s['body'])
        raw.extend(row['proposal']['tail'])
        if digest(raw)!=row['relation_certificate']['candidate_sha256']:raise ValueError('source digest')
        events=[(e[0],tuple(e[1]),e[2],e[3]) for e in raw]
        # Original event index -> augmented source step -> first emitted event.
        original=row['witness']-row['window'][0]
        aug=original+sum(end-start for at,start,end,_ in row['insertions'] if at<=original)
        witness=step_offsets[aug]
        at_witness=None
        if historical_rows is not None:
            h=historical_rows[row['witness']]
            if h['window']!=row['window'] or h['mandatory_live']['witness']!=original:
                raise ValueError('historical window coordinate mismatch')
            lives=h['mandatory_live']['forced_lifetimes']
            active={q for q,a,b in lives if a<=original<=b}
            virtual={q for q,a,b in row['proposal']['ranges'] if a<=aug<b}
            at_witness=sorted(active-virtual)
            if len(at_witness)!=row['projected']['at_witness']:
                raise ValueError('historical pointwise mismatch')
            for q,a,b in lives:
                if a<0:continue
                idx=a+sum(end-start for at,start,end,_ in row['insertions'] if at<=a)
                known[step_offsets[idx]].append(q)
        touches=collections.defaultdict(list);depth=0;depths=[]
        for i,e in enumerate(events):
            depths.append(depth)
            if e[0]==129:depth+=1
            if e[0]==1:depth-=1
            for q in e[1]:
                if q>=840:touches[q].append(i)
            if e[0]==80 and e[1][0]>=840 and depths[-1]==0:known[i+1].append(e[1][0])
        if min(depths)<0 or depth:raise ValueError('guard scope')
        relations={};prev={};pending={};hits=[];counts=collections.Counter();provenance={}
        # Each candidate gap is closed on the next access to q. A proof must
        # capture the state before that access, not after it.
        for i,e in enumerate(events):
            for q in known.get(i,[]):relations[q]={1<<q};provenance[q]=i
            for q in e[1]:
                if q<840:continue
                if q in pending:
                    a,fa,old,seed=pending.pop(q);counts['closed_gaps']+=1
                    f=value(relations[seed],q) if seed in relations else None
                    if f is None:counts['lost_relation']+=1
                    elif i-a>=min_gap and depths[i]==0 and f and len(f)<=24:
                        # Reproduce tracking independently from its clean-start
                        # premise through the actual candidate events.
                        try:
                            p={1<<seed}
                            for j in range(old,a):p=step(p,events[j],depths[j],True)
                            if value(p,q)!=fa:raise ValueError('pre-gap relation mismatch')
                            for j in range(a,i):p=step(p,events[j],depths[j],True)
                            if value(p,q)!=f:raise ValueError('post-gap relation mismatch')
                            proof,src,can=measurement_bridge(f,q)
                        except ValueError:counts['independent_reject']+=1
                        else:
                            if negative is None:
                                bad=[g for g in can if g[:2]!=('IF',0)]
                                try:verify_instrument(proof['data'],proof['source_width'],src,proof['candidate_width'],bad)
                                except ValueError as ex:negative=str(ex)
                            hits.append({'q':q,'gap':[a,i],'clean_premise':old,'relation_seed':seed,'overlaps_witness':a<=witness<i,
                                         'before':sorted(fa),'after':sorted(f),'ccx_added':sum(m.bit_count()==2 for m in f),
                                         'instruction_added':len(f)+2,'certificate':proof,
                                         'proof_source':src,'proof_candidate':can})
                    else:counts['empty_or_bound']+=1
                prev[q]=i
            for q,p in list(relations.items()):
                try:relations[q]=step(p,e,depths[i])
                except ValueError:del relations[q]
            for q in e[1]:
                if q<840 or (q not in relations and not cross_relations) or depths[i]:continue
                ts=touches[q];k=bisect.bisect_right(ts,i)
                if k<len(ts) and ts[k]-i-1>=min_gap and (radius is None or (i+1<=witness+radius and ts[k]>=witness-radius)):
                    counts['proposed_gaps']+=1
                    opts=[]
                    for seed in (relations if cross_relations else [q]):
                        f=value(relations[seed],q)
                        if f:opts.append((sum(x.bit_count()==2 for x in f),len(f),seed,f))
                    if opts:
                        _,_,seed,f=min(opts,key=lambda x:x[:3]);pending[q]=(i+1,f,provenance[seed],seed)
                    else:counts['unknown_or_zero_start']+=1
        windows.append({'witness_original':row['witness'],'witness_candidate_coord':witness,'trace_sha256':digest(raw),
                        'counts':dict(counts),'historically_live_at_witness':at_witness,'certified_gaps':hits,'cross_witness':sum(h['overlaps_witness'] for h in hits),
                        'zero_ccx_added':sum(h['ccx_added']==0 for h in hits)})
    return {'scope':'Separate exact gap certificates, no combined rewrite or full circuit','receipt_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'windows':windows,'negative_control':negative,'global_width_claimed':False,
            'historical_receipt_sha256':hashlib.sha256(historical.read_bytes()).hexdigest() if historical else None,
            'cross_relations':cross_relations}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--min-gap',type=int,default=32)
    p.add_argument('--historical',type=Path);p.add_argument('--focus-count',type=int);p.add_argument('--radius',type=int);p.add_argument('--cross-relations',action='store_true')
    a=p.parse_args();r=scan(a.source,a.min_gap,a.historical,a.focus_count,a.radius,a.cross_relations);a.output.write_text(json.dumps(r,separators=(',',':'))+'\n')
    print([(w['witness_original'],w['counts'],len(w['certified_gaps']),w['cross_witness'],w['zero_ccx_added']) for w in r['windows']]);print('negative',r['negative_control'])
