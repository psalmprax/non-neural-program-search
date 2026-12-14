"""Bind PCRG statistical evidence nodes to independently pinned ledger history.

Evidence-node pins identify signed CALIBRATION records, not arbitrary payload
hashes. The audit verifies the chain, not observations or statistical validity.
No signed MODEL or CONSUME event is promoted to outcome evidence.
"""
from .evidence_ledger import digest
from .evidence_trust import audit_policy_chain
from .reasoning_graph import audit, _bounded, _pin, MAX_OPS, MAX_NODES


def audit_with_ledger(nodes, events, policies, transition_witnesses, final_checkpoint, *,
                      root_key, witness_key, ledger_id, genesis_pin, policy_pin,
                      checkpoint_pin, max_ops=MAX_OPS):
    if (type(nodes) is not list or not 1<=len(nodes)<=MAX_NODES
            or not _pin(genesis_pin) or not isinstance(policies,(list,tuple))
            or not 1<=len(policies)<=128):
        raise ValueError('invalid graph or genesis context')
    _bounded(nodes)
    if digest(policies[0])!=genesis_pin:
        raise ValueError('genesis pin mismatch')
    history=audit_policy_chain(events,policies,transition_witnesses,final_checkpoint,
                               root_key=root_key,witness_key=witness_key,ledger_id=ledger_id,
                               policy_pin=policy_pin,checkpoint_pin=checkpoint_pin)
    records={digest(e):r for e,r in zip(events,history['records'])}
    trusted,revoked,bindings=set(),set(),{}
    for n in nodes:
        if type(n) is not dict or n.get('kind')!='evidence':
            continue
        p=n.get('payload')
        if type(p) is not dict or not _pin(p.get('pin')) or not _pin(n.get('id')):
            raise ValueError('invalid evidence node')
        record=records.get(p['pin'])
        if record is None:
            continue
        bindings[n['id']]=dict(record_kind=record['kind'],payload_pin=record['pin'],
                               sequence=record['sequence'],signature_status=record['status'])
        if record['status']=='QUARANTINED':
            revoked.add(n['id'])
        elif record['kind']=='CALIBRATION' and p.get('scope')=='statistical':
            trusted.add(n['id'])
    # Bind by node ID, not just record hash: the same record may appear
    # in a different declared scope. Replay with no caller-trusted pins;
    # only annotate verified statistical bindings afterward. Empirical
    # evidence is never an algebraic proof premise.
    graph=audit(nodes,revoked_ids=revoked,max_ops=max_ops)
    for i in trusted:
        if graph['statuses'][i]=='UNRESOLVED':
            graph['statuses'][i]='PINNED_EVIDENCE'
    return dict(graph,ledger_checkpoint=history['checkpoint'],ledger_policy_pin=policy_pin,
                evidence_bindings=bindings,scientific_validity='NOT_ESTABLISHED')
