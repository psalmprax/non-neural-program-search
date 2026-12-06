"""Expanded periodic crystal descriptors with exact 3-D minimum images.

The original thirteen descriptors remain first for API compatibility. New
features explicitly mark coverage/context for oxidation, magnetism, defects,
surfaces, phonons, temperature and vacancy concentration.
"""
from __future__ import annotations
import itertools
import math
from typing import Any, Mapping
import numpy as np

_ELEMENT = {
    "H": (1.008, 1, 2.20, .31, 1), "Li": (6.94, 3, .98, 1.28, 1),
    "B": (10.81, 5, 2.04, .84, 3), "C": (12.011, 6, 2.55, .76, 4),
    "N": (14.007, 7, 3.04, .71, 5), "O": (15.999, 8, 3.44, .66, 6),
    "F": (18.998, 9, 3.98, .57, 7), "Na": (22.990, 11, .93, 1.66, 1),
    "Mg": (24.305, 12, 1.31, 1.41, 2), "Al": (26.982, 13, 1.61, 1.21, 3),
    "Si": (28.085, 14, 1.90, 1.11, 4), "P": (30.974, 15, 2.19, 1.07, 5),
    "S": (32.06, 16, 2.58, 1.05, 6), "Cl": (35.45, 17, 3.16, 1.02, 7),
    "K": (39.098, 19, .82, 2.03, 1), "Ca": (40.078, 20, 1.00, 1.76, 2),
    "Ti": (47.867, 22, 1.54, 1.60, 4), "V": (50.942, 23, 1.63, 1.53, 5),
    "Cr": (51.996, 24, 1.66, 1.39, 6), "Mn": (54.938, 25, 1.55, 1.39, 7),
    "Fe": (55.845, 26, 1.83, 1.32, 8), "Co": (58.933, 27, 1.88, 1.26, 9),
    "Ni": (58.693, 28, 1.91, 1.24, 10), "Cu": (63.546, 29, 1.90, 1.32, 11),
    "Zn": (65.38, 30, 1.65, 1.22, 12), "Ga": (69.723, 31, 1.81, 1.22, 3),
    "Ge": (72.630, 32, 2.01, 1.20, 4), "As": (74.922, 33, 2.18, 1.19, 5),
    "Se": (78.971, 34, 2.55, 1.20, 6), "Br": (79.904, 35, 2.96, 1.20, 7),
    "Sr": (87.62, 38, .95, 1.95, 2), "Zr": (91.224, 40, 1.33, 1.75, 4),
    "Mo": (95.95, 42, 2.16, 1.54, 6), "Ag": (107.868, 47, 1.93, 1.45, 11),
    "Sn": (118.710, 50, 1.96, 1.39, 4), "I": (126.904, 53, 2.66, 1.39, 7),
    "Ba": (137.327, 56, .89, 2.15, 2), "W": (183.84, 74, 2.36, 1.62, 6),
    "Pt": (195.084, 78, 2.28, 1.36, 10), "Au": (196.967, 79, 2.54, 1.36, 11),
}
_FEATURES = (
    "n_atoms", "volume_per_atom", "density_g_cm3", "mean_atomic_number",
    "std_atomic_number", "mean_electronegativity", "std_electronegativity",
    "mean_covalent_radius", "mean_atomic_mass", "mean_valence_electrons",
    "mean_nearest_neighbor", "std_nearest_neighbor", "mean_coordination",
    "electronegativity_data_coverage", "valence_data_coverage",
    "mean_oxidation_state", "std_oxidation_state", "has_oxidation_state_data",
    "mean_magnetic_moment_muB", "mean_absolute_magnetic_moment_muB",
    "std_magnetic_moment_muB", "has_magnetic_moment_data",
    "defect_site_fraction", "has_defect_data", "surface_site_fraction",
    "has_surface_data", "mean_phonon_frequency_THz", "std_phonon_frequency_THz",
    "min_phonon_frequency_THz", "imaginary_phonon_mode_fraction",
    "has_phonon_data", "temperature_K", "has_temperature_data",
    "vacancy_concentration", "has_vacancy_concentration_data",
)
_FEATURE_UNITS = {
    "n_atoms":"1", "volume_per_atom":"angstrom^3/atom", "density_g_cm3":"g/cm^3",
    "mean_atomic_number":"1", "std_atomic_number":"1", "mean_electronegativity":"1",
    "std_electronegativity":"1", "mean_covalent_radius":"angstrom", "mean_atomic_mass":"u",
    "mean_valence_electrons":"electron/atom", "mean_nearest_neighbor":"angstrom",
    "std_nearest_neighbor":"angstrom", "mean_coordination":"1",
    "electronegativity_data_coverage":"fraction", "valence_data_coverage":"fraction",
    "mean_oxidation_state":"e", "std_oxidation_state":"e", "has_oxidation_state_data":"boolean",
    "mean_magnetic_moment_muB":"muB/atom", "mean_absolute_magnetic_moment_muB":"muB/atom",
    "std_magnetic_moment_muB":"muB/atom", "has_magnetic_moment_data":"boolean",
    "defect_site_fraction":"fraction", "has_defect_data":"boolean",
    "surface_site_fraction":"fraction", "has_surface_data":"boolean",
    "mean_phonon_frequency_THz":"THz", "std_phonon_frequency_THz":"THz",
    "min_phonon_frequency_THz":"THz", "imaginary_phonon_mode_fraction":"fraction",
    "has_phonon_data":"boolean", "temperature_K":"K", "has_temperature_data":"boolean",
    "vacancy_concentration":"fraction", "has_vacancy_concentration_data":"boolean",
}
_AMU_ANGSTROM3_TO_G_CM3 = 1.66053906660


def _element_data(symbol: str):
    if symbol in _ELEMENT:
        return np.asarray(_ELEMENT[symbol], dtype=float)
    try:
        from ase.data import atomic_masses, atomic_numbers, covalent_radii
        z = atomic_numbers[symbol]
        if z <= 0:
            raise KeyError(symbol)
        radius = float(covalent_radii[z])
        if not math.isfinite(radius) or radius <= 0:
            radius = 0.0
        # ASE supplies atomic mass, Z and radius; unavailable chemistry values
        # remain NaN and are represented by coverage features rather than guesses.
        return np.asarray([float(atomic_masses[z]), z, np.nan, radius, np.nan])
    except (ImportError, KeyError, IndexError, TypeError):
        raise ValueError(f"unsupported element {symbol!r}; install the materials extra for all-element data")


def _minimum_image(delta, lattice):
    """Solve the 3-D closest-vector problem with a finite singular-value bound."""
    delta = np.asarray(delta, dtype=float)
    try:
        from ase.geometry import find_mic
        _vector, distance = find_mic(delta @ lattice, cell=lattice, pbc=True)
        return float(distance)
    except ImportError:
        pass
    initial = (delta - np.rint(delta)) @ lattice
    best = float(np.linalg.norm(initial))
    sigma_min = float(np.min(np.linalg.svd(lattice, compute_uv=False)))
    if sigma_min <= 1e-10:
        raise ValueError("lattice is singular or ill-conditioned")
    radius = best / sigma_min + 1e-10
    ranges = [
        range(math.ceil(-value-radius), math.floor(-value+radius)+1)
        for value in delta
    ]
    if math.prod(len(row) for row in ranges) > 250000:
        raise ValueError("lattice is too skewed for fallback search; install ASE")
    for shift in itertools.product(*ranges):
        best = min(best, float(np.linalg.norm((delta + np.asarray(shift)) @ lattice)))
    return best


def _neighbor_descriptors(fractional, lattice, cutoff):
    count = len(fractional)
    nearest = np.full(count, np.inf, dtype=float)
    coordination = np.zeros(count, dtype=float)
    sigma_min = float(np.min(np.linalg.svd(lattice, compute_uv=False)))
    if sigma_min <= 1e-10:
        raise ValueError("lattice is singular or ill-conditioned")
    span = int(math.ceil(cutoff / sigma_min)) + 1
    translation_count = (2 * span + 1) ** 3
    if translation_count > 250000:
        try:
            from ase import Atoms
            from ase.neighborlist import neighbor_list
            atoms = Atoms(symbols=["H"] * count, scaled_positions=fractional, cell=lattice, pbc=True)
            i_rows, _j_rows, distances = neighbor_list("ijd", atoms, cutoff, self_interaction=True)
            for i, distance in zip(i_rows, distances):
                if distance > 1e-8:
                    nearest[int(i)] = min(nearest[int(i)], float(distance))
                    coordination[int(i)] += 1
            nearest[~np.isfinite(nearest)] = 0.0
            return nearest, coordination
        except ImportError as exc:
            raise ValueError("unit cell requires extensive image enumeration; install ASE") from exc
    translations = tuple(itertools.product(range(-span, span+1), repeat=3))
    for left in range(count):
        for right in range(count):
            delta = fractional[right] - fractional[left]
            for shift in translations:
                if left == right and shift == (0, 0, 0):
                    continue
                distance = float(np.linalg.norm((delta + np.asarray(shift)) @ lattice))
                if distance <= 1e-8:
                    continue
                nearest[left] = min(nearest[left], distance)
                if distance <= cutoff:
                    coordination[left] += 1
    nearest[~np.isfinite(nearest)] = 0.0
    return nearest, coordination


def _vector_metadata(structure, key, count, *, dtype=float, lower=None, upper=None):
    raw = structure.get(key)
    if raw is None:
        return None
    values = np.asarray(raw, dtype=dtype).reshape(-1)
    if values.shape != (count,):
        raise ValueError(f"{key} must contain one value per atomic site")
    if dtype is not bool and not np.isfinite(values.astype(float)).all():
        raise ValueError(f"{key} must contain finite values")
    numeric = values.astype(float)
    if lower is not None and np.any(numeric < lower):
        raise ValueError(f"{key} values must be >= {lower}")
    if upper is not None and np.any(numeric > upper):
        raise ValueError(f"{key} values must be <= {upper}")
    return values


def structure_features(structure: Mapping[str, Any]):
    if not isinstance(structure, Mapping):
        raise ValueError("each structure must be a mapping")
    species = [str(value) for value in structure.get("species", [])]
    if not species:
        raise ValueError("structure species must be non-empty")
    properties = np.vstack([_element_data(symbol) for symbol in species])
    masses, atomic_numbers, en, radii, valence = properties.T
    if np.any(~np.isfinite(masses)) or np.any(masses <= 0):
        raise ValueError("element table contains invalid atomic masses")
    lattice = np.asarray(structure.get("lattice"), dtype=float)
    fractional = np.asarray(structure.get("fractional_positions"), dtype=float)
    if lattice.shape != (3,3) or fractional.shape != (len(species),3):
        raise ValueError("lattice must be 3x3 and fractional_positions must be N x 3")
    if not np.isfinite(lattice).all() or not np.isfinite(fractional).all():
        raise ValueError("lattice and fractional coordinates must be finite")
    volume = float(abs(np.linalg.det(lattice)))
    if volume <= 1e-8:
        raise ValueError("crystal lattice must have positive non-zero volume")
    count = len(species)
    density = _AMU_ANGSTROM3_TO_G_CM3 * float(np.sum(masses)) / volume
    cutoff = float(structure.get("neighbor_cutoff_angstrom", 3.5))
    if not math.isfinite(cutoff) or cutoff <= 0:
        raise ValueError("neighbor cutoff must be positive and finite")
    nearest, coordination = _neighbor_descriptors(np.mod(fractional, 1.0), lattice, cutoff)
    en_mask, valence_mask = np.isfinite(en), np.isfinite(valence)
    en_coverage = float(np.mean(en_mask))
    valence_coverage = float(np.mean(valence_mask))
    en_mean = float(np.mean(en[en_mask])) if en_mask.any() else 0.0
    en_std = float(np.std(en[en_mask])) if en_mask.any() else 0.0
    valence_mean = float(np.mean(valence[valence_mask])) if valence_mask.any() else 0.0
    oxidation = _vector_metadata(structure,"oxidation_states",count)
    magnetic = _vector_metadata(structure,"magnetic_moments",count)
    defects = _vector_metadata(structure,"defect_labels",count,dtype=bool)
    surfaces = _vector_metadata(structure,"surface_labels",count,dtype=bool)
    phonons = structure.get("phonon_frequencies_thz")
    if phonons is not None:
        phonons = np.asarray(phonons,dtype=float).reshape(-1)
        if not len(phonons) or not np.isfinite(phonons).all():
            raise ValueError("phonon frequencies must be finite; negative values represent unstable/imaginary modes")
    temperature = structure.get("temperature_K")
    if temperature is not None:
        temperature=float(temperature)
        if not math.isfinite(temperature) or temperature < 0:
            raise ValueError("temperature_K must be finite and non-negative")
    occupancies = _vector_metadata(structure, "site_occupancies", count, lower=0.0, upper=1.0)
    vacancy = structure.get("vacancy_concentration")
    if vacancy is None and occupancies is not None:
        vacancy = float(np.mean(1.0 - occupancies.astype(float)))
    if vacancy is not None:
        vacancy=float(vacancy)
        if not math.isfinite(vacancy) or not 0 <= vacancy <= 1:
            raise ValueError("vacancy_concentration must be in [0,1]")
    values = np.asarray([
        float(count), volume/count, density,
        float(np.mean(atomic_numbers)), float(np.std(atomic_numbers)),
        en_mean, en_std, float(np.mean(radii)), float(np.mean(masses)), valence_mean,
        float(np.mean(nearest)), float(np.std(nearest)), float(np.mean(coordination)),
        en_coverage, valence_coverage,
        float(np.mean(oxidation)) if oxidation is not None else 0.0,
        float(np.std(oxidation)) if oxidation is not None else 0.0, float(oxidation is not None),
        float(np.mean(magnetic)) if magnetic is not None else 0.0,
        float(np.mean(np.abs(magnetic))) if magnetic is not None else 0.0,
        float(np.std(magnetic)) if magnetic is not None else 0.0, float(magnetic is not None),
        float(np.mean(defects)) if defects is not None else 0.0, float(defects is not None),
        float(np.mean(surfaces)) if surfaces is not None else 0.0, float(surfaces is not None),
        float(np.mean(phonons)) if phonons is not None else 0.0,
        float(np.std(phonons)) if phonons is not None else 0.0,
        float(np.min(phonons)) if phonons is not None else 0.0,
        float(np.mean(phonons < 0)) if phonons is not None else 0.0,
        float(phonons is not None),
        float(temperature or 0.0), float(temperature is not None),
        float(vacancy or 0.0), float(vacancy is not None),
    ], dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("structure descriptors are not finite")
    return values



def referee_structure_features(structure: Mapping[str, Any]):
    """Recompute periodic-neighbour descriptors through ASE's independent neighbor list.

    The remaining composition/metadata fields use the same sourced element
    tables, but the geometry path is independent of the proposer. When ASE is
    unavailable, the tested exact lattice-enumeration routine is the fallback.
    """
    base = structure_features(structure).copy()
    try:
        from ase import Atoms
        from ase.neighborlist import neighbor_list
    except ImportError:
        return base
    species = [str(value) for value in structure["species"]]
    lattice = np.asarray(structure["lattice"], dtype=float)
    fractional = np.mod(np.asarray(structure["fractional_positions"], dtype=float), 1.0)
    cutoff = float(structure.get("neighbor_cutoff_angstrom", 3.5))
    atoms = Atoms(symbols=species, scaled_positions=fractional, cell=lattice, pbc=True)
    i_rows, j_rows, distances = neighbor_list("ijd", atoms, cutoff, self_interaction=True)
    nearest = np.full(len(species), np.inf, dtype=float)
    coordination = np.zeros(len(species), dtype=float)
    for left, right, distance in zip(i_rows, j_rows, distances):
        distance = float(distance)
        if distance <= 1e-8:
            continue
        nearest[int(left)] = min(nearest[int(left)], distance)
        if distance <= cutoff:
            coordination[int(left)] += 1.0
    nearest[~np.isfinite(nearest)] = 0.0
    base[10] = float(np.mean(nearest))
    base[11] = float(np.std(nearest))
    base[12] = float(np.mean(coordination))
    return base
