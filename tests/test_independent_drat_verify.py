import random
import pytest
from scientia_x.independent_drat_verify import CNF,b64_miter,phase_miter
from scientia_x.independent_bv_verify import integer_eval,OP_NAMES, MASK
from scientia_x.independent_phase_verify import basis_action
pysat=pytest.importorskip('pysat.solvers')

def value(variables,word):return [v if (word>>i)&1 else -v for i,v in enumerate(variables)]

def test_all_opcodes_concrete_anchor():
    rng=random.Random(274614)
    vals=[0,1,63,64,65,1<<63,(1<<63)-1,MASK]+[rng.getrandbits(64) for _ in range(5)]
    for f in range(len(OP_NAMES)):
        c=CNF();n=1 if f<=20 else 2;xs=[c.inputs(64) for _ in range(n)];p=((f,tuple(range(n))),);out=c.program(p,xs)
        with pysat.Glucose4(bootstrap_with=c.clauses) as s:
            for i,x in enumerate(vals):
                words=[x] if n==1 else [x,vals[(i+3)%len(vals)]]
                assumptions=[l for q,w in zip(xs,words) for l in value(q,w)]
                expect=integer_eval(p,words);assert s.solve(assumptions=assumptions)
                model=set(s.get_model());assert sum((1<<j) for j,l in enumerate(out) if l in model)==expect
                # Gate definitions force exact output under fixed inputs.
                for bit,l in enumerate(out):assert not s.solve(assumptions=assumptions+[(-l if (expect>>bit)&1 else l)])

def test_bit_level_truth_tables():
    c=CNF();a,b=c.inputs(2);x=c.XOR(a,b);y=c.AND(a,b);z=c.OR(a,b)
    with pysat.Glucose4(bootstrap_with=c.clauses) as s:
        for i in range(4):
            v=i&1;w=i>>1;assert s.solve(assumptions=[a if v else -a,b if w else -b]);m=set(s.get_model())
            assert (x in m,y in m,z in m)==(bool(v^w),bool(v&w),bool(v|w))

def test_nontrivial_arithmetic_and_mutant():
    # (x xor y)+2*(x&y) == x+y, all 64-bit inputs.
    a=((23,(0,1)),(21,(0,1)),(4,(3,)),(25,(2,4)))
    b=((25,(0,1)),);c,_=b64_miter(a,b,2)
    with pysat.Glucose4(bootstrap_with=c.clauses) as s:assert not s.solve()
    c,x=b64_miter(a,b+((0,(2,)),),2)
    with pysat.Glucose4(bootstrap_with=c.clauses) as s:assert s.solve()

def test_phase_independent_full_basis_and_negative():
    gates=[['CX',0,1],['P8',1,3],['CX',0,1],['CCZ',0,1,2]];p=6;n=3
    table=[basis_action(n,gates,p,i)[1] for i in range(1<<n)]
    c,_=phase_miter(n,table,gates,p)
    with pysat.Glucose4(bootstrap_with=c.clauses) as s:assert not s.solve()
    c,_=phase_miter(n,table,gates,(p+1)%8)
    with pysat.Glucose4(bootstrap_with=c.clauses) as s:assert s.solve()

def test_cutpoint_reconstruction_rejects_bad_substitution():
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
    from replay_independent_bv_cutpoints import abstract_pair
    from replay_independent_drat import check_substitution
    # Shared XOR can become arbitrary; tampered cut expression may not.
    a=((23,(0,1)),(2,(2,)),(3,(3,)))
    b=((23,(0,1)),)
    q=abstract_pair(a,b,2);assert check_substitution(a,b,2,q)
    k,x,y,cut=q
    with pytest.raises(ValueError):check_substitution(a,b,2,(k,x,y,[('op',21,(('input',0),('input',1)))]))

def test_new_fixture_hash_bound_and_mutant():
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
    from replay_independent_drat_unseen import generate,miter
    rows=generate()['rows'];assert len(rows)==48 and len({r['spec_sha256'] for r in rows})==48
    for row in rows:
        miter(row)
    bad=dict(rows[0],spec='x0')
    with pytest.raises(ValueError):miter(bad)

def test_external_checker_rejects_fake_unsat(tmp_path,monkeypatch):
    import os,subprocess
    checker=os.environ.get('DRAT_TRIM')
    if not checker:pytest.skip('external checker path is optional')
    cnf=tmp_path/'sat.cnf';proof=tmp_path/'fake.drat'
    cnf.write_text('p cnf 2 1\n1 2 0\n');proof.write_text('0\n')
    result=subprocess.run([checker,str(cnf),str(proof)],capture_output=True,timeout=10)
    assert result.returncode!=0 or b's VERIFIED' not in result.stdout
    # A legitimate RUP proof of the unsatisfiable four-clause XOR square.
    cnf.write_text('p cnf 2 4\n1 2 0\n1 -2 0\n-1 2 0\n-1 -2 0\n');proof.write_text('1 0\n0\n')
    result=subprocess.run([checker,str(cnf),str(proof)],capture_output=True,timeout=10)
    assert result.returncode==0 and b's VERIFIED' in result.stdout
    proof.write_text('0\n');result=subprocess.run([checker,str(cnf),str(proof)],capture_output=True,timeout=10)
    assert result.returncode!=0 or b's VERIFIED' not in result.stdout

def test_packed_proof_archive_exact_aliases_and_tamper(tmp_path):
    import gzip,hashlib,json,lzma,sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
    from pack_independent_drat_archive import pack,PackedProofs,digest
    raw=[b'1 0\n0\n',b'1 0\n0\n',b'0\n'];rows=[]
    for i,b in enumerate(raw):
        name=f'bv-{i:03d}.drat.gz';blob=gzip.compress(b,mtime=0);(tmp_path/name).write_bytes(blob)
        rows.append({'proof':{'proof_file':name,'proof_sha256':digest(b),'proof_gzip_sha256':digest(blob)}})
    (tmp_path/'receipt.json').write_text(json.dumps({'rows':rows}));(tmp_path/'unseen-receipt.json').write_text('{"rows":[]}')
    compressed=tmp_path/'source.xz';compressed.write_bytes(lzma.compress(raw[0]+raw[2],preset=0))
    m=pack(tmp_path,compressed);assert len(m['objects'])==2 and len(m['aliases'])==3
    p=PackedProofs(tmp_path)
    for row,b in zip(rows,raw):assert p.get(row['proof']['proof_file'],row['proof']['proof_sha256'])==b
    with pytest.raises(ValueError):p.get(rows[0]['proof']['proof_file'],digest(raw[2]))
    f=tmp_path/m['chunks'][0]['file'];original=f.read_bytes();f.write_bytes(bytes([original[0]^1])+original[1:])
    with pytest.raises(ValueError,match='chunk hash'):PackedProofs(tmp_path)
    f.write_bytes(original);index=tmp_path/'proof-objects-index.json';m['aliases']['bv-000.drat.gz']=digest(raw[2]);index.write_text(json.dumps(m))
    with pytest.raises(ValueError,match='alias coverage'):PackedProofs(tmp_path)
