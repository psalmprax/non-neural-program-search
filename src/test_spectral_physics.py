import pytest
from spectral_physics import isotope_envelope, score_isotope_envelope


def test_natural_chlorine_produces_m_plus_two_envelope():
    result=isotope_envelope({"C":2,"H":5,"Cl":1},charge=1,max_peaks=8)
    assert result["complete"] is True and len(result["peaks"])>=2
    strongest=max(result["peaks"],key=lambda row:row["relative_intensity"])
    second=max((row for row in result["peaks"] if row["mz"]>strongest["mz"]+1.0),
               key=lambda row:row["relative_intensity"])
    assert second["mz"]-strongest["mz"]==pytest.approx(1.997,abs=0.02)
    assert second["relative_intensity"]/strongest["relative_intensity"]==pytest.approx(0.32,rel=0.15)


def test_isotope_envelope_similarity_uses_one_to_one_matching():
    theory=isotope_envelope({"C":6,"H":12,"O":6},charge=1,max_peaks=6)
    observed=[{"mz":row["mz"],"intensity":row["relative_intensity"]*1000} for row in theory["peaks"]]
    result=score_isotope_envelope(theory,observed,tolerance_ppm=0.01)
    assert result["status"]=="VALID"
    assert result["cosine_similarity"]==pytest.approx(1.0)


def test_isotope_envelope_state_cap_reports_incompleteness():
    result=isotope_envelope({"C":100,"H":200,"S":5},max_peaks=5,max_states=5)
    assert result["complete"] is False
    assert result["pruned_probability_estimate"]>=0


def test_fixed_isotopes_produce_single_mass():
    result=isotope_envelope({("C",13):1,("H",1):4})
    assert result["complete"] is True and len(result["peaks"])==1



def test_spurious_intense_isotope_peak_reduces_similarity():
    theory=isotope_envelope({"C":6,"H":12,"O":6},charge=1,max_peaks=6)
    observed=[{"mz":row["mz"],"intensity":row["relative_intensity"]*1000} for row in theory["peaks"]]
    observed.append({"mz":999.0,"intensity":5000.0})
    result=score_isotope_envelope(theory,observed,tolerance_ppm=0.01)
    assert result["cosine_similarity"] < 1.0
