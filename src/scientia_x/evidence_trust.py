"""Offline trust-policy and checkpoint audit for the signed evidence ledger.

The trusted caller pins policy and witness records independently. This is not
a live key-distribution service, timestamp authority or release-broker upgrade.
"""
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature
from .evidence_ledger import ZERO, ROLES, MAX_EVENTS, canonical, digest, _id, _hex, _empty, _apply

MAX_POLICY_VERSIONS = 128
MAX_EPOCHS = 128


def key_id(key):
    return key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


def _signed(private, body):
    return dict(body=body, signature=private.sign(canonical(body)).hex())


def sign_policy(private, *, ledger_id, version, previous, epochs, revoked):
    return _signed(private, dict(schema="rdte-trust-policy-v1", ledger_id=ledger_id,
                                version=version, previous=previous, epochs=epochs, revoked=revoked))


def sign_checkpoint(private, *, ledger_id, policy_pin, sequence, head):
    return _signed(private, dict(schema="rdte-witness-checkpoint-v1", ledger_id=ledger_id,
                                policy_pin=policy_pin, sequence=sequence, head=head))


def _verified(record, key, expected_pin, fields):
    if (type(record) is not dict or set(record) != {"body", "signature"}
            or type(record["body"]) is not dict or set(record["body"]) != fields
            or not _hex(record["signature"], 128) or not _hex(expected_pin)
            or not isinstance(key, Ed25519PublicKey)):
        raise ValueError("invalid signed envelope")
    try:
        key.verify(bytes.fromhex(record["signature"]), canonical(record["body"]))
    except InvalidSignature as exc:
        raise ValueError("invalid authority signature") from exc
    if digest(record) != expected_pin:
        raise ValueError("external pin mismatch")
    return record["body"]


def verify_policy(policy, *, root_key, witness_key, expected_pin, ledger_id):
    p = _verified(policy, root_key, expected_pin,
                  {"schema","ledger_id","version","previous","epochs","revoked"})
    v, epochs, revoked = p["version"], p["epochs"], p["revoked"]
    if (p["schema"] != "rdte-trust-policy-v1" or not _id(ledger_id) or p["ledger_id"] != ledger_id
            or type(v) is not int or not 1 <= v <= MAX_POLICY_VERSIONS
            or not _hex(p["previous"]) or (p["previous"] == ZERO) != (v == 1)
            or type(epochs) is not dict or set(epochs) != set(ROLES.values())
            or type(revoked) is not list or len(revoked) > MAX_EPOCHS
            or not isinstance(witness_key, Ed25519PublicKey)
            or key_id(root_key) == key_id(witness_key)):
        raise ValueError("invalid trust policy")
    seen = {key_id(root_key), key_id(witness_key)}
    known = set()
    for role, entries in epochs.items():
        if type(entries) is not list or not 1 <= len(entries) <= MAX_EPOCHS:
            raise ValueError("invalid epoch list")
        last = 0
        for e in entries:
            if (type(e) is not list or len(e) != 2 or type(e[0]) is not int
                    or not last < e[0] <= MAX_EVENTS + 1
                    or (last == 0 and e[0] != 1) or not _hex(e[1]) or e[1] in seen):
                raise ValueError("invalid or reused authority key")
            last = e[0]
            seen.add(e[1]); known.add(e[1])
    if (len(known) > MAX_EPOCHS or any(not _hex(k) or k not in known for k in revoked)
            or revoked != sorted(set(revoked))):
        raise ValueError("invalid revocation list")
    if v == 1 and (revoked or any(len(es) != 1 for es in epochs.values())):
        raise ValueError("genesis requires one initial key per role and no revocations")
    return p


def verify_checkpoint(checkpoint, *, witness_key, expected_pin, ledger_id, policy_pin):
    c = _verified(checkpoint, witness_key, expected_pin,
                  {"schema","ledger_id","policy_pin","sequence","head"})
    if (c["schema"] != "rdte-witness-checkpoint-v1" or c["ledger_id"] != ledger_id
            or c["policy_pin"] != policy_pin or type(c["sequence"]) is not int
            or not 0 <= c["sequence"] <= MAX_EVENTS or not _hex(c["head"])
            or (c["sequence"] == 0) != (c["head"] == ZERO)):
        raise ValueError("invalid checkpoint context")
    return c["sequence"], c["head"]


def verify_transition(old, new, checkpoint, *, root_key, witness_key, ledger_id,
                      old_pin, new_pin, checkpoint_pin):
    """Check one policy update against an independently pinned preceding tip.

    The caller must separately audit the witnessed prefix and retain the new
    policy pin; this routine cannot tell whether supplied pins are current.
    """
    args = dict(root_key=root_key,witness_key=witness_key,ledger_id=ledger_id)
    a = verify_policy(old, expected_pin=old_pin, **args)
    b = verify_policy(new, expected_pin=new_pin, **args)
    seq, head = verify_checkpoint(checkpoint,witness_key=witness_key,
                                  expected_pin=checkpoint_pin,ledger_id=ledger_id,policy_pin=old_pin)
    if (b["version"] != a["version"]+1 or b["previous"] != old_pin
            or not set(a["revoked"]) <= set(b["revoked"])):
        raise ValueError("nonmonotone policy transition")
    for role in a["epochs"]:
        prior, nxt = a["epochs"][role], b["epochs"][role]
        if (len(nxt) not in (len(prior),len(prior)+1) or nxt[:len(prior)] != prior
                or (len(nxt)>len(prior) and (nxt[-1][0]!=seq+1 or prior[-1][0]>seq))):
            raise ValueError("rotation must begin after witnessed tip without rewriting epochs")
    return dict(status="VALID_TRANSITION", activation_sequence=seq+1, previous_head=head,
                policy_pin=new_pin)


def audit_history(events, policy, checkpoint, *, root_key, witness_key, ledger_id,
                  policy_pin, checkpoint_pin):
    """Replay exact history, retain consumption, and propagate quarantine.

    Revocation conservatively quarantines every event signed by that key,
    regardless of when compromise occurred. Descendants inherit quarantine.
    """
    if not isinstance(events,(list,tuple)) or len(events)>MAX_EVENTS:
        raise ValueError("journal limit")
    p = verify_policy(policy,root_key=root_key,witness_key=witness_key,
                      expected_pin=policy_pin,ledger_id=ledger_id)
    expected = verify_checkpoint(checkpoint,witness_key=witness_key,expected_pin=checkpoint_pin,
                                 ledger_id=ledger_id,policy_pin=policy_pin)
    if expected[0]!=len(events):
        raise ValueError("checkpoint length mismatch")
    state=_empty()
    # Resolve each role's active key by signed logical sequence.
    epochs={r:[(s,k,Ed25519PublicKey.from_public_bytes(bytes.fromhex(k))) for s,k in es]
            for r,es in p["epochs"].items()}
    revoked=set(p["revoked"])
    models, calibrations, results = {},{},[]
    for i, record in enumerate(events,1):
        active={r:next((k,pub) for s,k,pub in reversed(es) if s<=i) for r,es in epochs.items()}
        _apply(state,record,ledger_id,{r:pub for r,(k,pub) in active.items()})
        b=record["body"]
        role,kind,study=ROLES[b["kind"]],b["kind"],b["study"]
        signer=active[role][0]
        deps=[] if kind=="MODEL" else [models[study]] if kind=="CALIBRATION" else [calibrations[study]]
        reasons=[]
        if signer in revoked:
            reasons.append("REVOKED_SIGNER")
        if any(results[j-1]["status"]=="QUARANTINED" for j in deps):
            reasons.append("QUARANTINED_DEPENDENCY")
        result=dict(sequence=i,kind=kind,study=study,pin=b["pin"],unit=b["unit"],signer=signer,
                    dependencies=deps,status="QUARANTINED" if reasons else "SIGNATURE_VALID",
                    reasons=reasons)
        results.append(result)
        if kind=="MODEL": models[study]=i
        elif kind=="CALIBRATION": calibrations[study]=i
    if (state["seq"],state["previous"])!=expected:
        raise ValueError("checkpoint head mismatch")
    return dict(status="AUDITED_WITH_QUARANTINE" if any(r["reasons"] for r in results) else "AUDITED",
                policy_pin=policy_pin,checkpoint=expected,records=results,
                consumed=sorted(state["consumed"]),scientific_validity="NOT_ESTABLISHED")


def audit_policy_chain(events, policies, transition_witnesses, final_checkpoint, *,
                       root_key, witness_key, ledger_id, policy_pin, checkpoint_pin):
    """Audit genesis-to-current policy history against prefixes of final history.

    Historical witness records are signature checked; final policy and final
    checkpoint pins must come from the independent trust boundary. This does
    not establish freshness if the caller supplies old pins.
    """
    if (not isinstance(events,(list,tuple)) or len(events)>MAX_EVENTS
            or not isinstance(policies,(list,tuple)) or not 1<=len(policies)<=MAX_POLICY_VERSIONS
            or not isinstance(transition_witnesses,(list,tuple))
            or len(transition_witnesses)!=len(policies)-1):
        raise ValueError("invalid policy chain bounds")
    args=dict(root_key=root_key,witness_key=witness_key,ledger_id=ledger_id)
    # Verify final pinned history first; every transition must reference a
    # prefix of this exact history, never a caller-selected alternate branch.
    final=audit_history(events,policies[-1],final_checkpoint,policy_pin=policy_pin,
                        checkpoint_pin=checkpoint_pin,**args)
    genesis=verify_policy(policies[0],expected_pin=digest(policies[0]),**args)
    if genesis["version"]!=1:
        raise ValueError("missing genesis policy")
    last_seq=0
    for old,new,w in zip(policies,policies[1:],transition_witnesses):
        old_pin,new_pin,w_pin=digest(old),digest(new),digest(w)
        seq,_=verify_checkpoint(w,witness_key=witness_key,expected_pin=w_pin,
                                ledger_id=ledger_id,policy_pin=old_pin)
        if not last_seq<=seq<=len(events):
            raise ValueError("transition witness sequence out of order")
        audit_history(events[:seq],old,w,policy_pin=old_pin,checkpoint_pin=w_pin,**args)
        verify_transition(old,new,w,old_pin=old_pin,new_pin=new_pin,checkpoint_pin=w_pin,**args)
        last_seq=seq
    final["policy_chain_versions"]=len(policies)
    return final
