"""Source-bound identities for continuation and its ordered retention planner.

This leaf deliberately imports neither consumer. Source changes invalidate
local checkpoints; identities detect drift, not malicious source replacement.
"""
from hashlib import sha256
from pathlib import Path


def _identity(domain, names):
    root = Path(__file__).resolve().parent
    digest = sha256(domain.encode('ascii') + b'\0')
    for name in names:
        digest.update(name.encode('ascii') + b'\0')
        digest.update(sha256((root / name).read_bytes()).digest())
    return digest.hexdigest()


def continuation_id():
    return _identity('scientia-continuation-source-v2',
                     ('_retention_identity.py', 'continuation.py'))


def planner_id():
    return _identity('scientia-retention-planner-source-v2',
                     ('_retention_identity.py', 'continuation.py', 'retention_plan.py'))
