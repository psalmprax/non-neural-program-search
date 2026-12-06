"""Molecular-graph reaction hypothesis discovery with spectral adjudication.

The proposer derives atom mappings and bond-edit hypotheses directly from one
reactant and one product molecular graph. It does not consume a supplied
reaction-channel library. Independent spectral holdouts score graph-derived
single-bond fragments. This is a bounded single-step graph transformation
model, not a transition-state or multi-step mechanism solver.
"""
from __future__ import annotations

from hashlib import sha256
from itertools import permutations
import math
import time
from typing import Any, Mapping

import numpy as np

from scientific_search import Adjudication, ScientificBudget, ScientificCandidate, StageEvidence


# Monoisotopic masses (Da) for common elements used in the prototype. Unknown
# elements are rejected rather than silently assigned an approximate mass.
_ATOMIC_MASS = {
    "H": 1.00782503223, "B": 11.00930536, "C": 12.0, "N": 14.00307400443,
    "O": 15.99491461957, "F": 18.99840316273, "Na": 22.9897692820,
    "Mg": 23.985041697, "Al": 26.98153853, "Si": 27.976926535,
    "P": 30.97376199842, "S": 31.9720711744, "Cl": 34.968852682,
    "K": 38.9637064864, "Ca": 39.962590863, "Ti": 47.94794198,
    "Cr": 51.94050623, "Mn": 54.93804391, "Fe": 55.93493633,
    "Co": 58.93319429, "Ni": 57.93534241, "Cu": 62.92959772,
    "Zn": 63.92914201, "Br": 78.9183376, "Ag": 106.9050916,
    "I": 126.904468, "Ba": 137.905247, "Pt": 194.9647917, "Au": 196.96656879,
}
_MAX_VALENCE = {
    "H": 1.0, "B": 4.0, "C": 4.0, "N": 4.0, "O": 3.0, "F": 1.0,
    "Na": 1.0, "Mg": 2.0, "Al": 6.0, "Si": 6.0, "P": 6.0, "S": 6.0,
    "Cl": 1.0, "K": 1.0, "Ca": 2.0, "Ti": 6.0, "Cr": 6.0, "Mn": 7.0,
    "Fe": 6.0, "Co": 6.0, "Ni": 6.0, "Cu": 4.0, "Zn": 4.0,
    "Br": 1.0, "Ag": 4.0, "I": 1.0, "Ba": 2.0, "Pt": 6.0, "Au": 4.0,
}
_PROTON_MASS = 1.007276466621


def _normalise_graph(raw: Mapping[str, Any], label: str):
    if not isinstance(raw, Mapping) or "atoms" not in raw or "bonds" not in raw:
        raise ValueError(f"{label} must contain atoms and bonds")
    atoms = []
    for atom in raw["atoms"]:
        if isinstance(atom, str):
            atom = {"element": atom}
        if not isinstance(atom, Mapping):
            raise ValueError(f"{label} atom entries must be mappings or element symbols")
        element = str(atom.get("element", ""))
        if element not in _ATOMIC_MASS:
            raise ValueError(f"unsupported or missing element {element!r}")
        isotope = atom.get("isotope")
        if isotope is not None and (isinstance(isotope, bool) or int(isotope) != isotope or isotope < 1):
            raise ValueError("isotope must be a positive integer when supplied")
        charge = atom.get("formal_charge", 0)
        if isinstance(charge, bool) or int(charge) != charge:
            raise ValueError("formal_charge must be an integer")
        atoms.append({"element": element, "isotope": None if isotope is None else int(isotope),
                      "formal_charge": int(charge)})
    if not atoms:
        raise ValueError(f"{label} must contain at least one atom")
    bonds = {}
    for bond in raw["bonds"]:
        if not isinstance(bond, Mapping):
            raise ValueError("bond entries must be mappings")
        a, b = bond.get("a"), bond.get("b")
        order = float(bond.get("order", 1.0))
        if (isinstance(a, bool) or isinstance(b, bool) or int(a) != a or int(b) != b
                or a < 0 or b < 0 or a >= len(atoms) or b >= len(atoms) or a == b):
            raise ValueError("bond atom indices are invalid")
        if not math.isfinite(order) or order <= 0 or order > 3.0:
            raise ValueError("bond order must be finite and in (0, 3]")
        key = tuple(sorted((int(a), int(b))))
        if key in bonds:
            raise ValueError("duplicate bond")
        bonds[key] = order
    valence = [0.0] * len(atoms)
    for (a, b), order in bonds.items():
        valence[a] += order
        valence[b] += order
    for index, atom in enumerate(atoms):
        if valence[index] > _MAX_VALENCE[atom["element"]] + 1e-8:
            raise ValueError(f"atom {index} exceeds the supported valence bound")
    return {"atoms": atoms, "bonds": bonds}


def _formula(graph):
    counts = {}
    for atom in graph["atoms"]:
        key = (atom["element"], atom["isotope"])
        counts[key] = counts.get(key, 0) + 1
    return counts


def _formula_signature(formula):
    return tuple(sorted((element, isotope, count) for (element, isotope), count in formula.items()))


def _total_formal_charge(graph):
    return sum(int(atom["formal_charge"]) for atom in graph["atoms"])


def _mapping_count(reactant, product):
    r_groups, p_groups = {}, {}
    for i, atom in enumerate(reactant["atoms"]):
        r_groups.setdefault((atom["element"], atom["isotope"]), []).append(i)
    for i, atom in enumerate(product["atoms"]):
        p_groups.setdefault((atom["element"], atom["isotope"]), []).append(i)
    if set(r_groups) != set(p_groups):
        return 0
    count = 1
    for key, indices in p_groups.items():
        if len(indices) != len(r_groups[key]):
            return 0
        count *= math.factorial(len(indices))
    return count


def _iter_mappings(reactant, product, limit):
    """Enumerate product-index -> reactant-index bijections by element/isotope."""
    r_groups, p_groups = {}, {}
    for i, atom in enumerate(reactant["atoms"]):
        r_groups.setdefault((atom["element"], atom["isotope"]), []).append(i)
    for i, atom in enumerate(product["atoms"]):
        p_groups.setdefault((atom["element"], atom["isotope"]), []).append(i)
    keys = sorted(p_groups)
    if set(keys) != set(r_groups) or any(len(p_groups[k]) != len(r_groups[k]) for k in keys):
        return
    mapping = [-1] * len(product["atoms"])
    emitted = 0

    def assign_group(group_index):
        nonlocal emitted
        if emitted >= limit:
            return
        if group_index == len(keys):
            emitted += 1
            yield tuple(mapping)
            return
        key = keys[group_index]
        product_indices = p_groups[key]
        for perm in permutations(r_groups[key]):
            for p_index, r_index in zip(product_indices, perm):
                mapping[p_index] = r_index
            yield from assign_group(group_index + 1)
            if emitted >= limit:
                return

    yield from assign_group(0)


def _mapped_product_bonds(product, mapping):
    mapped = {}
    for (a, b), order in product["bonds"].items():
        key = tuple(sorted((mapping[a], mapping[b])))
        mapped[key] = order
    return mapped


def _derive_edits(reactant, product, mapping):
    left, right = reactant["bonds"], _mapped_product_bonds(product, mapping)
    edits = []
    for edge in sorted(set(left) | set(right)):
        old, new = left.get(edge), right.get(edge)
        if old is None:
            edits.append({"kind": "formed", "atoms": list(edge), "to_order": new})
        elif new is None:
            edits.append({"kind": "broken", "atoms": list(edge), "from_order": old})
        elif abs(old - new) > 1e-9:
            edits.append({"kind": "order_changed", "atoms": list(edge),
                          "from_order": old, "to_order": new})
    return edits


def _connected_components(graph):
    adjacency = [[] for _ in graph["atoms"]]
    for a, b in graph["bonds"]:
        adjacency[a].append(b)
        adjacency[b].append(a)
    seen, components = set(), []
    for root in range(len(adjacency)):
        if root in seen:
            continue
        stack, component = [root], []
        seen.add(root)
        while stack:
            node = stack.pop()
            component.append(node)
            for neighbour in adjacency[node]:
                if neighbour not in seen:
                    seen.add(neighbour)
                    stack.append(neighbour)
        components.append(tuple(sorted(component)))
    return components


def _component_mass(graph, component):
    total = 0.0
    for index in component:
        atom = graph["atoms"][index]
        total += float(atom["isotope"] or _ATOMIC_MASS[atom["element"]])
    return total


def _predicted_fragment_masses(graph):
    masses = set()
    for edge in graph["bonds"]:
        cut_graph = {"atoms": graph["atoms"], "bonds": {
            key: value for key, value in graph["bonds"].items() if key != edge
        }}
        for component in _connected_components(cut_graph):
            if len(component) < len(graph["atoms"]):
                masses.add(round(_component_mass(graph, component), 8))
    return sorted(masses)


def _score_spectrum(graph, spectrum):
    if not isinstance(spectrum, Mapping) or "peaks" not in spectrum:
        raise ValueError("spectrum must provide a peaks list")
    peaks = []
    for peak in spectrum["peaks"]:
        mz = float(peak["mz"])
        intensity = float(peak.get("intensity", 1.0))
        if not math.isfinite(mz) or mz <= 0 or not math.isfinite(intensity) or intensity < 0:
            raise ValueError("spectrum peaks need positive finite m/z and non-negative intensity")
        peaks.append((mz, intensity))
    if not peaks:
        raise ValueError("spectrum has no peaks")
    charge = spectrum.get("charge", 1)
    if isinstance(charge, bool) or int(charge) != charge or int(charge) == 0:
        raise ValueError("spectrum charge must be a non-zero integer")
    charge = abs(int(charge))
    offset = float(spectrum.get("ion_offset_da", _PROTON_MASS))
    tolerance = float(spectrum.get("tolerance_ppm", 20.0))
    if not math.isfinite(offset) or not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("ion offset and ppm tolerance must be finite; tolerance must be positive")
    predicted = _predicted_fragment_masses(graph)
    if not predicted:
        raise ValueError("structure has no single-bond cleavage fragments")
    matched = 0
    errors = []
    used_peaks = set()
    for mass in predicted:
        target = (mass + offset) / charge
        choices = []
        for index, (mz, intensity) in enumerate(peaks):
            if index in used_peaks:
                continue
            ppm = abs(mz - target) / max(target, 1e-12) * 1e6
            if ppm <= tolerance:
                choices.append((ppm, -intensity, index))
        if choices:
            ppm, _, index = min(choices)
            used_peaks.add(index)
            matched += 1
            errors.append(ppm)
    return {
        "predicted_fragment_count": len(predicted),
        "matched_fragment_count": matched,
        "fragment_recall": matched / len(predicted),
        "max_matched_ppm_error": max(errors, default=None),
        "tolerance_ppm": tolerance,
    }


class MolecularReactionDiscoveryAdapter:
    """Infer bounded single-step bond-edit hypotheses from molecular graphs.

    Required keys: reactant_graph, product_graph and independent spectra named
    spectrum_adjudication, spectra_stability, spectra_forward, and
    spectra_replication. Graphs are atom/bond dictionaries, not raw SMILES.
    Spectra are peak lists with m/z, charge and adduct offset metadata.
    """

    domain_id = "molecular-graph-reaction-discovery"
    uniqueness_supported = False

    def __init__(self, *, max_atom_mappings=5000, max_bond_edits=4,
                 min_fragment_recall=0.5):
        if isinstance(max_atom_mappings, bool) or int(max_atom_mappings) != max_atom_mappings or max_atom_mappings < 1:
            raise ValueError("max_atom_mappings must be a positive integer")
        if isinstance(max_bond_edits, bool) or int(max_bond_edits) != max_bond_edits or max_bond_edits < 1:
            raise ValueError("max_bond_edits must be a positive integer")
        if not 0 < min_fragment_recall <= 1:
            raise ValueError("min_fragment_recall must be in (0, 1]")
        self.max_atom_mappings = int(max_atom_mappings)
        self.max_bond_edits = int(max_bond_edits)
        self.min_fragment_recall = float(min_fragment_recall)
        self.last_search_summary = {"complete": False, "mappings_examined": 0}

    def _graphs(self, problem):
        reactant = _normalise_graph(problem["reactant_graph"], "reactant_graph")
        product = _normalise_graph(problem["product_graph"], "product_graph")
        if _formula_signature(_formula(reactant)) != _formula_signature(_formula(product)):
            raise ValueError("single-step atom mapping requires isotope-resolved elemental formula conservation")
        if _total_formal_charge(reactant) != _total_formal_charge(product):
            raise ValueError("single-step atom mapping requires total formal-charge conservation")
        return reactant, product

    def propose(self, problem: Mapping[str, Any], budget: ScientificBudget):
        reactant, product = self._graphs(problem)
        total = _mapping_count(reactant, product)
        limit = min(self.max_atom_mappings, budget.max_candidates)
        self.last_search_summary = {
            "complete": False, "total_element_compatible_atom_mappings": total,
            "mappings_examined": 0, "candidates_emitted": 0,
            "max_bond_edits": self.max_bond_edits,
        }
        started = time.monotonic()
        for mapping in _iter_mappings(reactant, product, limit):
            if time.monotonic() - started >= budget.time_limit_seconds:
                return
            self.last_search_summary["mappings_examined"] += 1
            edits = _derive_edits(reactant, product, mapping)
            if not edits or len(edits) > self.max_bond_edits:
                continue
            payload = {
                "atom_mapping_product_to_reactant": list(mapping),
                "bond_edits": edits,
                "reactant_formula": repr(_formula_signature(_formula(reactant))),
                "product_formula": repr(_formula_signature(_formula(product))),
                "step_model": "single-step atom-mapped graph transformation",
            }
            identity = sha256(repr((mapping, edits)).encode()).hexdigest()[:16]
            yield ScientificCandidate(
                candidate_id=f"molecular-edit-{identity}", payload=payload,
                proposer="element-constrained-atom-mapping-and-bond-edit-enumeration",
                resource_usage={
                    "atom_count": len(reactant["atoms"]),
                    "bond_edit_count": len(edits),
                    "atom_mapping_count": 1,
                    "memory_bytes": int(256 + 96 * len(reactant["atoms"]) + 80 * len(edits)),
                },
                metadata={"bond_edit_count": len(edits), "mapping": list(mapping)},
            )
            self.last_search_summary["candidates_emitted"] += 1
        self.last_search_summary["complete"] = (
            self.last_search_summary["mappings_examined"] == total
            and total <= limit
        )

    def _structural_referee(self, problem, payload):
        reactant = _normalise_graph(problem["reactant_graph"], "reactant_graph")
        product = _normalise_graph(problem["product_graph"], "product_graph")
        mapping = payload.get("atom_mapping_product_to_reactant", [])
        if len(mapping) != len(product["atoms"]) or sorted(mapping) != list(range(len(reactant["atoms"]))):
            return False, "atom mapping is not a complete bijection"
        for p_index, r_index in enumerate(mapping):
            p_atom, r_atom = product["atoms"][p_index], reactant["atoms"][r_index]
            if (p_atom["element"], p_atom["isotope"]) != (r_atom["element"], r_atom["isotope"]):
                return False, "atom mapping changes element or isotope identity"
        # Reconstruct the bond edits independently, without using proposer output.
        mapped_bonds = {}
        for (a, b), order in product["bonds"].items():
            mapped_bonds[tuple(sorted((mapping[a], mapping[b])))] = order
        reconstructed = []
        for edge in sorted(set(reactant["bonds"]) | set(mapped_bonds)):
            r_order = reactant["bonds"].get(edge)
            p_order = mapped_bonds.get(edge)
            if r_order is None:
                reconstructed.append({"kind": "formed", "atoms": list(edge), "to_order": p_order})
            elif p_order is None:
                reconstructed.append({"kind": "broken", "atoms": list(edge), "from_order": r_order})
            elif abs(r_order - p_order) > 1e-9:
                reconstructed.append({"kind": "order_changed", "atoms": list(edge),
                                      "from_order": r_order, "to_order": p_order})
        if reconstructed != payload.get("bond_edits"):
            return False, "proposed bond edits do not reconstruct the product graph"
        if _formula_signature(_formula(reactant)) != _formula_signature(_formula(product)):
            return False, "isotope-resolved atom balance failed"
        if _total_formal_charge(reactant) != _total_formal_charge(product):
            return False, "total formal-charge conservation failed"
        return True, "atom bijection, valence bounds, atom/charge balance, and graph edit reconstruction pass"

    def _score_many(self, problem, spectra):
        if not spectra:
            raise ValueError("independent spectral evidence is missing")
        scores = [_score_spectrum(_normalise_graph(problem["product_graph"], "product_graph"), spectrum)
                  for spectrum in spectra]
        return scores

    def adjudicate(self, problem, candidate, budget):
        try:
            valid, evidence = self._structural_referee(problem, candidate.payload)
            if not valid:
                return Adjudication("INVALID", "independent-atom-map-and-graph-referee", evidence)
            spectra = problem.get("spectrum_adjudication")
            if spectra is None:
                return Adjudication("UNRESOLVED", "independent-high-resolution-msms-referee", "adjudication spectrum is missing")
            score = _score_spectrum(_normalise_graph(problem["product_graph"], "product_graph"), spectra)
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            return Adjudication("UNRESOLVED", "independent-molecular-graph-and-msms-referee", f"spectral or structural evidence unavailable: {exc}")
        passed = score["fragment_recall"] >= float(problem.get("min_fragment_recall", self.min_fragment_recall))
        return Adjudication(
            "VALID" if passed else "INVALID",
            "independent-atom-map-reconstruction-plus-exact-mass-fragment-matching",
            "mapped graph is atom-balanced and predicted product fragments match the held-out spectrum"
            if passed else "observed spectrum does not support enough graph-derived fragments",
            {"structural_evidence": evidence, **score},
        )

    def _spectral_stage(self, problem, candidate, stage, key):
        spectra = problem.get(key) or []
        if not spectra:
            return StageEvidence(stage, "unresolved", "independent-msms-fragment-referee", f"{key} is missing")
        try:
            valid, evidence = self._structural_referee(problem, candidate.payload)
            if not valid:
                return StageEvidence(stage, "failed", "independent-atom-map-referee", evidence)
            scores = self._score_many(problem, spectra)
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            return StageEvidence(stage, "unresolved", "independent-msms-fragment-referee", f"spectral evidence unavailable: {exc}")
        threshold = float(problem.get("min_fragment_recall", self.min_fragment_recall))
        recalls = [score["fragment_recall"] for score in scores]
        passed = min(recalls) >= threshold
        return StageEvidence(
            stage, "passed" if passed else "failed",
            "held-out exact-mass fragment matching under declared charge/adduct model",
            "all independent spectra meet the fragment-recall threshold"
            if passed else "one or more independent spectra fail the fragment-recall threshold",
            {"spectrum_count": len(scores), "fragment_recalls": recalls,
             "minimum_fragment_recall": min(recalls), "threshold": threshold,
             "mapping_is_spectrally_identifiable": False},
        )

    def stability(self, problem, candidate, budget):
        return self._spectral_stage(problem, candidate, "stability", "spectra_stability")

    def forward_test(self, problem, candidate, budget):
        return self._spectral_stage(problem, candidate, "forward_test", "spectra_forward")

    def replicate(self, problem, candidate, budget):
        return self._spectral_stage(problem, candidate, "replication", "spectra_replication")
