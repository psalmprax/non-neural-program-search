"""The vendored experiment ledger (src/vendor/experiment_ledger.py) is still the pinned upstream file, and still burns."""
import hashlib
import os
import re

import pytest

from vendor.experiment_ledger import (DatasetRole, FullLineageExperimentLedger, HoldoutContaminationError,
                                      HoldoutSliceFingerprint)

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "experiment_ledger.py")
MARK = b"# END OF VENDOR HEADER\n"


def test_vendored_bytes_match_the_pinned_upstream_file():
    data = open(PATH, "rb").read()
    header, body = data.split(MARK, 1)
    recorded = re.search(rb"SHA-256 of the upstream file: ([0-9a-f]{64})", header).group(1).decode()
    assert re.search(rb"Commit: 01c5f7610724f0f98629cb8b72bf054661f50d66", header)
    assert b"MIT License" in header and b"APEDP Contributors" in header
    assert hashlib.sha256(body).hexdigest() == recorded == \
        "ff508a5c77e5f907e449ec050a06b28e4066f5005ec2e411a3351077f9b96d93"


def test_a_failed_confirmation_burns_the_slice_for_everyone(tmp_path):
    ledger = FullLineageExperimentLedger(tmp_path / "ledger.jsonl")
    fp = HoldoutSliceFingerprint(content_hash="a" * 64, n_rows=3, n_cols=1)
    ledger.register_candidate("v1", proposer_id="p", formula="f1")
    ledger.record_data_exposure("v1", "H2", "slice", DatasetRole.CONFIRMATION_HOLDOUT, "FAILED", fingerprint=fp)
    ledger.register_candidate("v2", proposer_id="p", formula="f2")
    with pytest.raises(HoldoutContaminationError):
        ledger.record_data_exposure("v2", "H2", "other name", DatasetRole.CONFIRMATION_HOLDOUT, fingerprint=fp)
    reopened = FullLineageExperimentLedger(tmp_path / "ledger.jsonl")       # the burn survives a reload
    assert reopened.is_holdout_burned("H2", "SLICE")
