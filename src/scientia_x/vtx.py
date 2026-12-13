"""Bounded evaluation of preregistered observable effects (VTX-II).

All uncertainty bounds, provenance and controls are supplied by the caller.
Decisions apply only to the named endpoint. No mechanism is inferred.
"""

from hashlib import sha256
import json
from math import fsum, ulp

from ._vtx_physics import predict


UNITS = {"clock": "1", "force": "N", "energy": "J", "aging": "Cohen_d"}
SCHEMA = "vtx-ii/1"


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(raw.encode()).hexdigest()


def _fields(row, keys):
    if not isinstance(row, dict) or set(row) != set(keys.split()):
        raise ValueError(f"expected exactly {keys}")


def _label(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 512 or value != value.strip():
        raise ValueError("invalid or empty label")
    return value


def _number(value):
    if type(value) not in (int, float) or not -1e100 <= value <= 1e100:
        raise ValueError("expected bounded finite number")
    return float(value)


def _positive(value):
    value = _number(value)
    if value <= 0:
        raise ValueError("positive value required")
    return value


def pin(plan):
    """Pin endpoints, units, margins and the full roster before reading results."""
    _fields(plan, "schema study origin kind endpoint unit direction minimum margin labs")
    kind = _label(plan["kind"])
    if plan["schema"] != SCHEMA or kind not in UNITS or plan["unit"] != UNITS[kind]:
        raise ValueError("invalid schema, domain or unit")
    if plan["origin"] not in ("synthetic", "site", "published"):
        raise ValueError("unknown data origin")
    if kind == "aging" and plan["origin"] != "published":
        raise ValueError("aging accepts published aggregate estimates only")
    for key in ("study", "endpoint"):
        _label(plan[key])
    if type(plan["direction"]) is not int or plan["direction"] not in (-1, 1):
        raise ValueError("effect direction must be +1 or -1")
    if _positive(plan["margin"]) >= _positive(plan["minimum"]):
        raise ValueError("equivalence margin must be below minimum effect")
    labs = plan["labs"]
    if (not isinstance(labs, list) or not 1 <= len(labs) <= 32
            or len({_label(lab).casefold() for lab in labs}) != len(labs)):
        raise ValueError("invalid replication roster")
    return digest(plan)


def _aging(record, plan):
    _fields(record, "lab source cohort endpoint estimate lower95 upper95")
    if record["endpoint"] != plan["endpoint"]:
        raise ValueError("cannot pool different endpoints")
    _label(record["cohort"])
    if not _label(record["source"]).startswith("https://"):
        raise ValueError("published source URL required")
    x, lo, hi = (_number(record[k]) for k in ("estimate", "lower95", "upper95"))
    if not lo < x < hi:
        raise ValueError("invalid reported 95% interval")
    sign = plan["direction"]
    bounds = [lo, hi] if sign == 1 else [-hi, -lo]
    return dict(estimate=x, reported_95=[lo, hi], interval=bounds,
                includes_zero=lo <= 0 <= hi, issues=[])


def _physical(record, plan):
    keys = "lab source calibration blinded randomized complete active sham active_bound sham_bound check"
    _fields(record, keys + (" swap" if plan["kind"] == "clock" else ""))
    _label(record["calibration"])
    issues = []
    for key in ("blinded", "randomized", "complete"):
        if type(record[key]) is not bool:
            raise ValueError("control flags must be booleans")
        if not record[key]:
            issues.append("missing_" + key)
    check = record["check"]
    _fields(check, "reference observed bound")
    ref, measured = _number(check["reference"]), _number(check["observed"])
    uncertainty = _positive(check["bound"])
    margin = plan["margin"]
    if abs(ref) < plan["minimum"] or abs(measured-ref) + uncertainty > margin:
        issues.append("failed_calibration")
    active, sham = (predict(plan["kind"], record[k]) for k in ("active", "sham"))
    if plan["kind"] == "energy" and record["active"]["time_s"] != record["sham"]["time_s"]:
        raise ValueError("energy comparison requires the same time grid")
    if active["unit"] != sham["unit"] or active["unit"] != plan["unit"]:
        raise ValueError("model unit mismatch")
    # Include the rounding scale of the individual terms, even if they cancel.
    for name, model in (("active", active), ("sham", sham)):
        values = [model["observed"], model["expected"], *model["terms"].values()]
        for v in values:
            _number(v)
        model["residual"] = fsum((model["observed"], -model["expected"]))
        if plan["kind"] == "energy":
            storage = record[name]["stored_J"]
            values.extend((storage[0], storage[-1]))
        model["roundoff_allowance"] = 16*fsum(ulp(v) for v in values)
    ba = _positive(record["active_bound"]) + active["roundoff_allowance"]
    bs = _positive(record["sham_bound"]) + sham["roundoff_allowance"]
    if abs(sham["residual"]) + bs > margin:
        issues.append("sham_outside_margin")
    raw = active["observed"] - sham["observed"]
    expected = active["expected"] - sham["expected"]
    residual = active["residual"] - sham["residual"]
    bound = ba + bs
    result = dict(active=active, sham=sham, raw=raw, expected=expected, bound=bound)
    if plan["kind"] == "clock":
        # Keep the readout sign convention fixed while exchanging the devices.
        # The corrected contrasts are D+B then -D+B for device D and bias B.
        swap = record["swap"]
        _fields(swap, "reversed_residual bound")
        reverse = _number(swap["reversed_residual"])
        bound = (bound + _positive(swap["bound"]))/2
        bias = (residual + reverse)/2
        residual = (residual - reverse)/2
        if abs(bias) + bound > margin:
            issues.append("readout_bias_or_imprecise_swap")
        result["swap"] = dict(device=residual, readout_bias=bias, bound=bound)
    effect = plan["direction"] * residual
    result.update(interval=[effect-bound, effect+bound], issues=issues)
    return result


def assess(plan, records, *, expected_plan_digest):
    """Use every preregistered replication. No fitting or tuning of the margin."""
    commitment = pin(plan)
    if commitment != expected_plan_digest:
        raise ValueError("plan digest mismatch")
    if not isinstance(records, list) or len(records) > 32:
        raise ValueError("expected a bounded record list")
    aging = plan["kind"] == "aging"
    by_lab, issues = {}, []
    seen = set()
    for row in records:
        if not isinstance(row, dict):
            raise ValueError("expected a record")
        lab, source = _label(row.get("lab")), _label(row.get("source"))
        if lab not in plan["labs"] or lab in by_lab:
            raise ValueError("unregistered or duplicate lab")
        result = _aging(row, plan) if aging else _physical(row, plan)
        keys = [("source", source.casefold())]
        if aging:
            keys.append(("cohort", row["cohort"].casefold()))
        else:
            keys.append(("calibration", row["calibration"].casefold()))
            # Numeric normalization prevents int/float spelling from creating
            # apparent independent replicates of a single trace.
            trace = [{k: list(map(float, xs)) if isinstance(xs, (tuple, list)) else float(xs)
                      for k, xs in row[name].items()} for name in ("active", "sham")]
            keys.append(("trace", digest(trace)))
        for key in keys:
            if key in seen:
                issues.append("reused_" + key[0])
            seen.add(key)
        issues.extend(result["issues"])
        by_lab[lab] = dict(source=source, **result)
    if len(by_lab) < 2:
        issues.append("replication_required")
    if len(by_lab) != len(plan["labs"]):
        issues.append("missing_registered_lab")

    minimum, margin = plan["minimum"], plan["margin"]
    rows = tuple(by_lab.values())
    status = "UNRESOLVED"
    if not issues:
        if all(r["interval"][0] >= minimum for r in rows):
            status = "SUPPORTED"
        elif not aging and all(max(map(abs, r["interval"])) <= margin
                               and abs(r["raw"]) - r["bound"] > margin
                               and abs(r["expected"]) > margin for r in rows):
            status = "CONVENTIONALLY_EXPLAINED"
        elif all(r["interval"][1] < minimum for r in rows):
            status = "REFUTED"
        else:
            issues.append("mixed_or_insufficient_precision")
    return dict(plan=dict(plan, labs=list(plan["labs"])), plan_digest=commitment, evidence_digest=digest(records),
                endpoint_status=status, mechanism_status="UNRESOLVED", issues=sorted(set(issues)),
                results=by_lab)


def verify(plan, records, report, *, expected_plan_digest, expected_report_digest):
    """Recompute a pinned result. Provenance requires independent human review."""
    try:
        if digest(report) != expected_report_digest:
            return False
        rebuilt = assess(plan, records, expected_plan_digest=expected_plan_digest)
        return digest(rebuilt) == expected_report_digest
    except (TypeError, KeyError, ValueError, ArithmeticError, RecursionError):
        return False
