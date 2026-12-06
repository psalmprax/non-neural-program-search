"""Reactant-only product/mechanism hypothesis discovery constrained by MS/MS.

This proposer starts from atom-resolved reactant graph(s), generates bounded
product graphs using bond formation, cleavage, bond-order edits and two-bond
rearrangements, then ranks them against observed tandem-mass spectra. It does
not need a supplied product graph or reaction-channel library. An independent
referee reconstructs edits, checks atom/isotope/charge/valence invariants and
recomputes product-fragment masses on disjoint spectra.

It is a transparent graph-edit search prototype, not an unrestricted reaction
predictor, quantum transition-state solver, or general SMILES/SDF parser.
"""
from __future__ import annotations

from hashlib import sha256
from itertools import combinations
import math
import time
from typing import Any, Mapping

from molecular_discovery import (
    _ATOMIC_MASS,
    _MAX_VALENCE,
    _formula,
    _formula_signature,
    _normalise_graph,
)
from scientific_search import Adjudication, ScientificBudget, ScientificCandidate, StageEvidence


def _raw_graph(atoms, bonds):
    return {
        "atoms": [
            {
                "element": atom["element"],
                "isotope": atom["isotope"],
                "formal_charge": atom["formal_charge"],
            }
            for atom in atoms
        ],
        "bonds": [
            {"a": left, "b": right, "order": order}
            for (left, right), order in sorted(bonds.items())
        ],
    }


def _charge(atoms):
    return sum(int(atom["formal_charge"]) for atom in atoms)


def _apply_bond_edits(bonds, edits):
    updated = dict(bonds)
    for edit in edits:
        edge = tuple(sorted((int(edit["a"]), int(edit["b"]))))
        kind = edit["kind"]
        if kind == "formed":
            if edge in updated:
                raise ValueError("formed edge already exists")
            updated[edge] = float(edit["to_order"])
        elif kind == "broken":
            if edge not in updated:
                raise ValueError("broken edge does not exist")
            del updated[edge]
        elif kind == "order_changed":
            if edge not in updated:
                raise ValueError("bond-order edit references a missing edge")
            updated[edge] = float(edit["to_order"])
        else:
            raise ValueError(f"unsupported bond edit kind {kind!r}")
    return updated


def _derive_edits(original, proposed):
    edits = []
    for edge in sorted(set(original) | set(proposed)):
        before, after = original.get(edge), proposed.get(edge)
        if before is None:
            edits.append({"kind": "formed", "a": edge[0], "b": edge[1], "to_order": after})
        elif after is None:
            edits.append({"kind": "broken", "a": edge[0], "b": edge[1], "from_order": before})
        elif abs(float(before) - float(after)) > 1e-10:
            edits.append({
                "kind": "order_changed", "a": edge[0], "b": edge[1],
                "from_order": before, "to_order": after,
            })
    return edits


def _enumerate_graph_edits(bonds, atom_count, max_edits, max_hypotheses, deadline):
    """Enumerate a finite graph-edit grammar with a hard hypothesis-state cap."""
    hypotheses = []
    seen = set()
    truncated = False

    def add(updated, label):
        nonlocal truncated
        if time.monotonic() >= deadline:
            truncated = True
            return False
        signature = tuple(sorted(updated.items()))
        if signature == tuple(sorted(bonds.items())) or signature in seen:
            return True
        edits = _derive_edits(bonds, updated)
        if not edits or len(edits) > max_edits:
            return True
        if len(hypotheses) >= max_hypotheses:
            truncated = True
            return False
        seen.add(signature)
        hypotheses.append((signature, edits, label))
        return True

    for edge in sorted(bonds):
        if time.monotonic() >= deadline:
            truncated = True
            break
        updated = dict(bonds)
        del updated[edge]
        if not add(updated, "single-bond-cleavage"):
            break

    if not truncated:
        for edge, order in sorted(bonds.items()):
            if time.monotonic() >= deadline:
                truncated = True
                break
            for changed in (order - 1.0, order + 1.0):
                if 1.0 <= changed <= 3.0:
                    updated = dict(bonds)
                    updated[edge] = changed
                    if not add(updated, "bond-order-change"):
                        break
            if truncated:
                break

    if not truncated:
        for left, right in combinations(range(atom_count), 2):
            if time.monotonic() >= deadline:
                truncated = True
                break
            edge = (left, right)
            if edge in bonds:
                continue
            updated = dict(bonds)
            updated[edge] = 1.0
            if not add(updated, "bond-formation"):
                break

    if not truncated:
        edges = list(sorted(bonds))
        for (a, b), (c, d) in combinations(edges, 2):
            if time.monotonic() >= deadline:
                truncated = True
                break
            if len({a, b, c, d}) != 4:
                continue
            remaining = set(edges) - {(a, b), (c, d)}
            pairings = (
                ((a, c), (b, d)),
                ((a, d), (b, c)),
            )
            for (u, v), (w, z) in pairings:
                new_edges = (tuple(sorted((u, v))), tuple(sorted((w, z))))
                if new_edges[0] == new_edges[1] or any(edge in remaining for edge in new_edges):
                    continue
                updated = dict(bonds)
                del updated[(a, b)]
                del updated[(c, d)]
                updated[new_edges[0]] = float(bonds[(a, b)])
                updated[new_edges[1]] = float(bonds[(c, d)])
                if not add(updated, "two-bond-rearrangement"):
                    break
            if truncated:
                break
    return hypotheses, not truncated


def _component_indices(atoms, bonds):
    adjacency = [[] for _ in atoms]
    for left, right in bonds:
        adjacency[left].append(right)
        adjacency[right].append(left)
    unseen = set(range(len(atoms)))
    components = []
    while unseen:
        root = min(unseen)
        stack, found = [root], set()
        while stack:
            node = stack.pop()
            if node in found:
                continue
            found.add(node)
            stack.extend(neighbour for neighbour in adjacency[node] if neighbour not in found)
        unseen -= found
        components.append(tuple(sorted(found)))
    return components


def _formula_key(atoms, indices):
    counts = {}
    for index in indices:
        atom = atoms[index]
        key = (atom["element"], atom["isotope"])
        counts[key] = counts.get(key, 0) + 1
    return tuple(sorted((element, isotope, count) for (element, isotope), count in counts.items()))


def _formula_key_mass(formula_key):
    total = 0.0
    for element, isotope, count in formula_key:
        mass = float(isotope) if isotope is not None else float(_ATOMIC_MASS[element])
        total += mass * int(count)
    return total


def _proposer_fragment_inventory(atoms, bonds):
    fragments = set()
    for component in _component_indices(atoms, bonds):
        if len(component) < len(atoms):
            fragments.add(_formula_key(atoms, component))
    for edge in sorted(bonds):
        reduced = {key: value for key, value in bonds.items() if key != edge}
        for component in _component_indices(atoms, reduced):
            if len(component) < len(atoms):
                fragments.add(_formula_key(atoms, component))
    return sorted(fragments)


def _spectrum_fields(spectrum):
    if not isinstance(spectrum, Mapping) or not spectrum.get("peaks"):
        raise ValueError("each spectrum must contain a non-empty peaks list")
    charge = spectrum.get("charge", 1)
    if isinstance(charge, bool) or int(charge) != charge or int(charge) == 0:
        raise ValueError("spectrum charge must be a non-zero integer")
    charge = abs(int(charge))
    offset = float(spectrum.get("ion_offset_da", 1.007276466621))
    tolerance = float(spectrum.get("tolerance_ppm", 20.0))
    if not math.isfinite(offset) or not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("spectrum ion offset and ppm tolerance are invalid")
    peaks = []
    for peak in spectrum["peaks"]:
        mz = float(peak["mz"])
        intensity = float(peak.get("intensity", 1.0))
        if not math.isfinite(mz) or mz <= 0 or not math.isfinite(intensity) or intensity < 0:
            raise ValueError("spectrum peaks require positive m/z and non-negative intensity")
        peaks.append((mz, intensity))
    return peaks, charge, offset, tolerance


def _proposer_spectral_score(atoms, bonds, spectrum):
    peaks, charge, offset, tolerance = _spectrum_fields(spectrum)
    predicted = [_formula_key_mass(formula) for formula in _proposer_fragment_inventory(atoms, bonds)]
    used, errors = set(), []
    for mass in predicted:
        target = (mass + offset) / charge
        matches = []
        for index, (mz, intensity) in enumerate(peaks):
            if index in used:
                continue
            error = abs(mz - target) / max(target, 1e-12) * 1e6
            if error <= tolerance:
                matches.append((error, -intensity, index))
        if matches:
            error, _, index = min(matches)
            used.add(index)
            errors.append(error)
    return {
        "predicted_fragment_count": len(predicted),
        "matched_fragment_count": len(errors),
        "fragment_recall": len(errors) / len(predicted) if predicted else 0.0,
        "max_matched_ppm_error": max(errors, default=None),
        "tolerance_ppm": tolerance,
    }


def _referee_fragment_inventory(product):
    """Independent BFS implementation; intentionally does not call proposer helpers."""
    atoms = product["atoms"]
    edges = product["bonds"]
    n = len(atoms)
    formulae = set()

    def components(excluded_edge=None):
        adjacency = {i: set() for i in range(n)}
        for (left, right), _order in edges.items():
            if excluded_edge == (left, right):
                continue
            adjacency[left].add(right)
            adjacency[right].add(left)
        unseen = set(range(n))
        groups = []
        while unseen:
            root = unseen.pop()
            group = {root}
            pending = [root]
            while pending:
                node = pending.pop()
                for neighbour in adjacency[node]:
                    if neighbour in unseen:
                        unseen.remove(neighbour)
                        group.add(neighbour)
                        pending.append(neighbour)
            groups.append(group)
        return groups

    def add_group(group):
        if len(group) == n:
            return
        composition = {}
        for index in group:
            atom = atoms[index]
            key = (atom["element"], atom["isotope"])
            composition[key] = composition.get(key, 0) + 1
        formulae.add(tuple(sorted((e, isotope, count) for (e, isotope), count in composition.items())))

    for group in components():
        add_group(group)
    for left, right in edges:
        for group in components((left, right)):
            add_group(group)
    masses = []
    for formula in sorted(formulae):
        mass = 0.0
        for element, isotope, count in formula:
            mass += (float(isotope) if isotope is not None else float(_ATOMIC_MASS[element])) * count
        masses.append(mass)
    return masses


def _referee_spectral_score(product, spectrum):
    """Recompute fragment masses and peak matches independently of proposer score."""
    peaks, charge, offset, tolerance = _spectrum_fields(spectrum)
    masses = _referee_fragment_inventory(product)
    available = set(range(len(peaks)))
    errors = []
    for fragment_mass in masses:
        expected = (fragment_mass + offset) / charge
        best = None
        for index in available:
            observed, intensity = peaks[index]
            ppm = abs(observed - expected) / max(expected, 1e-12) * 1e6
            if ppm <= tolerance:
                option = (ppm, -intensity, index)
                if best is None or option < best:
                    best = option
        if best is not None:
            errors.append(best[0])
            available.remove(best[2])
    return {
        "predicted_fragment_count": len(masses),
        "matched_fragment_count": len(errors),
        "fragment_recall": len(errors) / len(masses) if masses else 0.0,
        "max_matched_ppm_error": max(errors, default=None),
        "tolerance_ppm": tolerance,
    }


def _normalised_input_graph(problem):
    graph = _normalise_graph(problem["reactant_graph"], "reactant_graph")
    atoms = graph["atoms"]
    bonds = graph["bonds"]
    if len(atoms) > int(problem.get("max_reaction_atoms", 48)):
        raise ValueError("reactant atom count exceeds max_reaction_atoms")
    return atoms, bonds


class ReactantOnlyMechanismDiscoveryAdapter:
    """Propose product graphs from reactant structures plus MS/MS observations.

    Required data: reactant_graph, spectrum_train, spectrum_adjudication,
    spectra_stability, spectra_forward, and spectra_replication. Graph atoms
    should explicitly include hydrogens when hydrogen transfers matter. The
    current grammar preserves the atom inventory and each atom's formal charge.
    """
    domain_id = "reactant-only-spectral-reaction-mechanism-discovery"
    uniqueness_supported = False

    def __init__(self, *, max_atoms=48, max_bond_edits=4, max_candidate_graphs=5000,
                 max_edit_hypotheses=100000, min_fragment_recall=0.8):
        if isinstance(max_atoms, bool) or int(max_atoms) != max_atoms or max_atoms < 1:
            raise ValueError("max_atoms must be a positive integer")
        if isinstance(max_bond_edits, bool) or int(max_bond_edits) != max_bond_edits or max_bond_edits < 1:
            raise ValueError("max_bond_edits must be a positive integer")
        if isinstance(max_candidate_graphs, bool) or int(max_candidate_graphs) != max_candidate_graphs or max_candidate_graphs < 1:
            raise ValueError("max_candidate_graphs must be a positive integer")
        if isinstance(max_edit_hypotheses, bool) or int(max_edit_hypotheses) != max_edit_hypotheses or max_edit_hypotheses < 1:
            raise ValueError("max_edit_hypotheses must be a positive integer")
        if not 0 < min_fragment_recall <= 1:
            raise ValueError("min_fragment_recall must be in (0, 1]")
        self.max_atoms = int(max_atoms)
        self.max_bond_edits = int(max_bond_edits)
        self.max_candidate_graphs = int(max_candidate_graphs)
        self.max_edit_hypotheses = int(max_edit_hypotheses)
        self.min_fragment_recall = float(min_fragment_recall)
        self.last_search_summary = {"complete": False, "evaluated_graphs": 0}

    def propose(self, problem: Mapping[str, Any], budget: ScientificBudget):
        atoms, bonds = _normalised_input_graph(problem)
        if len(atoms) > self.max_atoms:
            raise ValueError("reactant atom count exceeds max_atoms")
        spectrum = problem["spectrum_train"]
        _spectrum_fields(spectrum)
        started = time.monotonic()
        edit_hypotheses, edit_grammar_complete = _enumerate_graph_edits(
            bonds, len(atoms), self.max_bond_edits, self.max_edit_hypotheses,
            started + budget.time_limit_seconds,
        )
        cap = min(self.max_candidate_graphs, budget.max_candidates)
        candidates = []
        evaluated = 0
        rejected_valence = 0
        truncated = not edit_grammar_complete
        for signature, edits, family in edit_hypotheses:
            if evaluated >= cap or time.monotonic() - started >= budget.time_limit_seconds:
                truncated = True
                break
            evaluated += 1
            proposed_bonds = dict(signature)
            product_graph = _raw_graph(atoms, proposed_bonds)
            try:
                product = _normalise_graph(product_graph, "proposed_product_graph")
            except (KeyError, ValueError, TypeError):
                rejected_valence += 1
                continue
            if _formula_signature(_formula(product)) != _formula_signature(_formula({"atoms": atoms})):
                continue
            if _charge(product["atoms"]) != _charge(atoms):
                continue
            score = _proposer_spectral_score(product["atoms"], product["bonds"], spectrum)
            identity = sha256(repr(signature).encode()).hexdigest()[:16]
            candidates.append(ScientificCandidate(
                candidate_id=f"reactant-only-mechanism-{identity}",
                payload={
                    "reactant_graph": _raw_graph(atoms, bonds),
                    "product_graph": product_graph,
                    "bond_edits": edits,
                    "edit_family": family,
                    "atom_inventory": repr(_formula_signature(_formula(product))),
                    "total_formal_charge": _charge(product["atoms"]),
                },
                proposer="bounded-reactant-graph-edit-search-ranked-by-msms-fragments",
                resource_usage={
                    "atom_count": len(atoms), "bond_edit_count": len(edits),
                    "candidate_graphs": 1,
                    "memory_bytes": int(256 + 96 * len(atoms) + 80 * len(proposed_bonds)),
                },
                metadata={"spectral_proposal_recall": score["fragment_recall"],
                          "predicted_fragments": score["predicted_fragment_count"],
                          "edit_family": family},
            ))
        self.last_search_summary = {
            "complete": edit_grammar_complete and not truncated,
            "candidate_space": len(edit_hypotheses),
            "edit_grammar_complete": edit_grammar_complete,
            "max_edit_hypotheses": self.max_edit_hypotheses,
            "evaluated_graphs": evaluated,
            "valid_product_graphs": len(candidates),
            "rejected_valence": rejected_valence,
            "truncated": truncated or not edit_grammar_complete,
            "max_bond_edits": self.max_bond_edits,
        }
        candidates.sort(
            key=lambda row: (
                -float(row.metadata["spectral_proposal_recall"]),
                int(row.resource_usage["bond_edit_count"]),
                row.candidate_id,
            )
        )
        yield from candidates

    def _independent_structure_referee(self, problem, candidate):
        try:
            reactant = _normalise_graph(problem["reactant_graph"], "reactant_graph")
            declared_reactant = _normalise_graph(
                candidate.payload["reactant_graph"], "candidate_reactant_graph"
            )
            product = _normalise_graph(candidate.payload["product_graph"], "proposed_product_graph")
        except (KeyError, ValueError, TypeError) as exc:
            return False, f"reactant/product graph invalid: {exc}"
        if declared_reactant["atoms"] != reactant["atoms"] or declared_reactant["bonds"] != reactant["bonds"]:
            return False, "candidate lineage does not match the supplied reactant graph"
        if len(reactant["atoms"]) != len(product["atoms"]):
            return False, "atom count changed"
        for before, after in zip(reactant["atoms"], product["atoms"]):
            if (before["element"], before["isotope"]) != (after["element"], after["isotope"]):
                return False, "element or isotope inventory changed"
            if int(before["formal_charge"]) != int(after["formal_charge"]):
                return False, "per-atom formal charge changed"
        if _formula_signature(_formula(reactant)) != _formula_signature(_formula(product)):
            return False, "isotope-resolved atom balance failed"
        if _charge(reactant["atoms"]) != _charge(product["atoms"]):
            return False, "total formal-charge conservation failed"

        # Independent valence accounting: do not delegate this gate to the
        # proposer's graph normaliser.
        valences = [0.0] * len(product["atoms"])
        for (left, right), order in product["bonds"].items():
            valences[left] += float(order)
            valences[right] += float(order)
        for index, atom in enumerate(product["atoms"]):
            maximum = _MAX_VALENCE.get(atom["element"])
            if maximum is None or valences[index] > float(maximum) + 1e-8:
                return False, f"independent valence bound failed at atom {index}"

        # Reconstruct the complete edge delta with a separate referee loop.
        reconstructed = []
        all_edges = sorted(set(reactant["bonds"]) | set(product["bonds"]))
        for edge in all_edges:
            before_order = reactant["bonds"].get(edge)
            after_order = product["bonds"].get(edge)
            if before_order is None:
                reconstructed.append({
                    "kind": "formed", "a": edge[0], "b": edge[1],
                    "to_order": after_order,
                })
            elif after_order is None:
                reconstructed.append({
                    "kind": "broken", "a": edge[0], "b": edge[1],
                    "from_order": before_order,
                })
            elif abs(float(before_order) - float(after_order)) > 1e-10:
                reconstructed.append({
                    "kind": "order_changed", "a": edge[0], "b": edge[1],
                    "from_order": before_order, "to_order": after_order,
                })
        if reconstructed != candidate.payload.get("bond_edits"):
            return False, "stored bond edits do not independently reconstruct the proposed product graph"
        if len(reconstructed) > self.max_bond_edits:
            return False, "candidate exceeds configured bond-edit budget"
        return True, "atom/isotope inventory, per-atom and total charge, valence and graph-edit reconstruction independently verified"

    def adjudicate(self, problem, candidate, budget):
        valid, reason = self._independent_structure_referee(problem, candidate)
        if not valid:
            return Adjudication("INVALID", "independent-reactant-product-graph-referee", reason)
        try:
            spectrum = problem["spectrum_adjudication"]
            score = _referee_spectral_score(
                _normalise_graph(candidate.payload["product_graph"], "proposed_product_graph"),
                spectrum,
            )
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            return Adjudication("UNRESOLVED", "independent-msms-product-fragment-referee",
                                f"adjudication spectrum unavailable: {exc}")
        threshold = float(problem.get("min_fragment_recall", self.min_fragment_recall))
        passed = score["fragment_recall"] >= threshold
        return Adjudication(
            "VALID" if passed else "INVALID",
            "independent-graph-invariants-and-exact-mass-fragment-referee",
            "generated product graph passes structural checks and held-out MS/MS fragment matching"
            if passed else "held-out MS/MS fragments do not support the generated product graph",
            {"structural_evidence": reason, **score, "threshold": threshold},
        )

    def _spectral_stage(self, problem, candidate, stage, key):
        spectra = problem.get(key) or []
        if not spectra:
            return StageEvidence(stage, "unresolved", "independent-product-msms-referee", f"{key} is missing")
        valid, reason = self._independent_structure_referee(problem, candidate)
        if not valid:
            return StageEvidence(stage, "failed", "independent-product-graph-referee", reason)
        try:
            product = _normalise_graph(candidate.payload["product_graph"], "proposed_product_graph")
            scores = [_referee_spectral_score(product, spectrum) for spectrum in spectra]
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            return StageEvidence(stage, "unresolved", "independent-product-msms-referee",
                                 f"independent spectral evidence unavailable: {exc}")
        recalls = [score["fragment_recall"] for score in scores]
        threshold = float(problem.get("min_fragment_recall", self.min_fragment_recall))
        passed = min(recalls) >= threshold
        return StageEvidence(
            stage, "passed" if passed else "failed",
            "frozen product-graph fragment predictions on independent MS/MS spectra",
            "all independent spectra support the proposed product fragments"
            if passed else "one or more independent spectra contradict the proposed product fragments",
            {"spectrum_count": len(scores), "fragment_recalls": recalls,
             "minimum_fragment_recall": min(recalls), "threshold": threshold},
        )

    def stability(self, problem, candidate, budget):
        return self._spectral_stage(problem, candidate, "stability", "spectra_stability")

    def forward_test(self, problem, candidate, budget):
        return self._spectral_stage(problem, candidate, "forward_test", "spectra_forward")

    def replicate(self, problem, candidate, budget):
        return self._spectral_stage(problem, candidate, "replication", "spectra_replication")
