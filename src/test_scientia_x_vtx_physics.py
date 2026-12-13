import math

import pytest

from scientia_x._vtx_physics import predict


CLOCK = dict(observed_fraction=0, height_m=0.001, g_m_s2=9.81, speed_m_s=0,
             reference_speed_m_s=0, delta_B_T=0, sensitivity_per_T=0,
             delta_E_V_m=0, sensitivity_per_V_m=0)
FORCE = dict(observed_N=0, power_W=1, reflectance=0, beam_sign=1, dipole_A_m2=0,
             gradient_T_m=0, fluid_density_kg_m3=0, volume_m3=0, g_m_s2=9.81, background_N=0)
ENERGY = dict(time_s=[0, 0.5, 1], input_W=[8, 12, 8], output_W=[7, 9, 7],
              heat_in_W=[1, 1, 1], heat_out_W=[1, 3, 1], stored_J=[20, 20.25, 21])


def test_clock_higher_runs_faster_and_motion_has_opposite_sign():
    clock = predict("clock", CLOCK)
    assert clock["unit"] == "1"
    assert clock["expected"] == pytest.approx(1.0915e-19, rel=0.001, abs=0)
    faster = predict("clock", dict(CLOCK, speed_m_s=10, reference_speed_m_s=6))
    assert faster["terms"]["motion"] == pytest.approx(-32/299792458**2, abs=0)
    swapped = predict("clock", dict(CLOCK, height_m=-0.001, speed_m_s=6, reference_speed_m_s=10))
    assert swapped["expected"] == -faster["expected"] > 0


def test_clock_field_control_needs_both_local_sensitivities():
    data = dict(CLOCK, observed_fraction=1e-14, height_m=0, delta_B_T=3e-6,
                sensitivity_per_T=1e-8, delta_E_V_m=-2, sensitivity_per_V_m=1e-14)
    measured = predict("clock", data)
    assert measured["terms"]["magnetic"] == pytest.approx(3e-14, abs=0)
    assert measured["terms"]["electric"] == -2e-14
    assert measured["observed"] == pytest.approx(measured["expected"], rel=1e-14, abs=0)
    assert predict("clock", dict(data, sensitivity_per_T=0))["expected"] < 0


def test_force_absorption_reflection_and_direction():
    absorbed = predict("force", FORCE)
    assert absorbed["unit"] == "N"
    assert absorbed["expected"] == pytest.approx(3.33564095e-9, rel=1e-9, abs=0)
    reflected = predict("force", dict(FORCE, reflectance=1, beam_sign=-1))
    assert reflected["expected"] == -2*absorbed["expected"]


def test_force_background_is_independent_of_dipole_reversal():
    data = dict(FORCE, power_W=0, dipole_A_m2=-2, gradient_T_m=0.25,
                fluid_density_kg_m3=1000, volume_m3=0.001, background_N=-9, observed_N=0.31)
    row = predict("force", data)
    assert row["terms"] == dict(radiation=0, magnetic=-0.5, buoyancy=9.81, background=-9)
    assert row["observed"] == pytest.approx(row["expected"])
    reversed_force = predict("force", dict(data, dipole_A_m2=2))
    assert reversed_force["expected"] - row["expected"] == pytest.approx(1)


def test_energy_integrates_synchronized_directional_flows_and_storage():
    row = predict("energy", ENERGY)
    assert row["unit"] == "J"
    assert row["expected"] == row["observed"] == 8
    assert row["terms"] == dict(input=10, heat_in=1, heat_out=-2, storage=-1)
    assert predict("energy", dict(ENERGY, heat_out_W=[0]*3))["expected"] == 10
    discharge = predict("energy", dict(ENERGY, stored_J=[3, 2, 1]))
    assert discharge["expected"] == 11
    shifted = predict("energy", dict(ENERGY, time_s=[0.1, 0.6, 1.1]))
    assert shifted["expected"] == pytest.approx(8)


@pytest.mark.parametrize("kind,data", [("clock", CLOCK), ("force", FORCE), ("energy", ENERGY)])
def test_inputs_are_explicit_and_no_defaults_hide_missing_measurements(kind, data):
    row = predict(kind, data)
    assert all(type(v) is float and math.isfinite(v)
               for v in (row["observed"], row["expected"], *row["terms"].values()))
    assert math.fsum(row["terms"].values()) == row["expected"]
    for field in data:
        missing = dict(data)
        del missing[field]
        with pytest.raises(ValueError):
            predict(kind, missing)
        missing[field + "_wrong_units"] = data[field]
        with pytest.raises(ValueError):
            predict(kind, missing)


@pytest.mark.parametrize("changes", [
    dict(time_s=[1, 1, 2]), dict(time_s=[1, 0, -1]), dict(time_s=[0, 1, 2.01]),
    dict(input_W=[1, 1]), dict(heat_in_W=None), dict(output_W=[-1, 0, 1]),
    dict(stored_J=[1, math.nan, 2]), dict(heat_out_W=[1, True, 2]),
    dict(time_s=[0]*4097), dict(time_s=[0, 1e308, 1.5e308]),
    dict(output_W=[math.inf]*3), dict(stored_J=[1e308, 0, -1e308]),
])
def test_energy_rejects_bad_timebases_and_invalid_channels(changes):
    with pytest.raises(ValueError):
        predict("energy", dict(ENERGY, **changes))


@pytest.mark.parametrize("kind,data", [
    ("clock", dict(CLOCK, speed_m_s=-1)), ("clock", dict(CLOCK, reference_speed_m_s=3e8)),
    ("clock", dict(CLOCK, height_m=1e16)), ("clock", dict(CLOCK, observed_fraction=True)),
    ("clock", dict(CLOCK, delta_B_T=1e308, sensitivity_per_T=100)),
    ("force", dict(FORCE, power_W=-1)), ("force", dict(FORCE, volume_m3=-0.001)),
    ("force", dict(FORCE, reflectance=1.1)), ("force", dict(FORCE, beam_sign=0)),
    ("force", dict(FORCE, fluid_density_kg_m3=-1)), ("force", dict(FORCE, g_m_s2=-1)),
    ("force", dict(FORCE, background_N=-1e308, observed_N=1e308)),
    ("unknown", FORCE),
])
def test_reject_invalid_geometry_or_numerics(kind, data):
    with pytest.raises(ValueError):
        predict(kind, data)
