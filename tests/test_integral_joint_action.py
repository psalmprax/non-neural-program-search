from itertools import product
from scientia_x.integral_joint_action import *
from dataclasses import replace
from random import Random

def brute_kernel(a,q):
    # Independent exhaustive enumeration; no matrix helpers from candidate.
    n=len(a[0])
    return {xx for xx in product(range(q),repeat=n)
            if all(sum(r[j]*xx[j] for j in range(n))%q==0 for r in a)}

def span(c,q):
    return {tuple(sum(g[i]*z for g,z in zip(c.generators,digits))%q for i in range(len(c.generators)))
            for digits in product(*(range(o) for o in c.orders))}

def replay(a,p,k):
    cert=diagonal_certificate(a,p,k)
    truth=brute_kernel(a,p**k)
    assert truth==span(cert,p**k) and cert.count==len(truth)
    assert cert.primitive_count==sum(any(x%p for x in v) for v in truth)
    assert not verify(a,p,k,replace(cert,primitive_count=cert.primitive_count+1))
    assert not verify(a,p,k,replace(cert,count=cert.count+1))
    # Mutate transformation to zero.
    bad=tuple(tuple(0 for _ in row) for row in cert.right)
    assert not verify(a,p,k,replace(cert,right=bad))
    return cert

def test_random_exact():
    r=Random(20270101)
    for p,k in [(2,1),(2,2),(2,3),(3,1),(3,2),(5,1)]:
        for n in range(1,4):
            for m in range(1,5):
                for _ in range(10):
                    a=tuple(tuple(r.randrange(-12,13) for _ in range(n)) for _ in range(m))
                    replay(a,p,k)

def test_joint_vs_marginal():
    A=((0,0),(0,1));B=A;C=((1,0),(0,0))
    for p,k in [(2,1),(2,3),(3,2)]:
        for t in (B,C):
            for a,b in product((0,1),repeat=2):
                replay(stack((A,t),(a,b),p,k),p,k)
        assert [joint_certificate((A,B),(a,b),p,k).count>1 for a,b in product((0,1),repeat=2)]==[True,False,False,True]
        assert [joint_certificate((A,C),(a,b),p,k).count>1 for a,b in product((0,1),repeat=2)]==[False,True,True,False]
        assert joint_certificate((A,),(0,),p,k).count==joint_certificate((B,),(0,),p,k).count==joint_certificate((C,),(0,),p,k).count

def test_nilpotent_packet():
    T=((0,1,0),(0,0,1),(1,0,0))
    counts=[joint_certificate((T,),(1,),3,1,order=j).count for j in (1,2,3)]
    assert counts==[3,9,27]
    assert joint_certificate((identity(3),),(1,),3,1).count==27
    for k in (1,2,3):
        for j in (1,2,3): replay(stack((T,),(1,),3,k,j),3,k)
    # A matrix with integral torsion can vanish mod p but not mod p^k.
    A=((0,2),(0,0))
    assert joint_certificate((A,),(0,),2,1).count==4
    assert joint_certificate((A,),(0,),2,3).count==16

def test_reject():
    import pytest
    with pytest.raises(ValueError): stack((((1,1),(0,1)),((0,0),(0,1))),(0,0),3,2)
    for p,k in [(4,1),(1,1),(3,0),(3,9)]:
        with pytest.raises(ValueError): prime_power(p,k)

def test_gauge_exact():
    # Integral unimodular change of chart must transport the whole joint module.
    A=((0,0,0),(0,1,1),(0,0,1));B=matmul(A,A,27)
    G=((1,1,0),(0,1,1),(0,0,1));Gi=((1,-1,1),(0,1,-1),(0,0,1))
    for p,k in ((2,2),(3,2),(3,3)):
        q=p**k
        transported=[matmul(matmul(G,t,q),Gi,q) for t in (A,B)]
        for labels in product((0,1),repeat=2):
            c=joint_certificate((A,B),labels,p,k)
            cc=joint_certificate(transported,labels,p,k)
            assert c.count==cc.count and c.primitive_count==cc.primitive_count
            assert {mv(G,x,q) for x in span(c,q)}==span(cc,q)
    # Singular maps cannot be substituted for an invertible witness.
    zero=((0,0),(0,0));c=joint_certificate((identity(2),),(1,),3,1)
    assert not verify(stack((identity(2),),(1,),3,1),3,1,replace(c,right=zero))


def test_wire_replay_and_program_admission():
    import copy
    import json
    from scientia_x.core import EvidenceLedger
    ops=[[[0,0],[0,2]],[[0,0],[0,2]]]
    labels=[0,0]
    ev=build_joint_action_evidence(ops,labels,2,2)
    assert ev["status"]=="PRIMITIVE_EIGENVECTOR"
    wire=json.loads(json.dumps(ev))
    assert verify_joint_action_evidence(ops,labels,2,2,wire)
    # Both ordered inputs and depth are bound to the exact certificate.
    assert not verify_joint_action_evidence(ops,[0,2],2,2,wire)
    assert not verify_joint_action_evidence(ops,labels,2,1,wire)
    assert not verify_joint_action_evidence(ops,labels,2,2,wire,2)
    assert not verify_joint_action_evidence([[[0,0],[0,6]],ops[1]],labels,2,2,wire)
    torsion=build_joint_action_evidence(ops,[0,2],2,2)
    assert torsion["status"]=="TORSION_ONLY"
    zero=build_joint_action_evidence(ops,[1,1],2,2)
    assert zero["status"]=="ZERO_KERNEL"
    assert verify_joint_action_evidence(ops,[0,2],2,2,torsion)
    assert verify_joint_action_evidence(ops,[1,1],2,2,zero)
    malformed=copy.deepcopy(ev)
    malformed["certificate"]["primitive_count"]+=1
    ledger=EvidenceLedger()
    assert admit_joint_operator_candidate(ops,labels,2,2,ev,candidate_id="accepted",ledger=ledger)
    assert not admit_joint_operator_candidate(ops,[0,2],2,2,torsion,candidate_id="torsion",ledger=ledger)
    assert not admit_joint_operator_candidate(ops,labels,2,2,malformed,candidate_id="corrupt",ledger=ledger)
    assert not admit_joint_operator_candidate(ops,[1,1],2,2,zero,candidate_id="zero",ledger=ledger)
    power=build_joint_action_evidence(ops,labels,2,2,2)
    assert power["status"]=="PRIMITIVE_POWER_KERNEL"
    assert not admit_joint_operator_candidate(ops,labels,2,2,power,order=2,candidate_id="power",ledger=ledger)
    assert not admit_joint_operator_candidate(None,labels,2,2,ev,candidate_id="malformed",ledger=ledger)
    events=[e for e in ledger.events if e.event_type=="integral_joint_action.candidate_admission"]
    assert len(events)==6 and [e.payload["accepted"] for e in events]==[True,False,False,False,False,False]
    ledger.verify()
    ledger.close()


def test_hostile_wire_types_and_bindings():
    import copy
    import pytest
    ops=[[[1]]]
    ev=build_joint_action_evidence(ops,[1],2,1)
    c=joint_certificate(ops,[1],2,1)
    a=stack(ops,[1],2,1)
    assert not verify(a,2,1,replace(c,generators=((True,),)))
    assert not verify(a,2,1,replace(c,generators=((1.0,),)))
    assert not verify(a,2,1,replace(c,orders=(2.0,)))
    assert not verify(a,2,1,replace(c,count=2.0))
    assert not verify(a,2,1,None)
    for field,value in [
        ("generators",[[True]]),("generators",[[1.0]]),("orders",[2.0]),("orders",[True]),
        ("count",True),("count",2.0),("primitive_count",1.0),("left",[[True]]),
        ("right_inverse",[[1.0]]),("diagonal",[[4]]),("diagonal",[]),
        ("left_inverse",None),("right",[[0]]),
    ]:
        mutant=copy.deepcopy(ev);mutant["certificate"][field]=value
        assert not verify_joint_action_evidence(ops,[1],2,1,mutant),field
    for key,value in [("schema","wrong"),("status","TORSION_ONLY"),("query_sha256","x"),("certificate",None)]:
        mutant=copy.deepcopy(ev);mutant[key]=value
        assert not verify_joint_action_evidence(ops,[1],2,1,mutant)
    assert not verify_joint_action_evidence(ops,[1],2,1,None)
    for bad_order in [True,1.0,0,17]:
        with pytest.raises(ValueError):build_joint_action_evidence(ops,[1],2,1,bad_order)
    for bad_prime in [True,2.0,2**10000,65537]:
        with pytest.raises(ValueError):build_joint_action_evidence(ops,[1],bad_prime,1)
    with pytest.raises(ValueError):build_joint_action_evidence([[[True]]],[1],2,1)
    with pytest.raises(ValueError):build_joint_action_evidence(ops,[True],2,1)
    with pytest.raises(ValueError):build_joint_action_evidence([identity(64)]*5,[0]*5,2,1)


def test_integral_chart_full_action():
    T=((0,1,0),(0,0,1),(1,0,0))
    Ti=((0,0,1),(1,0,0),(0,1,0))
    G=((1,1,0),(0,1,1),(0,0,1));Gi=((1,-1,1),(0,1,-1),(0,0,1))
    for p,k in ((2,2),(3,2),(3,3)):
        before=(T,Ti); q=p**k
        after=tuple(matmul(matmul(G,t,q),Gi,q) for t in before)
        assert verify_joint_chart(before,after,G,Gi,p,k)
        assert not verify_joint_chart(before,after,G,identity(3),p,k)
        assert not verify_joint_chart(before,(T,T),identity(3),identity(3),p,k)
        assert not verify_joint_chart(before,(after[0],),G,Gi,p,k)


def test_real_hecke_fixture_joint_counts():
    from collections import Counter
    from pathlib import Path
    import json
    ref=json.loads((Path(__file__).parent/"fixtures"/"integral_joint_action_level_one.json").read_text())
    assert ref["source_commit"]=="25a1977edcc5ad41327ab5d501f57f12b7c4b278"
    matches=0
    for w in ("24","36"):
        ops=ref["operators"][w];n=len(ops[0])
        for p,k in ((2,1),(2,2),(3,1),(3,2),(5,1)):
            q=p**k;truth=Counter();primitive=Counter()
            for v in product(range(q),repeat=n):
                eig=[]
                for A in ops:
                    av=tuple(sum(row[j]*v[j] for j in range(n))%q for row in A)
                    eig.append([lam for lam in range(q) if all((av[i]-lam*v[i])%q==0 for i in range(n))])
                for labels in product(*eig):
                    truth[labels]+=1
                    primitive[labels]+=any(x%p for x in v)
            for labels in product(range(q),repeat=len(ops)):
                ev=build_joint_action_evidence(ops,labels,p,k)
                assert verify_joint_action_evidence(ops,labels,p,k,ev)
                assert ev["certificate"]["count"]==truth[labels]
                assert ev["certificate"]["primitive_count"]==primitive[labels]
                matches+=1
    assert matches==1906


def test_explicit_candidate_vector_guard():
    ops=[[[0,0],[0,2]],[[0,0],[0,2]]]
    labels=[0,0]
    ev=build_joint_action_evidence(ops,labels,2,2)
    assert admit_joint_operator_candidate(ops,labels,2,2,ev,candidate_vector=[1,0])
    assert not admit_joint_operator_candidate(ops,labels,2,2,ev,candidate_vector=[0,1])
    assert not admit_joint_operator_candidate(ops,labels,2,2,ev,candidate_vector=[2,0])
    assert not admit_joint_operator_candidate(ops,labels,2,2,ev,candidate_vector=[True,0])
