"""Cost-gated nonoverlap discovery frontier for certified chart candidates.

This is interval planning, NOT whole-circuit physical allocation. It counts
intersections against externally supplied disjoint overwidth source ranges,
and never credits uncertified patches or ignores explicit decode cost.
"""
from bisect import bisect_right

def plan(records,peak_ranges,*,target=899,budget=0):
    if not 1<=target or not 0<=budget<=4096:raise ValueError('bounds')
    peaks=sorted(tuple(x) for x in peak_ranges)
    if any(len(x)!=2 or x[0]<0 or x[0]>=x[1] for x in peaks) or any(x[1]>y[0] for x,y in zip(peaks,peaks[1:])):raise ValueError('peak ranges')
    ends=[b for a,b in peaks]
    def overlap(a,b):
        j=bisect_right(ends,a);v=0
        while j<len(peaks) and peaks[j][0]<b:
            x,y=peaks[j];v+=max(0,min(y,b)-max(x,a));j+=1
        return v
    items=[]
    for r in records:
        if r.get('proof',{}).get('status')!='EXACT_ON_ENTRY_CHART' or not r['proof'].get('complete') or r.get('decoder_proof',{}).get('status')!='EXACT_ZERO_TARGET_RECONSTRUCTION':continue
        a,b,w=r['start'],r['end'],r['width']
        if not 0<=a<b or not 0<w<=target:continue
        if r['decoder_proof']['costed']!=r['decoder_costed'] or r['proof']['width']!=w or r['proof']['source_costed']!=r['source_costed'] or r['proof']['emitted_costed']!=r['candidate_costed']:raise ValueError('certificate accounting mismatch')
        enc=r['proof']['entry_decode_costed']
        if enc is None:continue
        extra=max(0,enc+r['candidate_costed']+r['decoder_costed']-r['source_costed'])
        if extra>budget:continue
        credit=overlap(a,b)
        if credit:items.append((a,b,extra,credit,credit*(900-w),r))
    items.sort(key=lambda z:(z[1],z[0],z[2],z[5]['width'],z[5]['frame']))
    ends2=[z[1] for z in items];dp=[[(0,0,0)]*(budget+1)];moves=[]
    for i,(a,b,extra,c,w,r) in enumerate(items):
        pred=bisect_right(ends2,a,0,i);row=[];take=[]
        for cap in range(budget+1):
            best=dp[-1][cap];selected=False
            if extra<=cap:
                prev=dp[pred][cap-extra];trial=(prev[0]+c,prev[1]+w,prev[2]-extra)
                if trial>best:best=trial;selected=True
            row.append(best);take.append(selected)
        dp.append(row);moves.append((pred,take))
    cap=budget;i=len(items);selected=[]
    while i:
        pred,take=moves[i-1]
        if take[cap]:r=items[i-1];selected.append(r[5]);cap-=r[2];i=pred
        else:i-=1
    v=dp[-1][budget]
    return dict(target=target,budget=budget,projected_peak_steps=v[0],width_step_credit=v[1],additional_costed=-v[2],eligible=len(items),selected=selected[::-1],physical_whole_circuit_verified=False)
