"""Bounded replay on actual R11/QDC R4 projected candidate events.

This does not reconstruct the original full decoder or global lifetimes.
Virtual prefix and branchwise measured tail are separate exact proofs.
"""
import argparse
import collections
import gzip
import hashlib
import json
from pathlib import Path
from apedp_dyn.omega_qdc_certificate import digest
from apedp_dyn.omega_qdc_virtual import verify_virtual
from apedp_dyn.omega_qdc_measurement import verify_instrument
from axiom_gtc.omega_qdc_virtual import propose


def study(path):
    doc=json.load(gzip.open(path,'rt')); reports=[]; negative=None
    for row in doc['rows']:
        raw=[e for s in row['proposal']['steps'] for e in s['pre']+s['body']]+row['proposal']['tail']
        if digest(raw)!=row['relation_certificate']['candidate_sha256']:
            raise ValueError('candidate trace digest mismatch')
        events=[(e[0],tuple(e[1]),e[2],e[3]) for e in raw]
        depth=0;depths=[]
        for e in events:
            depths.append(depth)
            if e[0]==129:depth+=1
            if e[0]==1:depth-=1
        if min(depths)<0 or depth!=0:
            raise ValueError('window guard boundary not neutral')
        last={}; eligible=[];counts=collections.Counter();proofs=[]
        for i,(op,qs,b,c) in enumerate(events):
            if op!=80 or qs[0]<840:continue
            q=qs[0]; old=last.get(q);last[q]=i
            if old is None:continue
            counts['prior_reset_lifetimes']+=1
            touch=[j for j in range(old+1,i) if q in events[j][1]]
            if not touch or depths[touch[0]] or depths[i]:counts['inactive_or_guard']=counts['inactive_or_guard']+1;continue
            a=touch[0];prefix=events[a:i]
            # The prior unconditional reset proves clean q at the first access.
            if depths[old]:counts['inactive_or_guard']+=1;continue
            try:pr=propose(prefix,{0:[q]},96)
            except ValueError:counts['proposal_rejected']+=1;continue
            if pr['ranges']!=[(q,0,len(prefix))]:counts['materialized_early']+=1;continue
            try:
                proof=verify_virtual(prefix,{0:[q]},pr,initial_depth=0);out=proof.pop('output')
                tail=pr['tail']; body=out[:-len(tail)] if tail else out
                if any(q in e[1] for e in body):raise ValueError('unexpected physical scratch access')
                if any(o not in (33,49) or qs[-1]!=q for o,qs,_,_ in tail):raise ValueError('unsupported tail phase')
                # A terminal HMR on the still-clean q yields the same branch-bit
                # as the source, with an explicit conditional phase correction.
                wires=sorted({w for o,qs,_,_ in tail for w in qs if w!=q}); m={w:j for j,w in enumerate(wires)};m[q]=len(wires)
                original=[({33:'CX',49:'CCX'}[o],*(m[x] for x in qs)) for o,qs,_,_ in tail]+[('HMR',m[q],0)]
                phase=[('IF',0,{33:'Z',49:'CZ'}[o],*(m[x] for x in qs[:-1])) for o,qs,_,_ in tail]
                # Both real-HMR endpoint and random-bit-only abstract endpoint
                # have exact quantum-instrument certificates.
                hmr=[('HMR',m[q],0)]+phase; rnd=[('RANDOM',0)]+phase
                hproof=verify_instrument(len(wires),len(wires)+1,original,len(wires)+1,hmr)
                rproof=verify_instrument(len(wires),len(wires)+1,original,len(wires),rnd)
                # Physical opcode 144/160 = Z/CZ conditioned on actual HMR bit.
                physical=body+[events[i]]+[(144 if o==33 else 160,qs[:-1],None,b) for o,qs,_,_ in tail]
                if negative is None and phase:
                    try:verify_instrument(len(wires),len(wires)+1,original,len(wires)+1,hmr[:-1])
                    except ValueError as ex:negative=str(ex)
                    else:raise AssertionError('omitted correction accepted')
            except (ValueError,KeyError):counts['proof_rejected']+=1;continue
            counts['certified']+=1
            src=prefix+[events[i]]
            delta_ccx=sum(e[0]==49 for e in physical)-sum(e[0]==49 for e in src)
            eligible.append({'wire':q,'prior_hmr':old,'range':[a,i], 'prefix_length':len(prefix),
                             'source_count':len(src),'candidate_count':len(physical),'ccx_delta':delta_ccx,
                             'source_sha256':digest(src),'candidate_sha256':digest(physical),
                             'prefix_certificate':proof,'terminal_hmr_certificate':hproof,
                             'abstract_random_certificate':rproof,'source_tail_normalized':original,
                             'replacement_tail_normalized':hmr,'proposal':pr,'physical_candidate':physical})
        # Admit nonoverlapping candidates only. These are local rewrites on an
        # already certified candidate, not replacements in the original R11 bytes.
        retained=[];end=-1
        for candidate in sorted(eligible,key=lambda c:(c['range'][1],c['range'][0])):
            if candidate['range'][0]>end:retained.append(candidate);end=candidate['range'][1]
        reports.append({'witness_original':row['witness'],'trace_sha256':digest(raw),'trace_events':len(raw),
                        'counts':dict(counts),'eligible':eligible,'nonoverlap_ranges':[c['range'] for c in retained],
                        'released_wire_event_span':sum(c['prefix_length'] for c in retained),
                        'nonoverlap_instruction_delta':sum(c['candidate_count']-c['source_count'] for c in retained),
                        'nonoverlap_ccx_delta':sum(c['ccx_delta'] for c in retained)})
    if negative is None:raise AssertionError('no phase mutation tested')
    return {'scope':'Locally certified R4 projected candidate windows; no global allocator, no full decoder',
            'source_receipt_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'original_r11_sha256':doc['source_sha256'],'windows':reports,
            'omitted_phase_control':negative,'global_width_claimed':False}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();r=study(a.source);a.output.write_text(json.dumps(r,separators=(',',':'))+'\n')
    print([(w['witness_original'],w['counts'],len(w['nonoverlap_ranges']),w['released_wire_event_span'],w['nonoverlap_instruction_delta'],w['nonoverlap_ccx_delta']) for w in r['windows']]);print(r['omitted_phase_control'])
