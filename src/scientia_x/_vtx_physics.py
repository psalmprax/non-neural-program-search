"""Conventional SI baselines for differential clocks, vertical force and energy.

A positive residual always means observed minus expected. These conditional
models do not establish calibration, synchronization or experimental closure.
"""

from math import fsum, isclose, isfinite
from typing import Mapping


_C = 299_792_458.0
_FIELDS = {
    "clock": {"observed_fraction", "height_m", "g_m_s2", "speed_m_s", "reference_speed_m_s",
              "delta_B_T", "sensitivity_per_T", "delta_E_V_m", "sensitivity_per_V_m"},
    "force": {"observed_N", "power_W", "reflectance", "beam_sign", "dipole_A_m2",
              "gradient_T_m", "fluid_density_kg_m3", "volume_m3", "g_m_s2", "background_N"},
    "energy": {"time_s", "input_W", "output_W", "heat_in_W", "heat_out_W", "stored_J"},
}


def _number(value):
    if (type(value) not in (int, float) or (type(value) is int and abs(value) >= 2**53)
            or not isfinite(value)):
        raise ValueError("expected finite SI values with exactly representable integers")
    return float(value)


def _clock(d):
    """Test minus reference fractional rate. Use one inertial speed frame and
    the mean gravitational acceleration along the signed height difference.
    Field sensitivities are measured local slopes within their calibrated range.
    """
    v, ref = d["speed_m_s"], d["reference_speed_m_s"]
    gravity = d["height_m"] * d["g_m_s2"] / _C**2
    if (d["g_m_s2"] < 0 or abs(gravity) > 1e-6
            or min(v, ref) < 0 or max(v, ref) > 1e-3 * _C):
        raise ValueError("outside weak-field, low-speed clock model")
    return d["observed_fraction"], "1", dict(
        gravity=gravity,
        motion=-(v - ref)*(v + ref)/(2 * _C**2),
        magnetic=d["delta_B_T"] * d["sensitivity_per_T"],
        electric=d["delta_E_V_m"] * d["sensitivity_per_V_m"],
    )


def _force(d):
    """Upward positive. The normal beam hits an opaque specular target.
    The fixed vertical dipole samples the local axial gradient. Background
    is the signed residual load measured separately from the listed forces.
    """
    if (d["beam_sign"] not in (-1, 1) or not 0 <= d["reflectance"] <= 1
            or min(d["power_W"], d["g_m_s2"], d["fluid_density_kg_m3"], d["volume_m3"]) < 0):
        raise ValueError("invalid force direction, reflectance or magnitude")
    return d["observed_N"], "N", dict(
        radiation=d["beam_sign"] * (d["power_W"] / _C) * (1 + d["reflectance"]),
        magnetic=d["dipole_A_m2"] * d["gradient_T_m"],
        buoyancy=d["fluid_density_kg_m3"] * d["volume_m3"] * d["g_m_s2"],
        background=d["background_N"],
    )


def _energy(inputs):
    """Closed mass boundary. All nonthermal powers are in input_W and output_W.
    Heat is counted separately. Each directional flow is nonnegative. Stored
    energy includes every reservoir relative to one fixed datum.
    """
    times = inputs["time_s"]
    if (not isinstance(times, (list, tuple)) or not 2 <= len(times) <= 4096
            or any(not isinstance(channel, (list, tuple)) or len(channel) != len(times)
                   for channel in inputs.values())):
        raise ValueError("expected 2–4096 samples per synchronized channel")
    d = {name: tuple(map(_number, channel)) for name, channel in inputs.items()}
    t = d["time_s"]
    steps = tuple(_number(b - a) for a, b in zip(t, t[1:]))
    if steps[0] <= 0 or any(not isclose(s, steps[0], rel_tol=1e-9) for s in steps):
        raise ValueError("time_s must increase at a uniform interval")

    def integrate(name):
        p = d[name]
        if min(p) < 0:
            raise ValueError("use nonnegative directional power channels")
        return fsum((a/2 + b/2)*dt for a, b, dt in zip(p, p[1:], steps))

    return integrate("output_W"), "J", dict(
        input=integrate("input_W"),
        heat_in=integrate("heat_in_W"),
        heat_out=-integrate("heat_out_W"),
        storage=d["stored_J"][0] - d["stored_J"][-1],
    )


def predict(kind: str, inputs: dict) -> dict:
    """Return observed, expected, unit and signed additive baseline terms.

    Every key is required, including measured zeros. Energy channels share
    a single timestamp array and are integrated by the trapezoidal rule.
    """
    if (type(kind) is not str or kind not in _FIELDS or not isinstance(inputs, Mapping)
            or len(inputs) != len(_FIELDS[kind]) or set(inputs) != _FIELDS[kind]):
        raise ValueError("invalid model or missing, extra or mislabelled SI channels")
    try:
        if kind == "energy":
            observed, unit, terms = _energy(inputs)
        else:
            d = {k: _number(v) for k, v in inputs.items()}
            observed, unit, terms = _clock(d) if kind == "clock" else _force(d)
        terms = {k: _number(v) for k, v in terms.items()}
        expected = _number(fsum(terms.values()))
        _number(observed - expected)
        return dict(observed=observed, expected=expected, unit=unit, terms=terms)
    except OverflowError as exc:
        raise ValueError("nonfinite model output") from exc
