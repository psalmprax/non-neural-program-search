from fractions import Fraction
from itertools import permutations
import pytest
from scientia_x.predictive_calibration import _quantile, predict_intervals
from scientia_x.sparse_obstruction import _basis


def test_exact_rank_coverage():
    scores=list(range(8))
    failures=0
    for target in scores:
        cal=[x for x in scores if x!=target]
        radius,_=_quantile(cal,Fraction(1,4),0)
        failures+=target>radius
    assert Fraction(failures,8)==Fraction(1,4)


def test_replacement_dominates_clean_quantile():
    clean=list(range(20))
    reference,_=_quantile(clean,Fraction(1,4),0)
    for i in range(len(clean)):
        for j in range(i+1,len(clean)):
            changed=clean[:]
            changed[i]=changed[j]=-100
            radius,_=_quantile(changed,Fraction(1,4),2)
            assert radius>=reference


def test_polynomial_predictions_and_shift():
    terms=_basis(2,2)
    coefficients=[3 if t==(1,1) else 0 for t in terms]
    cal=[(1,2,6+i%3) for i in range(32)]
    r=predict_intervals(cal,[(2,3)],dimension=2,degree=2,
                        coefficients=coefficients,shift_budget="1/32")
    assert r["status"]=="CALIBRATED_PREDICTIONS"
    assert r["radius"]=="2"
    assert r["intervals"][0]["prediction"]=="18"
    assert r["intervals"][0]["interval"]==("16","20")
    assert r["failure_bound"]=="3/32"


def test_abstention_and_invalid():
    kwargs=dict(dimension=2,degree=1,coefficients=[0]*3)
    r=predict_intervals([(0,0,1)]*8,[(0,0)],**kwargs)
    assert r["status"]=="UNRESOLVED"
    assert r["intervals"]==[]
    with pytest.raises(ValueError):
        predict_intervals([(0,0,1)]*32,[(0,0)],shift_budget=1,**kwargs)

# Externally pinned, opt-in provenance protocol.
from copy import deepcopy
from scientia_x.prediction_provenance import (
    pin, freeze_model, freeze_calibration, evaluate_pinned,
)


def _pinned_fixture(mode="point"):
    model = freeze_model(["train:0"], dimension=2, degree=1,
                         coefficients=[0]*3, alpha_power=2, mode=mode,
                         batch_size=1 if mode == "point" else 2)
    rows = [(0, 0, i % 3) for i in range(8)]
    if mode == "batch":
        rows = [[r, (0, 0, 3)] for r in rows]
    cal = freeze_calibration(model, model_pin=pin(model),
                             calibration_ids=[f"cal:{i}" for i in range(8)],
                             calibration=rows)
    return model, cal


def test_pinned_prediction_equivalence_and_repeated_coordinates():
    model, cal = _pinned_fixture()
    result = evaluate_pinned(model, cal, [(0, 0)], model_pin=pin(model),
                             calibration_pin=pin(cal), query_ids=["query:0"])
    reference = predict_intervals(cal["calibration"], [(0, 0)], dimension=2,
                                  degree=1, coefficients=[0]*3, alpha_power=2)
    assert result["intervals"] == reference["intervals"]
    assert result["status"] == reference["status"]
    assert not result["provenance"]["authenticated"]
    assert not result["provenance"]["chronology_verified"]


def test_pinned_model_and_calibration_tampering():
    model, cal = _pinned_fixture()
    for field, value in [("alpha_power", 3), ("coefficients", ["1", "0", "0"])]:
        changed = dict(model, **{field: value})
        with pytest.raises(ValueError, match="model commitment"):
            evaluate_pinned(changed, cal, [(0, 0)], model_pin=pin(model),
                            calibration_pin=pin(cal), query_ids=["query:0"])
    changed = deepcopy(cal)
    changed["calibration"][0][-1] = "99"
    with pytest.raises(ValueError, match="calibration commitment"):
        evaluate_pinned(model, changed, [(0, 0)], model_pin=pin(model),
                        calibration_pin=pin(cal), query_ids=["query:0"])


def test_pinned_sampling_unit_separation():
    model, cal = _pinned_fixture()
    for ids in (["train:0"], ["cal:0"], ["query:0", "query:0"]):
        with pytest.raises(ValueError):
            evaluate_pinned(model, cal, [(0, 0)]*len(ids), model_pin=pin(model),
                            calibration_pin=pin(cal), query_ids=ids)
    with pytest.raises(ValueError, match="training/calibration"):
        freeze_calibration(model, model_pin=pin(model), calibration_ids=["train:0"],
                           calibration=[(0, 0, 1)])


def test_pinned_batch_protocol():
    model, cal = _pinned_fixture("batch")
    result = evaluate_pinned(model, cal, [(0, 0), (0, 0)], model_pin=pin(model),
                             calibration_pin=pin(cal), query_ids=["batch:future"])
    assert result["status"] == "CALIBRATED_BATCH"
    assert result["radius"] == "3"
    assert len(result["intervals"]) == 2
    with pytest.raises(ValueError, match="query sampling protocol"):
        evaluate_pinned(model, cal, [(0, 0)], model_pin=pin(model),
                        calibration_pin=pin(cal), query_ids=["batch:future"])
    with pytest.raises(ValueError, match="query sampling-unit overlap"):
        evaluate_pinned(model, cal, [(0, 0), (0, 0)], model_pin=pin(model),
                        calibration_pin=pin(cal), query_ids=["cal:0"])


def test_pinned_malformed_manifests_fail_closed():
    model, cal = _pinned_fixture()
    bad = dict(model)
    del bad["alpha_power"]
    with pytest.raises(ValueError, match="invalid model manifest"):
        evaluate_pinned(bad, cal, [(0, 0)], model_pin=pin(model),
                        calibration_pin=pin(cal), query_ids=["query:0"])
    bad_cal = dict(cal)
    del bad_cal["calibration_ids"]
    with pytest.raises(ValueError, match="invalid calibration manifest"):
        evaluate_pinned(model, bad_cal, [(0, 0)], model_pin=pin(model),
                        calibration_pin=pin(cal), query_ids=["query:0"])
