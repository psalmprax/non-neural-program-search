"""Opt-in externally pinned prediction protocol for RDTE V.1.

Commitments enforce content identity and declared sampling-unit separation,
not authentication, chronological ordering, actual independence or exchangeability.
Keep pins in an independent preregistration/ledger before accessing later data.
"""
import json
import re
from hashlib import sha256
from fractions import Fraction
from .predictive_calibration import _number, _points, predict_intervals
from .batch_prediction import predict_batch
from .sparse_obstruction import _basis


def pin(manifest):
    return sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=True, allow_nan=False).encode("ascii")).hexdigest()


def _ids(ids, limit):
    if not isinstance(ids, (tuple, list)) or not 1 <= len(ids) <= limit:
        raise ValueError("invalid sampling-unit manifest size")
    if any(type(x) is not str or not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", x)
           for x in ids) or len(set(ids)) != len(ids):
        raise ValueError("invalid or duplicate sampling-unit ID")
    return list(ids)


def freeze_model(training_ids, *, dimension, degree, coefficients,
                 alpha_power=4, contamination=0, shift_budget=0,
                 mode="point", batch_size=1):
    """Prepare a commitment before calibration labels are accessed."""
    if type(dimension) is not int or not 2 <= dimension <= 4 or type(degree) is not int or not 1 <= degree <= 3:
        raise ValueError("invalid model class")
    if type(alpha_power) is not int or not 2 <= alpha_power <= 12:
        raise ValueError("invalid confidence exponent")
    if type(contamination) is not int or not 0 <= contamination <= 32:
        raise ValueError("invalid contamination budget")
    shift = _number(shift_budget)
    if not 0 <= shift < 1 or shift + Fraction(1, 2**alpha_power) >= 1:
        raise ValueError("invalid shift budget")
    if (mode not in ("point", "batch") or type(batch_size) is not int
            or not 1 <= batch_size <= 64 or (mode == "point" and batch_size != 1)):
        raise ValueError("invalid sampling protocol")
    if not isinstance(coefficients, (tuple, list)) or len(coefficients) != len(_basis(dimension, degree)):
        raise ValueError("invalid coefficient vector")
    return dict(schema="rdte-predict-model-v1", training_ids=sorted(_ids(training_ids, 4096)),
                dimension=dimension, degree=degree,
                coefficients=[str(_number(x)) for x in coefficients],
                alpha_power=alpha_power, contamination=contamination,
                shift_budget=str(shift), mode=mode, batch_size=batch_size)


def _model(model, expected_pin):
    fields = {"schema", "training_ids", "dimension", "degree", "coefficients",
              "alpha_power", "contamination", "shift_budget", "mode", "batch_size"}
    if (type(model) is not dict or set(model) != fields
            or model.get("schema") != "rdte-predict-model-v1"):
        raise ValueError("invalid model manifest")
    normalized = freeze_model(**{k: v for k, v in model.items() if k != "schema"})
    if normalized != model or type(expected_pin) is not str or pin(normalized) != expected_pin:
        raise ValueError("model commitment mismatch")
    return normalized


def _rows(rows, d, labels):
    return [[*map(str, p), *([str(y)] if labels else [])]
            for p, y in _points(rows, d, labels)]


def freeze_calibration(model, *, model_pin, calibration_ids, calibration):
    """Bind labeled calibration rows to an externally retained model pin."""
    m = _model(model, model_pin)
    ids = _ids(calibration_ids, 512)
    if set(ids) & set(m["training_ids"]):
        raise ValueError("training/calibration sampling-unit overlap")
    if not isinstance(calibration, (list, tuple)) or len(calibration) != len(ids):
        raise ValueError("calibration ID count mismatch")
    if m["mode"] == "point":
        rows = _rows(calibration, m["dimension"], True)
    else:
        rows = []
        for batch in calibration:
            if not isinstance(batch, (list, tuple)) or len(batch) != m["batch_size"]:
                raise ValueError("calibration batch size mismatch")
            rows.append(_rows(batch, m["dimension"], True))
    return dict(schema="rdte-predict-calibration-v1", model_pin=model_pin,
                calibration_ids=ids, calibration=rows)


def evaluate_pinned(model, calibration_manifest, queries, *, model_pin,
                    calibration_pin, query_ids):
    """Replay the pinned model and calibration; reject ID overlap before inference."""
    m = _model(model, model_pin)
    fields = {"schema", "model_pin", "calibration_ids", "calibration"}
    if (type(calibration_manifest) is not dict or set(calibration_manifest) != fields
            or calibration_manifest.get("schema") != "rdte-predict-calibration-v1"):
        raise ValueError("invalid calibration manifest")
    expected = freeze_calibration(m, model_pin=model_pin,
                                  calibration_ids=calibration_manifest["calibration_ids"],
                                  calibration=calibration_manifest["calibration"])
    if expected != calibration_manifest or type(calibration_pin) is not str or pin(expected) != calibration_pin:
        raise ValueError("calibration commitment mismatch")
    ids = _ids(query_ids, 512)
    rows = _rows(queries, m["dimension"], False)
    if (m["mode"] == "point" and len(ids) != len(rows)) or (
            m["mode"] == "batch" and (len(ids) != 1 or len(rows) != m["batch_size"])):
        raise ValueError("query sampling protocol mismatch")
    if set(ids) & (set(m["training_ids"]) | set(expected["calibration_ids"])):
        raise ValueError("query sampling-unit overlap")
    fn = predict_intervals if m["mode"] == "point" else predict_batch
    kwargs = {k: m[k] for k in ("dimension", "degree", "coefficients",
                                 "alpha_power", "contamination", "shift_budget")}
    result = fn(expected["calibration"], rows, **kwargs)
    result["provenance"] = dict(schema="rdte-predict-receipt-v1",
                                model_pin=model_pin, calibration_pin=calibration_pin,
                                query_pin=pin(dict(schema="rdte-predict-query-v1",
                                                   calibration_pin=calibration_pin,
                                                   ids=ids, rows=rows)),
                                separation="declared_sampling_unit_ids_only",
                                authenticated=False, chronology_verified=False)
    return result
