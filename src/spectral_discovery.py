"""Spectrum-first exact-mass fragment and neutral-loss hypothesis discovery.

The proposer assigns precursor-bounded elemental formulas to observed MS/MS
peaks and derives neutral-loss formulas. Independent spectra validate the
assignments. It does not infer a unique bond graph or a complete fragmentation
pathway from mass values alone.
"""
from __future__ import annotations

from hashlib import sha256
from itertools import product
import math
import time
from typing import Any, Mapping

from molecular_discovery import _ATOMIC_MASS, _PROTON_MASS
from scientific_search import Adjudication, ScientificBudget, ScientificCandidate, StageEvidence


def _precursor_formula(raw):
    if not isinstance(raw, Mapping) or not raw:
        raise ValueError("precursor_formula must be a non-empty element-count mapping")
    formula = {}
    for element, count in raw.items():
        element = str(element)
        if element not in _ATOMIC_MASS:
            raise ValueError(f"unsupported precursor element {element!r}")
        if isinstance(count, bool) or int(count) != count or count < 0:
            raise ValueError("precursor atom counts must be non-negative integers")
        if count:
            formula[element] = int(count)
    if not formula:
        raise ValueError("precursor formula cannot be empty")
    return formula


def _formula_mass(formula):
    return sum(_ATOMIC_MASS[element] * count for element, count in formula.items())


def _spectrum_metadata(spectrum):
    if not isinstance(spectrum, Mapping) or "peaks" not in spectrum:
        raise ValueError("spectrum must contain peaks")
    charge = spectrum.get("charge", 1)
    if isinstance(charge, bool) or int(charge) != charge or int(charge) == 0:
        raise ValueError("spectrum charge must be a non-zero integer")
    charge = abs(int(charge))
    offset = float(spectrum.get("ion_offset_da", _PROTON_MASS))
    tolerance = float(spectrum.get("tolerance_ppm", 10.0))
    if not math.isfinite(offset) or not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("spectrum ion offset/tolerance is invalid")
    peaks = []
    for index, peak in enumerate(spectrum["peaks"]):
        mz = float(peak["mz"])
        intensity = float(peak.get("intensity", 1.0))
        if not math.isfinite(mz) or mz <= 0 or not math.isfinite(intensity) or intensity < 0:
            raise ValueError("spectrum peaks require positive finite m/z and non-negative intensity")
        peaks.append({"index": index, "mz": mz, "intensity": intensity})
    if not peaks:
        raise ValueError("spectrum has no peaks")
    return peaks, charge, offset, tolerance


def _fragment_formula_options(peak_mz, precursor, charge, offset, tolerance_ppm, max_states):
    target_mass = peak_mz * charge - offset
    if target_mass <= 0:
        return []
    tolerance_da = target_mass * tolerance_ppm / 1e6
    elements = sorted(precursor)
    masses = {element: _ATOMIC_MASS[element] for element in elements}
    options = []
    current = {}
    states = 0
    complete = True

    def visit(position, mass):
        nonlocal states, complete
        if states >= max_states:
            complete = False
            return
        states += 1
        if mass > target_mass + tolerance_da:
            return
        if position == len(elements):
            if not current:
                return
            # A fragment must be a strict sub-formula: it has a non-empty neutral loss.
            if current == precursor:
                return
            error = abs(mass - target_mass)
            if error <= tolerance_da:
                loss = {element: precursor[element] - current.get(element, 0)
                        for element in precursor}
                options.append({
                    "formula": dict(current),
                    "neutral_loss_formula": {element: count for element, count in loss.items() if count},
                    "theoretical_mz": (mass + offset) / charge,
                    "ppm_error": error / max(target_mass, 1e-12) * 1e6,
                })
            return
        element = elements[position]
        for count in range(precursor[element] + 1):
            if not complete:
                break
            if count:
                current[element] = count
            else:
                current.pop(element, None)
            visit(position + 1, mass + count * masses[element])
        current.pop(element, None)

    visit(0, 0.0)
    options.sort(key=lambda row: (row["ppm_error"], tuple(sorted(row["formula"].items()))))
    return options, states, complete


def _formula_is_subformula(fragment, precursor):
    return bool(fragment) and fragment != precursor and all(
        0 <= int(count) <= int(precursor.get(element, 0))
        for element, count in fragment.items()
    ) and all(int(precursor[element]) - int(fragment.get(element, 0)) >= 0
              for element in precursor)


def _independent_formula_mass(formula):
    # A separate loop keeps the referee's evaluation path independent of the
    # proposer's recursive mass accumulation.
    total = 0.0
    for element, count in formula.items():
        if element not in _ATOMIC_MASS or isinstance(count, bool) or int(count) != count or count < 0:
            raise ValueError("candidate fragment formula is malformed")
        total += float(_ATOMIC_MASS[element]) * int(count)
    return total


def _score_spectrum(payload, spectrum):
    peaks, charge, offset, tolerance = _spectrum_metadata(spectrum)
    matched, errors, used = 0, [], set()
    for assignment in payload["assignments"]:
        formula = assignment["fragment_formula"]
        if not _formula_is_subformula(formula, payload["precursor_formula"]):
            raise ValueError("fragment formula violates precursor atom inventory")
        target = (_independent_formula_mass(formula) + offset) / charge
        choices = []
        for peak in peaks:
            if peak["index"] in used:
                continue
            ppm = abs(peak["mz"] - target) / max(target, 1e-12) * 1e6
            if ppm <= tolerance:
                choices.append((ppm, -peak["intensity"], peak["index"]))
        if choices:
            ppm, _, index = min(choices)
            matched += 1
            errors.append(ppm)
            used.add(index)
    expected = len(payload["assignments"])
    return {
        "assigned_fragment_count": expected,
        "matched_fragment_count": matched,
        "matched_peak_recall": matched / expected if expected else 0.0,
        "max_matched_ppm_error": max(errors, default=None),
        "tolerance_ppm": tolerance,
        "charge": charge,
        "ion_offset_da": offset,
    }


class SpectralFormulaDiscoveryAdapter:
    """Discover precursor-bounded fragment and neutral-loss formulas from MS/MS.

    Required keys: precursor_formula, spectrum_train, spectrum_adjudication,
    spectra_stability, spectra_forward and spectra_replication. A spectrum
    contains peaks [{mz, intensity}], charge, ion_offset_da and tolerance_ppm.
    """

    domain_id = "spectrum-first-fragment-formula-discovery"
    uniqueness_supported = False

    def __init__(self, *, max_peaks=8, max_formula_assignments=2000,
                 max_formula_states=250000, max_precursor_atoms=128,
                 min_peak_recall=0.8):
        if isinstance(max_peaks, bool) or int(max_peaks) != max_peaks or max_peaks < 1:
            raise ValueError("max_peaks must be a positive integer")
        if isinstance(max_formula_assignments, bool) or int(max_formula_assignments) != max_formula_assignments or max_formula_assignments < 1:
            raise ValueError("max_formula_assignments must be a positive integer")
        if isinstance(max_formula_states, bool) or int(max_formula_states) != max_formula_states or max_formula_states < 1:
            raise ValueError("max_formula_states must be a positive integer")
        if isinstance(max_precursor_atoms, bool) or int(max_precursor_atoms) != max_precursor_atoms or max_precursor_atoms < 1:
            raise ValueError("max_precursor_atoms must be a positive integer")
        if not 0 < min_peak_recall <= 1:
            raise ValueError("min_peak_recall must be in (0, 1]")
        self.max_peaks = int(max_peaks)
        self.max_formula_assignments = int(max_formula_assignments)
        self.max_formula_states = int(max_formula_states)
        self.max_precursor_atoms = int(max_precursor_atoms)
        self.min_peak_recall = float(min_peak_recall)
        self.last_search_summary = {"complete": False, "evaluated_assignments": 0}

    def propose(self, problem: Mapping[str, Any], budget: ScientificBudget):
        precursor = _precursor_formula(problem["precursor_formula"])
        precursor_atoms = sum(precursor.values())
        if precursor_atoms > self.max_precursor_atoms:
            raise ValueError("precursor atom count exceeds max_precursor_atoms")
        peaks, charge, offset, tolerance = _spectrum_metadata(problem["spectrum_train"])
        selected = sorted(peaks, key=lambda row: (-row["intensity"], row["index"]))[:self.max_peaks]
        selected.sort(key=lambda row: row["index"])
        options_by_peak = []
        unassigned = []
        formula_states = 0
        formula_enumeration_complete = True
        per_peak_states = []
        for peak in selected:
            remaining_states = max(1, self.max_formula_states - formula_states)
            options, states, complete = _fragment_formula_options(
                peak["mz"], precursor, charge, offset, tolerance, remaining_states
            )
            formula_states += states
            formula_enumeration_complete &= complete
            per_peak_states.append(states)
            if options:
                options_by_peak.append((peak, options))
            else:
                unassigned.append(peak["index"])
            if formula_states >= self.max_formula_states:
                formula_enumeration_complete = False
                break
        if not options_by_peak:
            self.last_search_summary = {
                "complete": formula_enumeration_complete,
                "selected_peak_count": len(selected),
                "assignable_peak_count": 0, "total_formula_assignments": 0,
                "evaluated_assignments": 0,
                "formula_states_examined": formula_states,
                "formula_enumeration_complete": formula_enumeration_complete,
                "max_formula_states": self.max_formula_states,
            }
            return
        total = math.prod(len(options) for _, options in options_by_peak)
        cap = min(self.max_formula_assignments, budget.max_candidates)
        self.last_search_summary = {
            "complete": False, "selected_peak_count": len(selected),
            "assignable_peak_count": len(options_by_peak),
            "unassigned_peak_indices": unassigned,
            "formula_options_per_peak": [len(options) for _, options in options_by_peak],
            "total_formula_assignments": total, "evaluated_assignments": 0,
            "formula_states_examined": formula_states,
            "formula_enumeration_complete": formula_enumeration_complete,
            "per_peak_formula_states": per_peak_states,
            "max_formula_states": self.max_formula_states,
        }
        started = time.monotonic()
        for choice in product(*(options for _, options in options_by_peak)):
            if (self.last_search_summary["evaluated_assignments"] >= cap
                    or time.monotonic() - started >= budget.time_limit_seconds):
                return
            self.last_search_summary["evaluated_assignments"] += 1
            assignments = []
            for (peak, _), option in zip(options_by_peak, choice):
                assignments.append({
                    "training_peak_index": peak["index"],
                    "training_mz": peak["mz"],
                    "fragment_formula": option["formula"],
                    "neutral_loss_formula": option["neutral_loss_formula"],
                    "training_theoretical_mz": option["theoretical_mz"],
                    "training_ppm_error": option["ppm_error"],
                })
            payload = {
                "precursor_formula": precursor,
                "assignments": assignments,
                "charge": charge, "ion_offset_da": offset,
                "training_tolerance_ppm": tolerance,
                "unassigned_training_peak_indices": unassigned,
                "interpretation": "independent fragment-formula and neutral-loss hypotheses; no bond graph implied",
            }
            identity = sha256(repr([
                tuple(sorted(row["fragment_formula"].items())) for row in assignments
            ]).encode()).hexdigest()[:16]
            yield ScientificCandidate(
                candidate_id=f"msms-formula-{identity}", payload=payload,
                proposer="precursor-bounded-exact-mass-formula-enumeration",
                resource_usage={
                    "assigned_peaks": len(assignments),
                    "formula_options": sum(len(options) for _, options in options_by_peak),
                    "memory_bytes": int(256 + 160 * len(assignments)),
                },
                metadata={"assignments": len(assignments), "precursor_formula": precursor},
            )
        self.last_search_summary["complete"] = (
            formula_enumeration_complete
            and self.last_search_summary["evaluated_assignments"] == total
        )

    def adjudicate(self, problem, candidate, budget):
        try:
            precursor = _precursor_formula(problem["precursor_formula"])
            if precursor != candidate.payload["precursor_formula"]:
                return Adjudication("INVALID", "precursor-formula-inventory-check",
                                    "candidate precursor atom inventory differs from the declared precursor")
            for row in candidate.payload["assignments"]:
                fragment = row["fragment_formula"]
                loss = row["neutral_loss_formula"]
                if not _formula_is_subformula(fragment, precursor):
                    return Adjudication("INVALID", "independent-fragment-formula-referee",
                                        "fragment formula exceeds precursor atom inventory")
                expected_loss = {element: count - fragment.get(element, 0)
                                 for element, count in precursor.items()
                                 if count - fragment.get(element, 0)}
                if loss != expected_loss:
                    return Adjudication("INVALID", "independent-neutral-loss-referee",
                                        "neutral-loss formula does not balance the precursor inventory")
            score = _score_spectrum(candidate.payload, problem["spectrum_adjudication"])
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            return Adjudication("UNRESOLVED", "independent-exact-mass-spectrum-referee",
                                f"spectral or formula evidence unavailable: {exc}")
        threshold = float(problem.get("min_peak_recall", self.min_peak_recall))
        passed = score["matched_peak_recall"] >= threshold
        return Adjudication(
            "VALID" if passed else "INVALID",
            "independent-exact-mass-formula-and-neutral-loss-balance",
            "fragment formulas and neutral losses satisfy precursor balance and match the adjudication spectrum"
            if passed else "adjudication spectrum does not support enough proposed fragment formulas",
            {**score, "minimum_peak_recall": threshold},
        )

    def _stage(self, problem, candidate, stage, key):
        spectra = problem.get(key) or []
        if not spectra:
            return StageEvidence(stage, "unresolved", "independent-msms-holdout-referee",
                                 f"{key} is missing")
        try:
            scores = [_score_spectrum(candidate.payload, spectrum) for spectrum in spectra]
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            return StageEvidence(stage, "unresolved", "independent-msms-holdout-referee",
                                 f"independent spectral evidence unavailable: {exc}")
        recalls = [score["matched_peak_recall"] for score in scores]
        threshold = float(problem.get("min_peak_recall", self.min_peak_recall))
        passed = min(recalls) >= threshold
        return StageEvidence(
            stage, "passed" if passed else "failed",
            "frozen exact-mass fragment assignments on independent spectra",
            "all independent spectra support the assigned fragment formulas"
            if passed else "one or more independent spectra fail fragment recall",
            {"spectrum_count": len(scores), "peak_recalls": recalls,
             "minimum_peak_recall": min(recalls), "threshold": threshold},
        )

    def stability(self, problem, candidate, budget):
        return self._stage(problem, candidate, "stability", "spectra_stability")

    def forward_test(self, problem, candidate, budget):
        return self._stage(problem, candidate, "forward_test", "spectra_forward")

    def replicate(self, problem, candidate, budget):
        return self._stage(problem, candidate, "replication", "spectra_replication")
