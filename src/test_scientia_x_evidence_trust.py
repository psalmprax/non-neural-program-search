from copy import deepcopy
import os
import pytest
if not os.environ.get("CI"):  # optional dependency: skip locally, fail loudly in CI
    pytest.importorskip("cryptography", reason="needs the optional 'cryptography' package")
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from scientia_x.evidence_ledger import ZERO, digest, sign_event
from scientia_x.evidence_trust import key_id, sign_policy, sign_checkpoint, verify_transition, audit_history, audit_policy_chain


def setup_history():
    keys={r:Ed25519PrivateKey.generate() for r in ("root","witness","model","calibration","evaluator","new_model")}
    public={r:k.public_key() for r,k in keys.items()}
    epochs={r:[[1,key_id(public[r])]] for r in ("model","calibration","evaluator")}
    def policy(version=1,previous=ZERO,ep=None,revoked=()):
        return sign_policy(keys["root"],ledger_id="lab",version=version,previous=previous,
                           epochs=epochs if ep is None else ep,revoked=sorted(revoked))
    def event(events,kind,study,pin,parent=ZERO,unit=None,role=None):
        role=role or dict(MODEL="model",CALIBRATION="calibration",CONSUME="evaluator")[kind]
        return sign_event(keys[role],ledger_id="lab",seq=len(events)+1,
                          previous=digest(events[-1]) if events else ZERO,kind=kind,
                          study=study,pin=pin,parent=parent,unit=unit)
    def witness(events,p):
        return sign_checkpoint(keys["witness"],ledger_id="lab",policy_pin=digest(p),
                               sequence=len(events),head=digest(events[-1]) if events else ZERO)
    def audit(events,p,c=None,**overrides):
        c=witness(events,p) if c is None else c
        kw=dict(root_key=public["root"],witness_key=public["witness"],ledger_id="lab",
                policy_pin=digest(p),checkpoint_pin=digest(c))
        return audit_history(events,p,c,**dict(kw,**overrides))
    def transition(a,b,c):
        return verify_transition(a,b,c,root_key=public["root"],witness_key=public["witness"],
                                 ledger_id="lab",old_pin=digest(a),new_pin=digest(b),checkpoint_pin=digest(c))
    return public,epochs,policy,event,witness,audit,transition


def test_rotation_preserves_history_and_rejects_old_key():
    pub,ep,policy,event,witness,audit,transition=setup_history()
    a=policy()
    events=[event([],"MODEL","first","a"*64)]
    nxt=deepcopy(ep);nxt["model"].append([2,key_id(pub["new_model"])])
    b=policy(2,digest(a),nxt)
    assert transition(a,b,witness(events,a))["activation_sequence"]==2
    new=event(events,"MODEL","second","b"*64,role="new_model")
    assert audit(events+[new],b)["status"]=="AUDITED"
    old=event(events,"MODEL","second","b"*64)
    with pytest.raises(ValueError,match="signature"):
        audit(events+[old],b)


def test_revoked_model_propagates_and_never_restores_consumption():
    pub,ep,policy,event,witness,audit,transition=setup_history()
    a=policy(); es=[]
    es.append(event(es,"MODEL","first","a"*64))
    es.append(event(es,"CALIBRATION","first","b"*64,"a"*64))
    es.append(event(es,"CONSUME","first","c"*64,"b"*64,"unit:1"))
    nxt=deepcopy(ep);nxt["model"].append([4,key_id(pub["new_model"])])
    b=policy(2,digest(a),nxt,[key_id(pub["model"])])
    transition(a,b,witness(es,a))
    es.append(event(es,"MODEL","second","d"*64,role="new_model"))
    result=audit(es,b)
    assert result["consumed"]==["unit:1"]
    assert [r["status"] for r in result["records"]]==["QUARANTINED"]*3+["SIGNATURE_VALID"]
    assert result["records"][1]["reasons"]==["QUARANTINED_DEPENDENCY"]


def test_revoked_evaluator_preserves_consumption():
    pub,ep,policy,event,witness,audit,transition=setup_history()
    a=policy(); es=[]
    es.append(event(es,"MODEL","first","a"*64))
    es.append(event(es,"CALIBRATION","first","b"*64,"a"*64))
    es.append(event(es,"CONSUME","first","c"*64,"b"*64,"unit:1"))
    b=policy(2,digest(a),ep,[key_id(pub["evaluator"])])
    transition(a,b,witness(es,a))
    result=audit(es,b)
    assert result["consumed"]==["unit:1"]
    assert [r["status"] for r in result["records"]]==["SIGNATURE_VALID","SIGNATURE_VALID","QUARANTINED"]


def test_policy_and_witness_tamper_and_rollback():
    pub,ep,policy,event,witness,audit,transition=setup_history()
    a=policy(); es=[event([],"MODEL","first","a"*64)]
    c=witness(es,a)
    with pytest.raises(ValueError,match="length"):
        audit([],a,c)
    bad=deepcopy(c);bad["body"]["head"]="a"*64
    with pytest.raises(ValueError,match="signature"):
        audit(es,a,bad)
    with pytest.raises(ValueError,match="pin"):
        audit(es,a,c,checkpoint_pin="f"*64)
    with pytest.raises(ValueError,match="pin"):
        audit(es,a,c,policy_pin="f"*64)
    fork=[event([],"MODEL","first","b"*64)]
    with pytest.raises(ValueError,match="head"):
        audit(fork,a,c)


def test_transition_rejects_retroactive_rotation_and_unrevocation():
    pub,ep,policy,event,witness,audit,transition=setup_history()
    a=policy();es=[event([],"MODEL","first","a"*64)]
    es.append(event(es,"CALIBRATION","first","b"*64,"a"*64))
    nxt=deepcopy(ep);nxt["model"].append([2,key_id(pub["new_model"])])
    with pytest.raises(ValueError,match="rotation"):
        transition(a,policy(2,digest(a),nxt),witness(es,a))
    b=policy(2,digest(a),ep,[key_id(pub["model"])])
    transition(a,b,witness(es,a))
    with pytest.raises(ValueError,match="nonmonotone"):
        transition(b,policy(3,digest(b),ep),witness(es,b))


def test_distinct_independent_trust_roots_and_roles():
    pub,ep,policy,event,witness,audit,transition=setup_history()
    bad=deepcopy(ep);bad["model"]=[[1,key_id(pub["witness"])]]
    with pytest.raises(ValueError,match="reused"):
        audit([],policy(ep=bad))
    bad=deepcopy(ep);bad["model"]=[[1,key_id(pub["calibration"])]]
    with pytest.raises(ValueError,match="reused"):
        audit([],policy(ep=bad))


def test_revocation_never_releases_reused_unit():
    pub,ep,policy,event,witness,audit,transition=setup_history()
    a=policy();es=[]
    es.append(event(es,"MODEL","first","a"*64))
    es.append(event(es,"CALIBRATION","first","b"*64,"a"*64))
    es.append(event(es,"CONSUME","first","c"*64,"b"*64,"unit:1"))
    b=policy(2,digest(a),ep,[key_id(pub["evaluator"])])
    es.append(event(es,"CONSUME","first","d"*64,"b"*64,"unit:1"))
    with pytest.raises(ValueError,match="already consumed"):
        audit(es,b)


def test_full_policy_chain_and_forked_transition_witness():
    pub,ep,policy,event,witness,audit,transition=setup_history()
    a=policy(); es=[event([],"MODEL","first","a"*64)]
    nxt=deepcopy(ep);nxt["model"].append([2,key_id(pub["new_model"])])
    b=policy(2,digest(a),nxt,[key_id(pub["model"])])
    w=witness(es,a)
    es.append(event(es,"MODEL","second","b"*64,role="new_model"))
    final=witness(es,b)
    args=dict(root_key=pub["root"],witness_key=pub["witness"],ledger_id="lab",
              policy_pin=digest(b),checkpoint_pin=digest(final))
    result=audit_policy_chain(es,[a,b],[w],final,**args)
    assert result["policy_chain_versions"]==2
    assert [r["status"] for r in result["records"]]==["QUARANTINED","SIGNATURE_VALID"]
    fork=[event([],"MODEL","first","d"*64)]
    with pytest.raises(ValueError,match="head"):
        audit_policy_chain(es,[a,b],[witness(fork,a)],final,**args)
    with pytest.raises(ValueError,match="genesis"):
        audit_policy_chain(es,[b],[],final,**args)


def test_genesis_cannot_include_retroactive_epochs_or_revocations():
    pub,ep,policy,event,witness,audit,transition=setup_history()
    bad=deepcopy(ep);bad["model"].append([2,key_id(pub["new_model"])])
    with pytest.raises(ValueError,match="genesis"):
        audit([],policy(ep=bad))
    with pytest.raises(ValueError,match="genesis"):
        audit([],policy(revoked=[key_id(pub["model"])]))
