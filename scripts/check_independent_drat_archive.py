"""Rebuild each miter from hash-bound artifacts, and check stored proof bytes.

This path never invokes a SAT or SMT solver. It calls DRAT-trim on the exact
reconstructed DIMACS and the archived proof; substitutions are revalidated.
"""
import argparse,gzip,json,sys,tempfile,subprocess,collections
from pathlib import Path
from replay_independent_drat import (artifacts,ROOT,phase_records,check_substitution,digest,canonical,sha_program)
from replay_independent_drat_unseen import miter
from pack_independent_drat_archive import PackedProofs
from scientia_x.independent_drat_verify import b64_miter,phase_miter

def freeze(v):return tuple(freeze(x) for x in v) if isinstance(v,list) else v

def checked(c,proof,base,checker,packed=None):
    if proof['status']!='externally_verified_unsat':raise ValueError('not proved')
    cnf=c.dimacs()
    if packed is None:
        p=base/proof['proof_file'];blob=p.read_bytes();raw=gzip.decompress(blob)
        if digest(blob)!=proof['proof_gzip_sha256']:raise ValueError('original gzip hash mismatch')
    else:raw=packed.get(proof['proof_file'],proof['proof_sha256'])
    if digest(cnf)!=proof['cnf_sha256'] or digest(raw)!=proof['proof_sha256']:raise ValueError('proof or miter hash mismatch')
    with tempfile.TemporaryDirectory() as td:
        a=Path(td)/'m.cnf';b=Path(td)/'p.drat';a.write_bytes(cnf);b.write_bytes(raw)
        q=subprocess.run([str(checker),str(a),str(b)],capture_output=True,timeout=60)
        if q.returncode or b's VERIFIED' not in q.stdout:raise ValueError('external checker rejected certificate')
    return len(raw)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('checker',type=Path);ap.add_argument('archive',type=Path);a=ap.parse_args();checker=a.checker.resolve();base=a.archive
    d=json.loads((base/'receipt.json').read_bytes());bv,h,_=artifacts(ROOT);ph=phase_records();counts=collections.Counter();proof_bytes=0
    packed=PackedProofs(base) if (base/'proof-objects-index.json').is_file() else None
    if h!=d['source_hashes']:raise ValueError('source hashes changed')
    seen=set()
    for r in d['rows']:
        if r['key'] in seen:raise ValueError('duplicate proof key')
        seen.add(r['key']);kind,i=r['key'].split('-');i=int(i)
        if kind=='bv':
            corpus,id,arm,n,l,p=bv[i]
            if (corpus,id,arm,n,sha_program(l),sha_program(p))!=(r['corpus'],r['id'],r['arm'],r['nin'],r['reference_sha256'],r['candidate_sha256']):raise ValueError('reference mismatch')
            if r['mode']=='universal_common_subexpression':
                k=r['abstract_inputs'];x=freeze(r['abstract_reference']);y=freeze(r['abstract_candidate']);cut=freeze(r['common_subexpressions'])
                check_substitution(l,p,n,(k,x,y,cut));c,_=b64_miter(x,y,k)
            elif r['mode']=='direct':c,_=b64_miter(l,p,n)
            else:raise ValueError('unknown proof mode')
        elif kind=='phase':
            id,arm,n,t,g,p=ph[i]
            if (id,arm,n,digest(canonical([n,t,g,p])))!=(r['id'],r['arm'],r['width'],r['spec_sha256']):raise ValueError('phase mismatch')
            c,_=phase_miter(n,t,g,p)
        else:raise ValueError('unknown kind')
        proof_bytes+=checked(c,r['proof'],base,checker,packed);counts[kind]+=1
    if counts!={'bv':len(bv),'phase':len(ph)}:raise ValueError('missing proof row')
    fixture=(base/'unseen-spec-fixture.json').read_bytes();u=json.loads(fixture);rec=json.loads((base/'unseen-receipt.json').read_bytes())
    if digest(fixture)!=rec['fixture_sha256']:raise ValueError('unseen fixture changed')
    if len(u['rows'])!=len(rec['rows']):raise ValueError('unseen coverage mismatch')
    for row,r in zip(u['rows'],rec['rows']):
        if (row['id'],row['spec_sha256'],row['program_sha256'])!=(r['id'],r['spec_sha256'],r['program_sha256']):raise ValueError('unseen mismatch')
        c,_,_,_=miter(row);proof_bytes+=checked(c,r['proof'],base,checker,packed);counts['unseen']+=1
    print(json.dumps({'externally_checked_archived_objects':dict(counts),'proof_bytes':proof_bytes,'package':'solid-xz' if packed else 'individual-gzip','checker_sha256':digest(checker.read_bytes())},sort_keys=True))
if __name__=='__main__':main()
