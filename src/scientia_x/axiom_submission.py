"""Portable proposal-only boundary. No APEDP-X verdict or holdout access."""
import hashlib
import json
from .axiom_bridge import PolynomialCandidate

def _canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def export_candidate(candidate, *, training_digest, source_commit):
    if not isinstance(candidate,PolynomialCandidate):
        raise TypeError("expected polynomial candidate")
    for value,length in ((training_digest,64),(source_commit,40)):
        if not isinstance(value,str) or len(value)!=length or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("invalid provenance digest")
    body={"schema":"axiom-proposal-v1","proposer_id":"axiom-x",
          "family":"static_univariate_polynomial","coefficients":[candidate.a,candidate.b,candidate.c],
          "training_digest":training_digest,"source_commit":source_commit,
          "strategy_archetype":None,"status":"PROPOSED_ONLY"}
    return dict(body,candidate_id=hashlib.sha256(_canonical(body)).hexdigest())

def validate_submission(record):
    if not isinstance(record,dict):
        raise ValueError("invalid submission")
    try:
        a,b,c=record["coefficients"]
        expected=export_candidate(PolynomialCandidate("validation",a,b,c),
            training_digest=record["training_digest"],source_commit=record["source_commit"])
    except (KeyError,TypeError,ValueError) as exc:
        raise ValueError("invalid submission") from exc
    if _canonical(record)!=_canonical(expected):
        raise ValueError("submission mismatch")
    return expected

def to_apedp_proposal(record):
    """Optional receiver-side conversion; never execute arbitrary formula text.

    Static polynomial archetype is deliberately unset. Receiver must abstain
    unless its own governed contract explicitly supports this family.
    """
    r=validate_submission(record)
    from apedp_dyn.grammar.proposer_interface import CandidateProposal
    a,b,c=r["coefficients"]
    def predict(frame):
        import numpy as np
        x=frame["x"].to_numpy(dtype=float)
        with np.errstate(over="raise",invalid="raise"):
            y=(a*x+b)*x+c
        if not np.all(np.isfinite(y)):
            raise ValueError("nonfinite prediction")
        return y
    return CandidateProposal(proposer_id=r["proposer_id"],candidate_id=r["candidate_id"],
        formula=f"({a}*x+({b}))*x+({c})",strategy_archetype=None,
        declared_scale_invariant=False,declared_nominal_dependencies=("x",),
        compute_score=predict,parameters={"a":a,"b":b,"c":c},
        metadata={"submission":r,"status":"PROPOSED_ONLY"})
