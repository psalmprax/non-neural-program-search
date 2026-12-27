"""Combine separately pinned actual prefix panels; no source execution."""
from argparse import ArgumentParser
import hashlib,json
from pathlib import Path
from scientia_x.omega_ir_carry_polynomial import quadratic_certificate

def run(paths):
    rows=[];panel_ids=[]
    for p in paths:
        r=json.loads(p.read_text())
        if r['binary_sha256']!='3c03fa53dd86be8e2ea3caa5d37597d371bc49426605a57a6ae8d31adc3c2ef3' or r['prefix_exclusive_event']!=15160278:raise ValueError("identity mismatch")
        index=len(panel_ids);panel_ids.append({'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'actual_full_decode_control':r.get('full_decoder_control')})
        if len(r['panel_cases'])!=len(r['actual_carry_rows']):raise ValueError("case count")
        for i,(e,(x,y,f)) in enumerate(zip(r['panel_cases'],r['actual_carry_rows'])):
            if x and not f:rows.append((len(rows),index,i,len(e),x,y))
    output=[]
    for threshold in (0,17,34):
        keep=[(g,x,y) for g,p,i,w,x,y in rows if w>=threshold]
        if not keep:continue
        output.append({'minimum_weight':threshold,'ordinary_rows':len(keep),
            'high_quadratic':quadratic_certificate([(g,y) for g,x,y in keep],12),
            'joint_quadratic':quadratic_certificate([(g,x|(y<<12)) for g,x,y in keep],24)})
    return {'scope':'Exact affine-rank proof in lifted degree-2 feature space; finite sampled actual prefix rows, full-control only where explicitly recorded; not all nonlinear or global decoder',
            'panel_ids':panel_ids,'ordinary_rows':rows,'profiles':output,'whole_decoder_emitted':False}

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('output',type=Path);p.add_argument('inputs',type=Path,nargs='+');a=p.parse_args()
    r=run(a.inputs);a.output.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
    print([(x['minimum_weight'],x['ordinary_rows'],x['high_quadratic']['affine_feature_certificate']['rank'],x['joint_quadratic']['affine_feature_certificate']['rank']) for x in r['profiles']])
