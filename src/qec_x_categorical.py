"""Exact categorical circuit-fault model for QEC-X.

The temporal DEM expands depolarizing channels into Pauli alternatives. Those
alternatives are mutually exclusive outcomes of one physical location, not
independent Bernoulli variables. This module convolves location groups: at
each location either no fault occurs or exactly one listed alternative occurs.
Different locations remain independent.

Exactness is relative to the finite event set and probabilities supplied by
qec_x_temporal. Leakage dynamics, coherent errors and calibration are outside
this model.
"""
from __future__ import annotations

from collections import defaultdict
import math
from typing import Mapping

import numpy as np


def exact_categorical_ml_decoder_table(
    dem: Mapping, *, max_states: int = 1 << 22,
    probability_tolerance: float = 1e-10,
) -> dict:
    """Build an exact MAP table with mutually exclusive outcomes per location.

    Events sharing event_group are alternatives at one location. Their
    probabilities must sum to at most one; the residual is the no-fault
    outcome. Independent location groups are XOR-convolved.
    """
    if not isinstance(dem, Mapping) or dem.get("status") != "BUILT":
        return {"status": "UNRESOLVED", "reason": "detector error model is not BUILT"}
    if isinstance(max_states, bool) or not isinstance(max_states, int) or max_states < 1:
        raise ValueError("max_states must be a positive integer")
    if (isinstance(probability_tolerance, bool)
            or not isinstance(probability_tolerance, (int, float))
            or not math.isfinite(probability_tolerance)
            or probability_tolerance < 0):
        raise ValueError("probability_tolerance must be finite and non-negative")

    detector_count = dem.get("detector_count")
    observables = dem.get("observables")
    events = dem.get("fault_events")
    if (isinstance(detector_count, bool) or not isinstance(detector_count, int)
            or detector_count < 0 or not isinstance(observables, list)
            or not isinstance(events, list)):
        raise ValueError("DEM requires detector_count, observables and fault_events")
    observable_count = len(observables)
    state_bits = detector_count + observable_count
    states = 1 << state_bits
    if states > max_states:
        return {"status": "UNRESOLVED", "required_states": states,
                "reason": "exact categorical table needs more states than max_states"}

    groups = defaultdict(list)
    for index, event in enumerate(events):
        if not isinstance(event, Mapping):
            raise ValueError(f"fault_events[{index}] must be a mapping")
        group = event.get("event_group")
        if not isinstance(group, str) or not group:
            raise ValueError(f"fault_events[{index}] lacks a non-empty event_group")
        probability = event.get("probability")
        if (isinstance(probability, bool) or not isinstance(probability, (int, float))
                or not math.isfinite(probability) or not 0 <= probability <= 1):
            raise ValueError(f"fault_events[{index}].probability must be in [0,1]")
        detector_mask = event.get("detector_signature_mask")
        observable_mask = event.get("observable_mask")
        if (isinstance(detector_mask, bool) or not isinstance(detector_mask, int)
                or detector_mask < 0 or detector_mask >> detector_count):
            raise ValueError(f"fault_events[{index}] has invalid detector_signature_mask")
        if (isinstance(observable_mask, bool) or not isinstance(observable_mask, int)
                or observable_mask < 0 or observable_mask >> observable_count):
            raise ValueError(f"fault_events[{index}] has invalid observable_mask")
        signature = detector_mask | (observable_mask << detector_count)
        groups[group].append((signature, float(probability)))

    categorical_groups = []
    for group_name in sorted(groups):
        outcomes = defaultdict(float)
        for signature, probability in groups[group_name]:
            outcomes[signature] += probability
        total = math.fsum(outcomes.values())
        if total > 1.0 + probability_tolerance:
            raise ValueError(
                f"mutually exclusive probabilities in {group_name!r} sum to {total:.17g} > 1"
            )
        if total > 1.0:
            # Absorb floating-point roundoff only; do not silently renormalize.
            scale = 1.0 / total
            outcomes = {key: value * scale for key, value in outcomes.items()}
            total = 1.0
        categorical_groups.append((group_name, 1.0 - total, tuple(sorted(outcomes.items()))))

    distribution = np.zeros(states, dtype=np.float64)
    distribution[0] = 1.0
    indices = np.arange(states, dtype=np.int64)
    for _name, no_fault_probability, outcomes in categorical_groups:
        updated = no_fault_probability * distribution
        for signature, probability in outcomes:
            if probability:
                updated = updated + probability * distribution[indices ^ signature]
        distribution = updated

    table = distribution.reshape(1 << observable_count, 1 << detector_count)
    best = table.argmax(axis=0)
    success_probability = float(table.max(axis=0).sum())
    normalization = float(distribution.sum())
    return {
        "status": "BUILT",
        "method": "exact categorical maximum likelihood over mutually exclusive location outcomes",
        "fault_model": "independent locations; one categorical outcome or no fault per location",
        "detectors": detector_count,
        "observables": observable_count,
        "states": states,
        "location_groups": len(categorical_groups),
        "event_alternatives": len(events),
        "observable_for_detector_record": best.tolist(),
        "logical_failure_probability": min(1.0, max(0.0, 1.0 - success_probability)),
        "probability_of_no_detection": float(table[:, 0].sum()),
        "normalization": normalization,
        "normalization_error": abs(normalization - 1.0),
        "group_probability_sums": {
            name: math.fsum(probability for _signature, probability in outcomes)
            for name, _no_fault, outcomes in categorical_groups
        },
        "limitations": [
            "exact only for the finite fault events and probabilities supplied by the DEM",
            "different circuit locations are assumed independent",
            "leakage and coherent non-Pauli faults are not represented",
            "ideal final stabilizer readout remains an extraction-model assumption",
        ],
    }
