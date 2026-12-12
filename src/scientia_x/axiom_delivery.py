"""Recoverable delivery to a single continuous archive, using its idempotent observation IDs.

Single writer, one inbox per archive. Not a distributed atomic transaction.
"""
import hashlib
import json
from .axiom_execution import canonical,verify
from .continuous import ContinuousInferenceArchive

def deliver(inbox, archive, nonce, experiment_id, *, expected_x):
    row=inbox.db.execute("SELECT digest,record FROM evidence WHERE nonce=?",(nonce,)).fetchone()
    if row is None:
        raise ValueError("no accepted evidence")
    digest,payload=row
    record=json.loads(payload)
    if hashlib.sha256(canonical(record)).hexdigest()!=digest or not verify(record,inbox.key):
        raise ValueError("stored evidence integrity failure")
    if record["nonce"]!=nonce or record["x"]!=expected_x or record["executable_sha256"]!=inbox.approved_digest:
        raise ValueError("request mismatch")
    if experiment_id!=f"axiom-x-continuous:x={expected_x}" or experiment_id not in archive.experiments:
        raise ValueError("experiment mismatch")
    observation_id="axiom-authenticated:"+digest
    # The archive itself persists observation IDs and returns the original
    # snapshot for identical re-delivery, including after restart.
    for event in archive.ledger.events:
        if event.event_type==ContinuousInferenceArchive.OBSERVATION_EVENT:
            p=event.payload
            if p["experiment_id"]==experiment_id and p["observation_id"]!=observation_id:
                raise ValueError("experiment already observed")
    return archive.observe(experiment_id,record["measurement"],observation_id=observation_id)
