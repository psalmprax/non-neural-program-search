"""Provenance-preserving bridge to researcher-supplied ASE calculators."""
from __future__ import annotations
import math
from typing import Any, Mapping
import numpy as np

_EV_A3_TO_GPA = 160.21766208


def evaluate_structure_with_ase(atoms, calculator, *, provenance: Mapping[str, Any],
                                electronic_converged: bool,
                                force_convergence_threshold_eV_per_angstrom: float = 0.03):
    try:
        from ase import Atoms
        from ase.calculators.calculator import Calculator
    except ImportError as exc:
        raise RuntimeError("ASE calculator integration requires the materials extra") from exc
    if not isinstance(atoms, Atoms):
        raise TypeError("atoms must be an ASE Atoms object")
    if not isinstance(calculator, Calculator):
        if not all(hasattr(calculator, method) for method in ("get_potential_energy", "get_forces")):
            raise TypeError("calculator must implement the ASE calculator API")
    required = ("engine", "engine_version", "method", "parameters", "source")
    if not isinstance(provenance, Mapping) or any(
        key not in provenance or provenance[key] in (None, "") for key in required
    ):
        raise ValueError("calculation provenance requires engine/version/method/parameters/source")
    threshold = float(force_convergence_threshold_eV_per_angstrom)
    if not math.isfinite(threshold) or threshold <= 0:
        raise ValueError("force convergence threshold must be positive and finite")
    structure = atoms.copy()
    structure.calc = calculator
    energy = float(structure.get_potential_energy())
    forces = np.asarray(structure.get_forces(), dtype=float)
    if not math.isfinite(energy) or forces.shape != (len(structure), 3) or not np.isfinite(forces).all():
        raise ValueError("ASE calculator returned invalid energy or forces")
    maximum_force = float(np.max(np.linalg.norm(forces, axis=1)))
    stress_gpa = None
    try:
        stress = np.asarray(structure.get_stress(), dtype=float)
        if stress.shape == (6,) and np.isfinite(stress).all():
            stress_gpa = (stress * _EV_A3_TO_GPA).tolist()
    except Exception:
        pass
    return {
        "energy_eV": energy, "energy_per_atom_eV": energy / len(structure),
        "forces_eV_per_angstrom": forces.tolist(), "max_force_eV_per_angstrom": maximum_force,
        "stress_GPa_voigt": stress_gpa, "electronic_converged": bool(electronic_converged),
        "geometry_force_converged": maximum_force <= threshold,
        "force_threshold_eV_per_angstrom": threshold, "provenance": dict(provenance),
        "units": {"energy": "eV", "force": "eV/angstrom", "stress": "GPa"},
    }
