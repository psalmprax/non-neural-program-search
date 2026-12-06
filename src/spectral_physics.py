"""Bounded natural-isotope envelope simulation and spectral comparison."""
from __future__ import annotations

from collections import defaultdict
import math
from typing import Any, Mapping, Sequence


def _periodic_table():
    try:
        from rdkit import Chem
    except ImportError as exc:
        raise RuntimeError("isotope envelope simulation requires the chemistry extra (RDKit)") from exc
    return Chem.GetPeriodicTable()


def _normalise_formula(formula):
    if not isinstance(formula, Mapping) or not formula:
        raise ValueError("formula must be a non-empty element/count mapping")
    result = []
    for key, raw_count in formula.items():
        if isinstance(raw_count, bool) or int(raw_count) != raw_count or raw_count < 0:
            raise ValueError("formula atom counts must be non-negative integers")
        count = int(raw_count)
        if count == 0:
            continue
        isotope = None
        if isinstance(key, tuple) and len(key) == 2:
            element, isotope = str(key[0]), int(key[1])
        else:
            token = str(key)
            index = 0
            while index < len(token) and token[index].isdigit():
                index += 1
            if index:
                isotope, element = int(token[:index]), token[index:]
            else:
                element = token
        if not element or (isotope is not None and isotope <= 0):
            raise ValueError(f"invalid isotope/formula key {key!r}")
        result.append((element, isotope, count))
    if not result:
        raise ValueError("formula contains no atoms")
    return result


def _isotopes_for(element, fixed_isotope=None):
    table = _periodic_table()
    atomic_number = int(table.GetAtomicNumber(element))
    if atomic_number <= 0:
        raise ValueError(f"unknown element {element!r}")
    if fixed_isotope is not None:
        mass = float(table.GetMassForIsotope(atomic_number, int(fixed_isotope)))
        if mass <= 0:
            raise ValueError(f"no mass available for isotope {fixed_isotope}{element}")
        return [(mass, 1.0)]
    options = []
    for mass_number in range(max(1, atomic_number), 3 * atomic_number + 12):
        abundance = float(table.GetAbundanceForIsotope(atomic_number, mass_number)) / 100.0
        if abundance > 0:
            options.append((float(table.GetMassForIsotope(atomic_number, mass_number)), abundance))
    if not options:
        options = [(float(table.GetMostCommonIsotopeMass(atomic_number)), 1.0)]
    total = sum(probability for _, probability in options)
    return [(mass, probability / total) for mass, probability in options]


def isotope_envelope(formula: Mapping[Any, Any], *, charge: int = 1,
                     ion_offset_da: float = 1.007276466621, max_peaks: int = 12,
                     min_probability: float = 0.0, mass_bin_width_da: float = 1e-5,
                     max_states: int = 100000) -> dict[str, Any]:
    """Convolve natural abundances with explicit state/mass-bin limits."""
    if isinstance(charge, bool) or int(charge) != charge or int(charge) == 0:
        raise ValueError("charge must be a non-zero integer")
    if isinstance(max_peaks, bool) or int(max_peaks) != max_peaks or max_peaks < 1:
        raise ValueError("max_peaks must be positive")
    if isinstance(max_states, bool) or int(max_states) != max_states or max_states < 1:
        raise ValueError("max_states must be positive")
    if not math.isfinite(min_probability) or min_probability < 0:
        raise ValueError("min_probability must be finite and non-negative")
    if not math.isfinite(mass_bin_width_da) or mass_bin_width_da <= 0:
        raise ValueError("mass_bin_width_da must be positive")
    offset = float(ion_offset_da)
    if not math.isfinite(offset):
        raise ValueError("ion_offset_da must be finite")
    states = {0.0: 1.0}
    complete = True
    pruned = 0.0
    for element, isotope, count in _normalise_formula(formula):
        isotopes = _isotopes_for(element, isotope)
        for _ in range(count):
            updated = defaultdict(float)
            for previous_mass, previous_prob in states.items():
                for mass, abundance in isotopes:
                    binned = round((previous_mass + mass) / mass_bin_width_da) * mass_bin_width_da
                    updated[binned] += previous_prob * abundance
            retained = [(mass, probability) for mass, probability in updated.items()
                        if probability >= min_probability]
            pruned += sum(probability for probability in updated.values()
                          if probability < min_probability)
            if len(retained) > max_states:
                retained.sort(key=lambda pair: pair[1], reverse=True)
                pruned += sum(probability for _, probability in retained[max_states:])
                retained = retained[:max_states]
                complete = False
            if len(retained) != len(updated):
                complete = False
            states = dict(retained)
            if not states:
                raise ValueError("isotope pruning removed every state")
    total = sum(states.values())
    ranked = sorted(
        [{"mz": (mass + offset) / abs(int(charge)),
          "relative_intensity": probability / total, "neutral_mass_da": mass}
         for mass, probability in states.items()],
        key=lambda row: row["relative_intensity"], reverse=True
    )
    reported = ranked[:max_peaks]
    reported_probability = sum(row["relative_intensity"] for row in reported)
    for row in reported:
        row["relative_intensity"] /= reported_probability
    reported.sort(key=lambda row: row["mz"])
    return {
        "formula": {str(key): int(value) for key, value in formula.items()},
        "charge": int(charge), "ion_offset_da": offset, "peaks": reported,
        "complete": complete, "pruned_probability_estimate": min(1.0, pruned),
        "states_retained": len(states), "reported_probability": reported_probability,
        "omitted_reported_probability": max(0.0, 1.0 - reported_probability),
    }


def score_isotope_envelope(theoretical: Mapping[str, Any], observed_peaks: Sequence[Mapping[str, Any]],
                           *, tolerance_ppm: float = 10.0) -> dict[str, Any]:
    if not observed_peaks:
        return {"status": "UNRESOLVED", "reason": "observed isotope envelope is missing"}
    tolerance = float(tolerance_ppm)
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("tolerance_ppm must be positive and finite")
    observed = []
    for row in observed_peaks:
        mz = float(row["mz"])
        intensity = float(row.get("intensity", row.get("relative_intensity", 1.0)))
        if not math.isfinite(mz) or mz <= 0 or not math.isfinite(intensity) or intensity < 0:
            raise ValueError("observed isotope peaks must be valid positive values")
        observed.append((mz, intensity))
    available = set(range(len(observed)))
    predicted, measured, errors = [], [], []
    for theory in theoretical["peaks"]:
        best = None
        for index in available:
            mz, intensity = observed[index]
            error = abs(mz - float(theory["mz"])) / float(theory["mz"]) * 1e6
            if error <= tolerance:
                option = (error, -intensity, index)
                if best is None or option < best:
                    best = option
        predicted.append(float(theory["relative_intensity"]))
        if best is None:
            measured.append(0.0)
        else:
            error, _, index = best
            available.remove(index)
            errors.append(error)
            measured.append(observed[index][1])
    # Unmatched observed peaks are real evidence too; include them with zero
    # predicted intensity instead of silently ignoring them in the cosine.
    for index in sorted(available):
        predicted.append(0.0)
        measured.append(observed[index][1])
    norm_a = math.sqrt(sum(x * x for x in predicted))
    norm_b = math.sqrt(sum(x * x for x in measured))
    cosine = sum(a * b for a, b in zip(predicted, measured)) / (norm_a * norm_b) if norm_a and norm_b else 0.0
    return {
        "status": "VALID" if theoretical.get("complete", False) else "UNRESOLVED",
        "cosine_similarity": float(cosine), "matched_peak_count": len(errors),
        "theoretical_peak_count": len(predicted), "max_matched_ppm_error": max(errors, default=None),
        "tolerance_ppm": tolerance, "theoretical_envelope_complete": bool(theoretical.get("complete", False)),
    }
