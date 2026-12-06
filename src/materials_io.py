"""CIF/POSCAR crystal ingestion via ASE into an explicit NNPS schema."""
from __future__ import annotations
from io import StringIO
from typing import Any, Mapping
import numpy as np


def _ase_read():
    try:
        from ase.io import read
    except ImportError as exc:
        raise RuntimeError("CIF/POSCAR parsing requires the materials extra (ASE)") from exc
    return read


def crystal_to_sample(atoms, *, metadata: Mapping[str, Any] | None = None) -> dict[str, Any]:
    if atoms is None or len(atoms) == 0:
        raise ValueError("crystal structure must contain at least one site")
    cell = np.asarray(atoms.cell.array, dtype=float)
    if cell.shape != (3, 3) or abs(float(np.linalg.det(cell))) <= 1e-10:
        raise ValueError("crystal structure must have a non-singular 3-D cell")
    if not bool(np.all(atoms.pbc)):
        raise ValueError("periodic crystal input must be periodic in all three dimensions")
    result = {
        "species": atoms.get_chemical_symbols(),
        "fractional_positions": np.asarray(atoms.get_scaled_positions(wrap=True), dtype=float).tolist(),
        "lattice": cell.tolist(), "pbc": [True, True, True], "source_format": None,
    }
    arrays = getattr(atoms, "arrays", {})
    for moment_key in ("initial_magmoms", "magmoms"):
        if moment_key in arrays:
            moments = np.asarray(arrays[moment_key], dtype=float)
            if moments.ndim == 1 and moments.shape == (len(atoms),) and np.isfinite(moments).all():
                result["magnetic_moments"] = moments.tolist()
                break
    for key in ("oxidation_states", "defect_labels", "surface_labels", "occupancy"):
        if key in arrays:
            values = np.asarray(arrays[key]).reshape(-1)
            if len(values) == len(atoms):
                result[key if key != "occupancy" else "site_occupancies"] = values.tolist()
    if metadata:
        result.update(dict(metadata))
    return result


def read_crystal_text(text: str, *, format: str) -> dict[str, Any]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("crystal text must be non-empty")
    fmt = str(format).strip().lower()
    if fmt in {"poscar", "vasp"}:
        fmt = "vasp"
    elif fmt != "cif":
        raise ValueError("crystal format must be cif or poscar")
    try:
        atoms = _ase_read()(StringIO(text), format=fmt)
    except Exception as exc:
        raise ValueError(f"ASE could not parse {fmt.upper()} structure: {exc}") from exc
    sample = crystal_to_sample(atoms)
    sample["source_format"] = fmt
    return sample
