"""Element-balanced mass-action reaction-network discovery.

The proposer selects from an explicit reaction-channel hypothesis library and
fits non-negative rate constants. The referee independently evaluates mass-
action rates, elemental conservation, positivity, frozen concentration-time
rollouts, and replication. Reaction topology is not invented from raw spectra.
"""
from __future__ import annotations

from hashlib import sha256
from itertools import combinations
import math
import time
from typing import Any, Mapping

import numpy as np

from scientific_search import (Adjudication, ScientificBudget, ScientificCandidate, StageEvidence,
                               normalised_rmse, pooled_spread, term_support_on_splits)


def _dataset(problem: Mapping[str, Any], prefix: str):
    c_key, dc_key = f"c_{prefix}", f"dc_{prefix}"
    if c_key not in problem or dc_key not in problem:
        raise KeyError(f"reaction-network problem requires {c_key} and {dc_key}")
    concentrations = np.asarray(problem[c_key], dtype=float)
    derivatives = np.asarray(problem[dc_key], dtype=float)
    if concentrations.ndim != 2 or derivatives.shape != concentrations.shape or len(concentrations) == 0:
        raise ValueError(f"{prefix} concentrations and derivatives must be matching non-empty 2-D arrays")
    if not np.isfinite(concentrations).all() or not np.isfinite(derivatives).all():
        raise ValueError(f"{prefix} data must be finite")
    if np.min(concentrations) < 0:
        raise ValueError(f"{prefix} concentrations must be non-negative")
    return concentrations, derivatives


def _normalise_reaction(raw, species_names):
    if not isinstance(raw, Mapping) or "reactants" not in raw or "products" not in raw:
        raise ValueError("each reaction requires reactants and products mappings")
    index = {name: i for i, name in enumerate(species_names)}
    reactants = [0] * len(species_names)
    products = [0] * len(species_names)
    for key, value in raw["reactants"].items():
        if key not in index or isinstance(value, bool) or int(value) != value or value < 0:
            raise ValueError("reactant species/order is invalid")
        reactants[index[key]] = int(value)
    for key, value in raw["products"].items():
        if key not in index or isinstance(value, bool) or int(value) != value or value < 0:
            raise ValueError("product species/coefficient is invalid")
        products[index[key]] = int(value)
    if not any(reactants) or reactants == products:
        raise ValueError("a reaction must consume at least one species and change stoichiometry")
    return {"reactants": reactants, "products": products,
            "stoichiometry": [p-r for r, p in zip(reactants, products)]}


def _reaction_basis(concentrations, reactions):
    columns = []
    for reaction in reactions:
        column = np.ones(len(concentrations), dtype=float)
        for species_index, order in enumerate(reaction["reactants"]):
            if order:
                column *= concentrations[:, species_index] ** order
        columns.append(column)
    return np.column_stack(columns) if columns else np.empty((len(concentrations), 0))


def _fit_nonnegative(design, target):
    """Deterministic cyclic coordinate-descent NNLS, requiring identifiable channels."""
    if design.ndim != 2 or design.shape[1] == 0 or len(target) < design.shape[1]:
        return None
    if np.linalg.matrix_rank(design) < design.shape[1]:
        return None
    coefficients = np.zeros(design.shape[1], dtype=float)
    norms = np.sum(design * design, axis=0)
    if np.any(norms <= 1e-20):
        return None
    for _ in range(5000):
        largest_change = 0.0
        for column in range(design.shape[1]):
            residual = target - design @ coefficients + design[:, column] * coefficients[column]
            updated = max(0.0, float(np.dot(design[:, column], residual) / norms[column]))
            largest_change = max(largest_change, abs(updated - coefficients[column]))
            coefficients[column] = updated
        if largest_change <= 1e-12 * max(1.0, float(np.max(np.abs(coefficients)))):
            break
    residual_norm = float(np.linalg.norm(design @ coefficients - target))
    if not np.isfinite(coefficients).all() or not math.isfinite(residual_norm):
        return None
    return coefficients


def _reaction_design(concentrations, derivatives, reactions):
    rates = _reaction_basis(concentrations, reactions)
    rows = []
    targets = []
    for species in range(concentrations.shape[1]):
        stoich = np.asarray([reaction["stoichiometry"][species] for reaction in reactions], dtype=float)
        rows.append(rates * stoich[None, :])
        targets.append(derivatives[:, species])
    return np.vstack(rows), np.concatenate(targets)


def _predict_independently(concentrations, payload):
    """Direct mass-action evaluation; does not reuse the fitting rate matrix."""
    result = np.zeros_like(concentrations, dtype=float)
    for row, state in enumerate(concentrations):
        for reaction, rate_constant in zip(payload["reactions"], payload["rate_constants"]):
            rate = float(rate_constant)
            for species, order in enumerate(reaction["reactants"]):
                if order:
                    rate *= float(state[species]) ** int(order)
            for species, coefficient in enumerate(reaction["stoichiometry"]):
                result[row, species] += rate * int(coefficient)
    return result


def _normalised_rmse(actual, predicted):
    # Error relative to the spread of the observations, not to their magnitude.
    return normalised_rmse(actual, predicted)


def _normalised_element_imbalance(elements, derivatives):
    """How far the observed derivatives are from conserving each element.

    For each element: the root-mean-square, over the samples, of the rate of
    change of that element's total, divided by the length of the element's row
    (independent measurement noise of size s in every derivative then gives s)
    and by the pooled spread of the derivatives, which is the denominator the
    residual uses. The largest element is returned, so the number reads on the
    same scale as the normalised residual.
    """
    rates = derivatives @ elements.T
    lengths = np.linalg.norm(elements, axis=1)
    per_element = np.sqrt(np.mean(np.square(rates), axis=0)) / np.where(lengths > 0, lengths, 1.0)
    return float(np.max(per_element)) / pooled_spread(derivatives)


def _reaction_text(reaction, names):
    def side(counts):
        parts = [("" if int(count) == 1 else f"{int(count)} ") + str(names[index])
                 for index, count in enumerate(counts) if count]
        return " + ".join(parts) or "nothing"
    return f"{side(reaction['reactants'])} -> {side(reaction['products'])}"


def _rhs(state, payload):
    return _predict_independently(np.asarray(state, dtype=float)[None, :], payload)[0]


def _rk4_nonnegative(payload, initial, times, tolerance):
    state = np.asarray(initial, dtype=float).copy()
    if np.min(state) < -tolerance:
        raise ValueError("initial concentration is negative")
    states = [state.copy()]
    for left, right in zip(times[:-1], times[1:]):
        step = float(right - left)
        if step <= 0:
            raise ValueError("trajectory times must be strictly increasing")
        k1 = _rhs(state, payload)
        s2 = state + 0.5 * step * k1
        s3 = state + 0.5 * step * _rhs(s2, payload)
        s4 = state + step * _rhs(s3, payload)
        if min(float(np.min(s2)), float(np.min(s3)), float(np.min(s4))) < -tolerance:
            raise ValueError("mass-action integration left the non-negative concentration domain")
        state = state + (step / 6.0) * (k1 + 2*_rhs(s2, payload) + 2*_rhs(s3, payload) + _rhs(s4, payload))
        if not np.isfinite(state).all() or np.min(state) < -tolerance:
            raise ValueError("mass-action trajectory became non-finite or negative")
        states.append(state.copy())
    return np.asarray(states)


class MassActionReactionNetworkAdapter:
    """Discover a sparse, element-balanced elementary reaction network.

    Required problem keys: species_names, element_matrix (elements x species),
    reaction_candidates=[{reactants: {species: order}, products: {...}}, ...],
    c_train/dc_train, c_adjudication/dc_adjudication,
    stability_splits=[{c, dc}, ...], and forward/replication trajectory lists.
    A trajectory is {t, c0, concentrations}. Candidate reaction topology comes
    from the explicit input library; the adapter searches combinations of it.

    Two rules changed on 7 December 2026 (docs/check_6bbdc0d.md, second round):

    * The measured derivatives are no longer required to conserve the elements
      to ``conservation_tolerance`` (1e-9 by default), which no measured data
      set does. They are compared with ``max_normalized_element_imbalance``
      instead, on the scale of the residual; left unset, the limit is the
      residual tolerance in force. ``conservation_tolerance`` now governs only
      what is exact by construction: the balance of each reaction, the
      element totals along the model's own trajectories, and how far below
      zero a concentration may be.
    * Every reaction must earn its place. With the reaction left out and the
      other rates refitted on the training split, the predicted derivatives
      must get worse by more than ``min_term_rmse_gain`` for at least one
      species, and must not get better for all species together; this is
      required on the adjudication split and on every stability split
      (``scientific_search.term_support``).
    """

    domain_id = "chemical-mass-action-network-discovery"
    uniqueness_supported = False

    def __init__(self, *, max_reactions=4, max_normalized_rmse=0.03,
                 max_rate_relative_drift=0.5, conservation_tolerance=1e-9,
                 max_normalized_element_imbalance=None, min_term_rmse_gain=0.05):
        if isinstance(max_reactions, bool) or int(max_reactions) != max_reactions or max_reactions < 1:
            raise ValueError("max_reactions must be a positive integer")
        if max_normalized_rmse <= 0 or max_rate_relative_drift < 0 or conservation_tolerance <= 0:
            raise ValueError("validation tolerances must be positive/non-negative")
        if max_normalized_element_imbalance is not None and not (
                math.isfinite(max_normalized_element_imbalance) and max_normalized_element_imbalance >= 0):
            raise ValueError("max_normalized_element_imbalance must be a finite non-negative number")
        if not (math.isfinite(min_term_rmse_gain) and min_term_rmse_gain >= 0):
            raise ValueError("min_term_rmse_gain must be a finite non-negative number")
        self.max_normalized_element_imbalance = (
            None if max_normalized_element_imbalance is None else float(max_normalized_element_imbalance))
        self.min_term_rmse_gain = float(min_term_rmse_gain)
        self.max_reactions = int(max_reactions)
        self.max_normalized_rmse = float(max_normalized_rmse)
        self.max_rate_relative_drift = float(max_rate_relative_drift)
        self.conservation_tolerance = float(conservation_tolerance)
        self.last_search_summary = {"complete": False, "evaluated_subsets": 0}

    def _chemistry(self, problem):
        names = tuple(problem["species_names"])
        if not names or len(set(names)) != len(names) or any(not str(x).strip() for x in names):
            raise ValueError("species_names must be distinct non-empty names")
        elements = np.asarray(problem["element_matrix"], dtype=float)
        if elements.ndim != 2 or elements.shape[1] != len(names) or elements.shape[0] < 1:
            raise ValueError("element_matrix must have one column per species")
        if not np.isfinite(elements).all() or np.min(elements) < 0:
            raise ValueError("element_matrix must contain finite non-negative atom counts")
        tolerance = float(problem.get("conservation_tolerance", self.conservation_tolerance))
        valid, rejected = [], 0
        seen = set()
        for raw in problem["reaction_candidates"]:
            reaction = _normalise_reaction(raw, names)
            identity = (tuple(reaction["reactants"]), tuple(reaction["products"]))
            if identity in seen:
                continue
            seen.add(identity)
            imbalance = elements @ np.asarray(reaction["stoichiometry"], dtype=float)
            if float(np.max(np.abs(imbalance))) > tolerance:
                rejected += 1
                continue
            valid.append(reaction)
        return names, elements, valid, rejected

    def propose(self, problem: Mapping[str, Any], budget: ScientificBudget):
        c, dc = _dataset(problem, "train")
        names, elements, reactions, rejected = self._chemistry(problem)
        if c.shape[1] != len(names):
            raise ValueError("training concentration width does not match species_names")
        max_size = min(self.max_reactions, len(reactions))
        total = sum(math.comb(len(reactions), size) for size in range(1, max_size + 1))
        self.last_search_summary = {
            "complete": False, "candidate_reaction_count": len(reactions),
            "rejected_unbalanced_reactions": rejected, "total_subsets": total,
            "evaluated_subsets": 0,
        }
        started = time.monotonic()
        emitted = 0
        for size in range(1, max_size + 1):
            for selected in combinations(reactions, size):
                if emitted >= budget.max_candidates or time.monotonic() - started >= budget.time_limit_seconds:
                    return
                self.last_search_summary["evaluated_subsets"] += 1
                design, target = _reaction_design(c, dc, selected)
                rates = _fit_nonnegative(design, target)
                if rates is None or np.any(rates <= 1e-12):
                    continue
                payload = {"species_names": list(names), "reactions": list(selected),
                           "rate_constants": rates.tolist()}
                identity = sha256(repr((selected, np.round(rates, 10).tolist())).encode()).hexdigest()[:16]
                yield ScientificCandidate(
                    candidate_id=f"mass-action-{identity}", payload=payload,
                    proposer="element-balanced-reaction-subset-search",
                    resource_usage={"reaction_count": size, "species_count": len(names),
                                    "memory_bytes": int(c.nbytes + dc.nbytes + design.nbytes)},
                    metadata={"reaction_count": size, "species_count": len(names)},
                )
                emitted += 1
        self.last_search_summary["complete"] = self.last_search_summary["evaluated_subsets"] == total

    def _validate_conservation(self, problem, payload):
        names, elements, _, _ = self._chemistry(problem)
        if list(names) != list(payload["species_names"]):
            return False, float("inf")
        maximum = 0.0
        for reaction in payload["reactions"]:
            imbalance = elements @ np.asarray(reaction["stoichiometry"], dtype=float)
            maximum = max(maximum, float(np.max(np.abs(imbalance))))
        return maximum <= float(problem.get("conservation_tolerance", self.conservation_tolerance)), maximum

    def adjudicate(self, problem, candidate, budget):
        try:
            c, dc = _dataset(problem, "adjudication")
            balanced, imbalance = self._validate_conservation(problem, candidate.payload)
        except (KeyError, ValueError, TypeError):
            return Adjudication("UNRESOLVED", "mass-action-and-element-balance-referee", "adjudication data or elemental composition unavailable")
        if c.shape[1] != len(candidate.payload["species_names"]):
            return Adjudication("INVALID", "species-dimension-check", "species dimension changed")
        method = "independent-mass-action-evaluation-plus-elemental-invariant"
        predicted = _predict_independently(c, candidate.payload)
        rmse, normalised = _normalised_rmse(dc, predicted)
        elements = np.asarray(problem["element_matrix"], dtype=float)
        observed_imbalance = float(np.max(np.abs(elements @ dc.T)))
        normalised_imbalance = _normalised_element_imbalance(elements, dc)
        threshold = float(problem.get("max_normalized_rmse", self.max_normalized_rmse))
        conservation_limit = float(problem.get("conservation_tolerance", self.conservation_tolerance))
        imbalance_limit = problem.get("max_normalized_element_imbalance", self.max_normalized_element_imbalance)
        imbalance_limit = threshold if imbalance_limit is None else float(imbalance_limit)
        details = {"rmse": rmse, "normalised_rmse": normalised, "threshold": threshold,
                   "max_reaction_element_imbalance": imbalance,
                   "conservation_tolerance": conservation_limit,
                   "observed_element_derivative_imbalance": observed_imbalance,
                   "normalised_observed_element_imbalance": normalised_imbalance,
                   "max_normalized_element_imbalance": imbalance_limit}
        failures = []                            # each test is written so that NaN on either side fails it
        if not balanced:
            failures.append("a candidate reaction is not element-balanced")
        if not normalised <= threshold:
            failures.append("mass-action residual exceeds tolerance")
        if not normalised_imbalance <= imbalance_limit:
            failures.append("the observed derivatives do not conserve the elements within tolerance")
        if failures:
            return Adjudication("INVALID", method, "; ".join(failures), details)
        try:
            gain = details["min_term_rmse_gain"] = self._term_gain(problem)
            redundant, records = term_support_on_splits(
                _predict_independently, candidate.payload, self._without_each_reaction(problem, candidate),
                [(c, dc)], gain=gain)
            details["term_support"] = records[0]
        except (KeyError, ValueError, TypeError) as exc:
            return Adjudication("UNRESOLVED", method, f"the term-support check could not be run: {exc}", details)
        if redundant:
            return Adjudication("INVALID", method,
                                "a reaction can be removed without losing held-out accuracy: " + ", ".join(redundant), details)
        return Adjudication("VALID", method,
                            "mass-action residual and elemental balance pass and every reaction helps", details)

    def _term_gain(self, problem):
        return float(problem.get("min_term_rmse_gain", self.min_term_rmse_gain))

    def _without_each_reaction(self, problem, candidate):
        """The network refitted on the training split without each reaction in turn: (name, model or None)."""
        reactions = list(candidate.payload["reactions"])
        names = candidate.payload["species_names"]
        c_train, dc_train = _dataset(problem, "train")
        models = []
        for position, reaction in enumerate(reactions):
            rest = reactions[:position] + reactions[position + 1:]
            # With no reaction left nothing changes; that model predicts zero and needs no fit.
            rates = _fit_nonnegative(*_reaction_design(c_train, dc_train, rest)) if rest else []
            models.append((_reaction_text(reaction, names),
                           None if rates is None else {"reactions": rest, "rate_constants": rates}))
        return models

    def stability(self, problem, candidate, budget):
        splits = problem.get("stability_splits") or []
        if not splits:
            return StageEvidence("stability", "unresolved", "fixed-network-rate-refit", "no independent stability splits supplied")
        reactions = candidate.payload["reactions"]
        original = np.asarray(candidate.payload["rate_constants"], dtype=float)
        denominator = max(1.0, float(np.max(np.abs(original))))
        drifts, held_out = [], []
        for split in splits:
            try:
                c, dc = np.asarray(split["c"], dtype=float), np.asarray(split["dc"], dtype=float)
                if c.ndim != 2 or dc.shape != c.shape or c.shape[1] != len(candidate.payload["species_names"]):
                    raise ValueError("malformed stability arrays")
                if not np.isfinite(c).all() or not np.isfinite(dc).all() or np.min(c) < 0:
                    raise ValueError("stability data must be finite and non-negative")
                design, target = _reaction_design(c, dc, reactions)
                fitted = _fit_nonnegative(design, target)
                if fitted is None:
                    return StageEvidence("stability", "failed", "fixed-network-rate-refit", "reaction rates are not identifiable on a stability split")
                drifts.append(float(np.max(np.abs(fitted - original)) / denominator))
                held_out.append((c, dc))
            except (KeyError, ValueError, TypeError):
                return StageEvidence("stability", "unresolved", "fixed-network-rate-refit", "one or more stability splits are malformed")
        maximum = max(drifts, default=0.0)
        threshold = float(problem.get("max_rate_relative_drift", self.max_rate_relative_drift))
        method = "refit fixed reaction topology on independent concentration data"
        details = {"max_relative_drift": maximum, "threshold": threshold, "split_drifts": drifts}
        if not maximum <= threshold:
            return StageEvidence("stability", "failed", method, "rate-constant drift exceeds tolerance", details)
        try:
            gain = details["min_term_rmse_gain"] = self._term_gain(problem)
            unsupported, details["term_support_by_split"] = term_support_on_splits(
                _predict_independently, candidate.payload, self._without_each_reaction(problem, candidate),
                held_out, gain=gain)
        except (KeyError, ValueError, TypeError) as exc:
            return StageEvidence("stability", "unresolved", method, f"the term-support check could not be run: {exc}", details)
        if unsupported:
            return StageEvidence("stability", "failed", method,
                                 "a reaction does not help on an independent split: " + ", ".join(unsupported), details)
        return StageEvidence("stability", "passed", method,
                             "rate constants stable and every reaction helps on every split", details)

    def _trajectory_stage(self, problem, candidate, stage, key, threshold_key):
        trajectories = problem.get(key) or []
        if not trajectories:
            return StageEvidence(stage, "unresolved", "frozen-mass-action-rk4-validation", f"{key} is missing")
        try:
            balanced, imbalance = self._validate_conservation(problem, candidate.payload)
            if not balanced:
                return StageEvidence(stage, "failed", "elemental-conservation-check", "candidate reaction network violates elemental conservation", {"max_imbalance": imbalance})
            elements = np.asarray(problem["element_matrix"], dtype=float)
            tolerance = float(problem.get("conservation_tolerance", self.conservation_tolerance))
            actual_all, predicted_all = [], []
            conservation_errors = []
            for item in trajectories:
                times = np.asarray(item["t"], dtype=float)
                initial = np.asarray(item["c0"], dtype=float)
                actual = np.asarray(item["concentrations"], dtype=float)
                if times.ndim != 1 or len(times) < 2 or initial.shape != (len(candidate.payload["species_names"]),) or actual.shape != (len(times), len(initial)):
                    raise ValueError("trajectory dimensions are invalid")
                if not np.isfinite(times).all() or not np.isfinite(initial).all() or not np.isfinite(actual).all() or np.min(actual) < -tolerance:
                    raise ValueError("trajectory contains invalid or negative concentrations")
                predicted = _rk4_nonnegative(candidate.payload, initial, times, tolerance)
                expected_elements = elements @ initial
                conservation_errors.append(float(np.max(np.abs((elements @ predicted.T).T - expected_elements[None, :]))))
                actual_all.append(actual)
                predicted_all.append(predicted)
            actual_matrix, predicted_matrix = np.vstack(actual_all), np.vstack(predicted_all)
            rmse, normalised = _normalised_rmse(actual_matrix, predicted_matrix)
            maximum_conservation_error = max(conservation_errors, default=0.0)
        except (KeyError, ValueError, TypeError, FloatingPointError) as exc:
            return StageEvidence(stage, "failed", "frozen-mass-action-rk4-validation", f"trajectory validation failed: {exc}")
        threshold = float(problem.get(threshold_key, self.max_normalized_rmse))
        passed = normalised <= threshold and maximum_conservation_error <= tolerance
        return StageEvidence(stage, "passed" if passed else "failed", "frozen-mass-action-rk4-plus-elemental-balance",
                             "concentrations, trajectories, and elemental invariants pass" if passed else "trajectory error or elemental invariant exceeds tolerance",
                             {"rmse": rmse, "normalised_rmse": normalised, "threshold": threshold,
                              "max_elemental_drift": maximum_conservation_error, "trajectory_count": len(trajectories)})

    def forward_test(self, problem, candidate, budget):
        return self._trajectory_stage(problem, candidate, "forward_test", "trajectories_forward", "forward_max_normalized_rmse")

    def replicate(self, problem, candidate, budget):
        return self._trajectory_stage(problem, candidate, "replication", "trajectories_replication", "replication_max_normalized_rmse")
