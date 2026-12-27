"""Exact affine-rank falsifiers for retained-chart marker hypotheses.

An observed full-affine-rank subset is a finite counterexample certificate to
every fixed nonzero linear parity being constant on that subset. This rejects
reserved linear bits and arbitrary invertible linear rebasing, not every
nonlinear chart code or a new consumer design.
"""
import json

def affine_basis(indexed,width):
    """Return original row indices and elimination vectors."""
    indexed=tuple(indexed)
    if not indexed:raise ValueError("empty panel")
    if len({i for i,v in indexed})!=len(indexed) or any(not 0<=v<(1<<width) for i,v in indexed):raise ValueError("invalid indexed panel")
    base_i,base=indexed[0];basis={};indices=[]
    for i,word in indexed[1:]:
        v=word^base
        while v:
            pivot=v.bit_length()-1
            if pivot not in basis:
                basis[pivot]=v;indices.append(i);break
            v^=basis[pivot]
    return {'width':width,'base_index':base_i,'base_word':base,'rank':len(basis),
            'independent_indices':indices,'pivot_rows':[(p,basis[p]) for p in sorted(basis)]}

def validate_certificate(indexed,certificate):
    if json.dumps(affine_basis(indexed,certificate['width']),sort_keys=True)!=json.dumps(certificate,sort_keys=True):raise ValueError("affine rank certificate mismatch")
    return True

def rank_hypotheses(rows,errors,min_weight=0):
    """Rows are exact independently measured (low,high,chart flag)."""
    if len(rows)!=len(errors):raise ValueError("panel size")
    for x,y,f in rows:
        if not (0<=x<4096 and 0<=y<4096 and f==int(x==0)):raise ValueError("carry flag or range")
    ids=[i for i,(x,y,f) in enumerate(rows) if len(errors[i])>=min_weight and x!=0]
    high=[(i,rows[i][1]) for i in ids]
    carry=[(i,rows[i][0]|(rows[i][1]<<12)) for i in ids]
    h=affine_basis(high,12);c=affine_basis(carry,24)
    validate_certificate(high,h);validate_certificate(carry,c)
    # Independent exhaustive enumeration of all high parity masks and offsets.
    # If both parities occur, neither affine bit polarity can be reserved.
    all_masks=[]
    for mask in range(1,4096):
        vals={(word&mask).bit_count()%2 for i,word in high}
        if len(vals)==1:all_masks.append((mask,vals.pop()))
    if (not all_masks)!=(h['rank']==12):raise AssertionError("exhaustive high-mask vs rank disagreement")
    return {'minimum_error_weight':min_weight,'ordinary_nonzero_low_count':len(ids),'high_affine':h,'carry_affine':c,
            'high_parity_masks_tested':4095,'surviving_constant_high_parities':all_masks,
            'high_fixed_nonzero_affine_bit_rejected':h['rank']==12,'joint_fixed_nonzero_affine_bit_rejected':c['rank']==24,
            'outside_msb_rows':[i for i in ids if rows[i][1]&2048]}
