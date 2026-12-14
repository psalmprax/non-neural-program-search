"""Opt-in release adapter using the actual pinned predictor.

Instantiate in a trusted service, never with request-selected callbacks.
The loader is the protected-data boundary. It must independently enforce
the mapping of unit/query pins to labels; this module is not an ACL.
"""
from copy import deepcopy
from fractions import Fraction
from .prediction_provenance import evaluate_pinned
from .predictive_calibration import _number
from .evidence_ledger import IncrementalJournal
from .governed_evidence import GovernedJournal
from .release_authority import ReleaseAuthority


class EvaluationBroker:
    def __init__(self, journal, *, load_labels, release_authority=None):
        if not isinstance(journal, (IncrementalJournal, GovernedJournal)) or not callable(load_labels):
            raise ValueError('trusted journal and label loader required')
        if release_authority is not None and (not isinstance(journal, GovernedJournal)
                or not isinstance(release_authority, ReleaseAuthority)):
            raise ValueError('shared release authority requires a governed journal')
        self._release_authority = release_authority
        self._journal = journal
        self._load_labels = load_labels

    def evaluate(self, record, *, checkpoint, model, calibration_manifest, queries,
                 model_pin, calibration_pin, query_ids):
        """Consume before loading final labels. A post-commit failure burns the unit."""
        # Trusted service accepts bounded JSON data; snapshot to avoid request mutation.
        record, model, calibration_manifest, queries, query_ids = deepcopy(
            (record, model, calibration_manifest, queries, query_ids))
        if not isinstance(query_ids, (list, tuple)) or len(query_ids) != 1:
            raise ValueError('one evaluation sampling unit per authorization')
        body = record.get('body') if type(record) is dict else None
        if (type(body) is not dict or body.get('kind') != 'CONSUME'
                or body.get('unit') != query_ids[0]
                or body.get('parent') != calibration_pin):
            raise ValueError('authorization does not match query unit or calibration')
        result = evaluate_pinned(model, calibration_manifest, queries,
                                 model_pin=model_pin, calibration_pin=calibration_pin,
                                 query_ids=query_ids)
        if result.get('status') not in ('CALIBRATED_PREDICTIONS', 'CALIBRATED_BATCH'):
            raise ValueError('prediction unresolved; authorization not consumed')
        receipt = result.get('provenance')
        if (type(receipt) is not dict or receipt.get('schema') != 'rdte-predict-receipt-v1'
                or receipt.get('model_pin') != model_pin
                or receipt.get('calibration_pin') != calibration_pin
                or receipt.get('query_pin') != body.get('pin')):
            raise ValueError('prediction receipt does not match signed authorization')
        consumed = self._journal.append(record, checkpoint=checkpoint,
                                        expected_model_pin=model_pin)
        # No protected label access occurs before the database commit.
        # The trusted loader binds the unit and exact query pin to stored outcomes.
        intervals = result['intervals']
        try:
            if self._release_authority is not None:
                def verify():
                    self._journal.confirm_release(record, consumed)
                    return True
                labels = self._release_authority.release(
                    body['unit'], body['pin'], verify=verify,
                    load=lambda: self._load_labels(body['unit'], body['pin']))
            else:
                if isinstance(self._journal, GovernedJournal):
                    self._journal.confirm_release(record, consumed)
                labels = self._load_labels(body['unit'], body['pin'])
            if not isinstance(labels, (tuple, list)) or len(labels) != len(intervals):
                raise ValueError('label protocol mismatch')
            values = [_number(x) for x in labels]
        except Exception:
            # A loader exception may contain protected label values; suppress
            # details at the response boundary. Do not retry a consumed unit.
            return dict(status='EVALUATION_FAILED_CONSUMED',
                        checkpoint=consumed['checkpoint'], query_pin=body['pin'],
                        unit=body['unit'])
        covered = sum(Fraction(r['interval'][0]) <= y <= Fraction(r['interval'][1])
                      for r, y in zip(intervals, values))
        # Deliberately do not return labels or individual residuals.
        return dict(status='EVALUATED', checkpoint=consumed['checkpoint'],
                    query_pin=body['pin'], unit=body['unit'], rows=len(values),
                    covered=covered, all_covered=covered == len(values),
                    failure_bound=result['failure_bound'])
