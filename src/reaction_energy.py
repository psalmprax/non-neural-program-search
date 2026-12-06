"""Geometry-aware validation of externally computed reaction energy evidence.

NNPS does not fabricate quantum-chemistry energies. A valid TS record includes
atom-ordered geometries, converged reactant/TS/product energies at one declared
level of theory, low TS residual force and exactly one imaginary mode. Energy
kind is explicit: electronic energy is not mislabeled as a free-energy barrier.
ASE NEB reports an approximate path only, never a TS certificate.
"""
from __future__ import annotations
import math
from typing import Any, Mapping, Sequence

_REQUIRED=("engine","engine_version","method","basis_set","dispersion","solvent_model",
          "solvent","temperature_K","charge","multiplicity","energy_kind")


def _number(value,name):
    result=float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def _geometry_signature(item,role):
    geometry=item.get("geometry")
    if not isinstance(geometry,Mapping):
        raise ValueError(f"{role}.geometry is required")
    symbols=geometry.get("symbols")
    positions=geometry.get("positions_angstrom")
    maps=geometry.get("atom_map_ids")
    if not isinstance(symbols,(list,tuple)) or not symbols or any(
        not isinstance(value,str) or not value.strip() for value in symbols
    ):
        raise ValueError(f"{role}.geometry.symbols must be non-empty element labels")
    try:
        coords=[[float(value) for value in row] for row in positions]
    except (TypeError,ValueError):
        raise ValueError(f"{role}.geometry.positions_angstrom must be an N x 3 array")
    if len(coords)!=len(symbols) or any(len(row)!=3 for row in coords):
        raise ValueError(f"{role}.geometry positions must have shape (N,3)")
    if any(not math.isfinite(value) for row in coords for value in row):
        raise ValueError(f"{role}.geometry coordinates must be finite")
    if not isinstance(maps,(list,tuple)) or len(maps)!=len(symbols):
        raise ValueError(f"{role}.geometry.atom_map_ids must identify every atom")
    maps=tuple(int(value) for value in maps)
    if len(set(maps))!=len(maps):
        raise ValueError(f"{role}.geometry.atom_map_ids must be unique")
    return tuple(symbols),maps


def validate_reaction_energy_evidence(record:Mapping[str,Any], *,
        conditions:Mapping[str,Any]|None=None,
        max_transition_state_force_eV_per_angstrom:float=0.03,
        max_energy_uncertainty_eV:float|None=None,
        imaginary_frequency_threshold_cm1:float=20.0) -> dict[str,Any]:
    if not isinstance(record,Mapping):
        return {"status":"UNRESOLVED","reason":"external energy record is missing or malformed"}
    missing=[key for key in _REQUIRED if key not in record]
    for role in ("reactant","transition_state","product"):
        if not isinstance(record.get(role),Mapping):
            missing.append(f"{role} record")
    if missing:
        return {"status":"UNRESOLVED","reason":f"missing required fields: {', '.join(missing)}"}
    try:
        signatures={}
        energies={}
        for role in ("reactant","transition_state","product"):
            item=record[role]
            signatures[role]=_geometry_signature(item,role)
            if item.get("converged") is not True:
                return {"status":"INVALID","reason":f"{role} calculation is not marked converged"}
            energies[role]=_number(item["energy_eV"],f"{role}.energy_eV")
        if signatures["reactant"]!=signatures["transition_state"] or signatures["reactant"]!=signatures["product"]:
            return {"status":"INVALID","reason":"reactant, TS and product geometries do not share atom order/maps"}
        energy_kind=str(record["energy_kind"]).lower()
        if energy_kind not in {"electronic_energy","enthalpy","gibbs_free_energy"}:
            raise ValueError("energy_kind must be electronic_energy, enthalpy or gibbs_free_energy")
        temperature=_number(record["temperature_K"],"temperature_K")
        if temperature<=0:
            raise ValueError("temperature_K must be positive")
        if isinstance(record["charge"],bool) or int(record["charge"])!=record["charge"]:
            raise ValueError("charge must be an integer")
        if isinstance(record["multiplicity"],bool) or int(record["multiplicity"])!=record["multiplicity"] or int(record["multiplicity"])<1:
            raise ValueError("multiplicity must be a positive integer")
        force=_number(record["transition_state"]["max_force_eV_per_angstrom"],"transition_state.max_force_eV_per_angstrom")
        frequencies=[_number(v,"transition_state.frequency_cm1") for v in record["transition_state"].get("frequencies_cm1",[])]
        imaginary_threshold=_number(imaginary_frequency_threshold_cm1,"imaginary_frequency_threshold_cm1")
        if imaginary_threshold <= 0:
            raise ValueError("imaginary_frequency_threshold_cm1 must be positive")
        # Small negative modes around zero are numerical translation/rotation noise,
        # not chemically meaningful reaction-coordinate modes.
        imaginary=[v for v in frequencies if v < -imaginary_threshold]
        if len(imaginary)!=1:
            return {"status":"INVALID","reason":"TS must have exactly one imaginary vibrational frequency below the numerical-noise threshold",
                    "imaginary_mode_count":len(imaginary),"imaginary_frequency_threshold_cm1":imaginary_threshold}
        if force<0 or force>max_transition_state_force_eV_per_angstrom:
            return {"status":"INVALID","reason":"TS residual force exceeds threshold","max_force_eV_per_angstrom":force}
        uncertainty=_number(record.get("barrier_uncertainty_eV",0.0),"barrier_uncertainty_eV")
        if uncertainty<0:
            raise ValueError("barrier uncertainty must be non-negative")
        if max_energy_uncertainty_eV is not None and uncertainty>max_energy_uncertainty_eV:
            return {"status":"INVALID","reason":"barrier uncertainty exceeds configured threshold"}
        if not str(record.get("provenance","")).strip():
            return {"status":"UNRESOLVED","reason":"calculation provenance is missing"}
        if conditions:
            temp=conditions.get("temperature_K")
            if temp is not None and abs(temperature-float(temp))>1e-6:
                return {"status":"INVALID","reason":"calculation temperature differs from reaction conditions"}
            solvent=conditions.get("solvent")
            if solvent is not None and str(solvent).lower()!=str(record["solvent"]).lower():
                return {"status":"INVALID","reason":"calculation solvent differs from reaction conditions"}
            for key,field in (("charge","charge"),("multiplicity","multiplicity")):
                if conditions.get(key) is not None and int(conditions[key])!=int(record[field]):
                    return {"status":"INVALID","reason":f"calculation {key} differs from reaction conditions"}
            if conditions.get("energy_kind") is not None and str(conditions["energy_kind"]).lower()!=energy_kind:
                return {"status":"INVALID","reason":"calculation energy kind differs from requested evidence"}
            environment_keys=("pH","pressure_bar","electrochemical_potential_V",
                              "photon_energy_eV","catalysts","atmosphere","electrode","light_source")
            expected_environment={key:conditions[key] for key in environment_keys if key in conditions}
            if expected_environment:
                actual_environment=record.get("reaction_conditions")
                if not isinstance(actual_environment,Mapping):
                    return {"status":"UNRESOLVED","reason":"external QM evidence omits condition-specific environment metadata"}
                for key,expected in expected_environment.items():
                    if key not in actual_environment:
                        return {"status":"UNRESOLVED","reason":f"external QM evidence omits reaction condition {key}"}
                    actual=actual_environment[key]
                    if isinstance(expected,(int,float)) and isinstance(actual,(int,float)):
                        if abs(float(actual)-float(expected))>1e-8:
                            return {"status":"INVALID","reason":f"QM condition {key} differs from declared reaction conditions"}
                    elif actual!=expected:
                        return {"status":"INVALID","reason":f"QM condition {key} differs from declared reaction conditions"}
        barrier=energies["transition_state"]-energies["reactant"]
        reaction=energies["product"]-energies["reactant"]
        if barrier < -max(uncertainty,1e-6):
            return {"status":"INVALID","reason":"TS energy lies below reactant beyond stated uncertainty"}
        result={
            "status":"VALID","engine":str(record["engine"]),"engine_version":str(record["engine_version"]),
            "method":str(record["method"]),"basis_set":str(record["basis_set"]),
            "dispersion":str(record["dispersion"]),"solvent_model":str(record["solvent_model"]),
            "solvent":str(record["solvent"]),"temperature_K":temperature,
            "charge":int(record["charge"]),"multiplicity":int(record["multiplicity"]),
            "energy_kind":energy_kind,"atom_count":len(signatures["reactant"][0]),
            "activation_barrier_eV":barrier,"activation_barrier_uncertainty_eV":uncertainty,
            "reaction_energy_eV":reaction,"imaginary_frequency_cm1":imaginary[0],
            "max_force_eV_per_angstrom":force,"geometry_atom_order_verified":True,
            "provenance":str(record["provenance"]),
        }
        if energy_kind=="gibbs_free_energy":
            result["activation_free_energy_eV"]=barrier
            result["reaction_free_energy_eV"]=reaction
        return result
    except (KeyError,TypeError,ValueError,OverflowError) as exc:
        return {"status":"UNRESOLVED","reason":f"malformed external energy evidence: {exc}"}


def validate_reaction_energy_path(records:Sequence[Mapping[str,Any]]|None, *,
        expected_steps:int,conditions:Mapping[str,Any]|None=None,
        continuity_tolerance_eV:float=0.05) -> dict[str,Any]:
    if not records or len(records)!=expected_steps:
        return {"status":"UNRESOLVED","reason":"one external energy triplet is required per reaction step"}
    results=[validate_reaction_energy_evidence(row,conditions=conditions) for row in records]
    if any(row["status"]!="VALID" for row in results):
        status="INVALID" if any(row["status"]=="INVALID" for row in results) else "UNRESOLVED"
        return {"status":status,"steps":results,"reason":"one or more energy triplets did not pass"}
    signatures={(r["engine"],r["engine_version"],r["method"],r["basis_set"],r["dispersion"],
        r["solvent_model"],r["solvent"],r["temperature_K"],r["charge"],r["multiplicity"],r["energy_kind"])
        for r in results}
    if len(signatures)!=1:
        return {"status":"INVALID","steps":results,"reason":"path steps use inconsistent quantum-chemistry settings"}
    for index in range(len(records)-1):
        left=records[index]["product"]
        right=records[index+1]["reactant"]
        left_sig=_geometry_signature(left,f"step{index}.product")
        right_sig=_geometry_signature(right,f"step{index+1}.reactant")
        if left_sig!=right_sig:
            return {"status":"INVALID","steps":results,"reason":f"atom order/map discontinuity between steps {index} and {index+1}"}
        left_e=float(left["energy_eV"]); right_e=float(right["energy_eV"])
        if abs(left_e-right_e)>continuity_tolerance_eV:
            return {"status":"INVALID","steps":results,"reason":f"energy discontinuity between steps {index} and {index+1}"}
    total=float(records[-1]["product"]["energy_eV"])-float(records[0]["reactant"]["energy_eV"])
    output={
        "status":"VALID","steps":results,"total_reaction_energy_eV":total,
        "maximum_activation_barrier_eV":max(row["activation_barrier_eV"] for row in results),
        "total_barrier_uncertainty_eV":math.sqrt(sum(row["activation_barrier_uncertainty_eV"]**2 for row in results)),
        "energy_kind":results[0]["energy_kind"],
    }
    if results[0]["energy_kind"]=="gibbs_free_energy":
        output["total_reaction_free_energy_eV"]=total
    return output


def refine_ase_neb_transition_state(images, calculator_factory, *,
        fmax=0.03, max_steps=500, initial_displacement_angstrom=0.01,
        vibration_delta_angstrom=0.01, vibration_nfree=2,
        imaginary_frequency_threshold_cm1=20.0,
        min_reaction_mode_overlap=0.1):
    """Refine the highest NEB image with ASE's dimer method and certify its Hessian.

    The NEB tangent seeds the dimer's minimum-mode search. Certification requires
    optimizer convergence, a small residual force, exactly one significant
    imaginary harmonic mode, and alignment of that mode with the NEB reaction
    coordinate. The returned Atoms object is provided for subsequent energy
    records; callers must still validate converged endpoint geometries.
    """
    try:
        import numpy as np
        import os
        import tempfile
        from ase.mep import DimerControl, MinModeAtoms, MinModeTranslate
        from ase.vibrations import Vibrations
    except ImportError as exc:
        raise RuntimeError("ASE dimer and Hessian refinement requires the materials extra") from exc
    if len(images) < 3:
        raise ValueError("transition-state refinement requires at least three optimized NEB images")
    threshold = float(fmax)
    steps = int(max_steps)
    displacement = float(initial_displacement_angstrom)
    delta = float(vibration_delta_angstrom)
    imaginary_cutoff = float(imaginary_frequency_threshold_cm1)
    overlap_cutoff = float(min_reaction_mode_overlap)
    if not all(math.isfinite(value) for value in (threshold, displacement, delta, imaginary_cutoff, overlap_cutoff)):
        raise ValueError("TS refinement tolerances must be finite")
    if threshold <= 0 or steps < 1 or displacement <= 0 or delta <= 0 or imaginary_cutoff <= 0:
        raise ValueError("TS refinement limits and tolerances must be positive")
    if not 0 <= overlap_cutoff <= 1:
        raise ValueError("min_reaction_mode_overlap must be in [0,1]")

    prepared = [image.copy() for image in images]
    numbers = prepared[0].get_atomic_numbers()
    for image in prepared:
        if len(image) != len(prepared[0]) or (image.get_atomic_numbers() != numbers).any():
            raise ValueError("TS refinement images require identical atom order and composition")
    energies = []
    for image in prepared:
        image.calc = calculator_factory()
        energy = float(image.get_potential_energy())
        if not math.isfinite(energy):
            raise ValueError("NEB image has non-finite energy")
        energies.append(energy)
    saddle_index = max(range(1, len(energies) - 1), key=lambda index: energies[index])
    tangent = prepared[saddle_index + 1].get_positions() - prepared[saddle_index - 1].get_positions()
    tangent = np.asarray(tangent, dtype=float)
    tangent_norm = float(np.linalg.norm(tangent))
    if tangent_norm <= 1e-12:
        tangent = prepared[saddle_index + 1].get_positions() - prepared[saddle_index].get_positions()
        tangent_norm = float(np.linalg.norm(tangent))
    if tangent_norm <= 1e-12:
        raise ValueError("NEB images do not define a usable reaction-coordinate tangent")
    tangent /= tangent_norm

    seed = prepared[saddle_index].copy()
    seed.calc = calculator_factory()
    control = DimerControl(
        initial_eigenmode_method="displacement",
        displacement_method="vector",
        logfile=None,
        eigenmode_logfile=None,
    )
    dimer_atoms = MinModeAtoms(seed, control, eigenmodes=[tangent])
    dimer_atoms.displace(displacement_vector=(tangent * displacement).tolist())
    optimizer = MinModeTranslate(dimer_atoms, trajectory=None, logfile=None)
    converged = bool(optimizer.run(fmax=threshold, steps=steps))
    refined = seed.copy()
    refined.set_positions(dimer_atoms.get_positions())
    refined.calc = calculator_factory()
    forces = np.asarray(refined.get_forces(), dtype=float)
    if forces.shape != (len(refined), 3) or not np.isfinite(forces).all():
        raise ValueError("TS refinement calculator returned invalid forces")
    max_force = float(np.max(np.linalg.norm(forces, axis=1)))
    energy = float(refined.get_potential_energy())

    with tempfile.TemporaryDirectory(prefix="nnps-ts-hessian-") as workdir:
        vibration = Vibrations(
            refined, name=os.path.join(workdir, "transition-state"),
            delta=delta, nfree=int(vibration_nfree),
        )
        try:
            vibration.run()
            raw_frequencies = np.asarray(vibration.get_frequencies())
            vibration_data = vibration.get_vibrations()
            _, modes = vibration_data.get_energies_and_modes(all_atoms=True)
            # ASE stores an imaginary harmonic frequency in the imaginary part
            # of a complex value; convert it to the negative cm^-1 convention
            # used by NNPS' external TS evidence validator.
            frequencies = np.asarray([
                -abs(float(value.imag)) if abs(float(value.imag)) > 1e-8
                else float(value.real)
                for value in raw_frequencies
            ], dtype=float)
        finally:
            vibration.clean()
    if not np.isfinite(frequencies).all():
        raise ValueError("ASE Hessian returned non-finite vibrational frequencies")
    imaginary_indices = [index for index, value in enumerate(frequencies)
                         if value < -imaginary_cutoff]
    mode_overlap = None
    if len(imaginary_indices) == 1:
        mode = np.asarray(modes[imaginary_indices[0]], dtype=float).reshape(-1)
        tangent_flat = tangent.reshape(-1)
        mode_norm = float(np.linalg.norm(mode))
        if mode_norm > 1e-12:
            mode_overlap = abs(float(np.dot(mode, tangent_flat))) / (
                mode_norm * float(np.linalg.norm(tangent_flat))
            )
    status = "VALID"
    reason = "dimer refinement converged and Hessian has one reaction-coordinate imaginary mode"
    if not converged:
        status, reason = "UNRESOLVED", "ASE dimer refinement did not converge"
    elif max_force > threshold:
        status, reason = "UNRESOLVED", "refined TS residual force exceeds the configured threshold"
    elif len(imaginary_indices) != 1:
        status, reason = "INVALID", "refined geometry does not have exactly one significant imaginary mode"
    elif mode_overlap is None or mode_overlap < overlap_cutoff:
        status, reason = "INVALID", "imaginary mode is not sufficiently aligned with the NEB reaction coordinate"
    return {
        "status": status,
        "reason": reason,
        "transition_state_verified": status == "VALID",
        "highest_neb_image_index": saddle_index,
        "neb_highest_image_energy_eV": energies[saddle_index],
        "refined_energy_eV": energy,
        "dimer_converged": converged,
        "max_force_eV_per_angstrom": max_force,
        "force_threshold_eV_per_angstrom": threshold,
        "frequencies_cm1": frequencies.tolist(),
        "imaginary_mode_count": len(imaginary_indices),
        "imaginary_frequencies_cm1": [float(frequencies[index]) for index in imaginary_indices],
        "imaginary_mode_neb_overlap": mode_overlap,
        "atoms": refined,
    }


def _ase_harmonic_frequencies(atoms, calculator_factory, *, delta_angstrom, nfree):
    """Finite-difference endpoint Hessian; return signed cm^-1 frequencies."""
    import os
    import tempfile
    import numpy as np
    from ase.vibrations import Vibrations

    structure = atoms.copy()
    structure.calc = calculator_factory()
    with tempfile.TemporaryDirectory(prefix="nnps-endpoint-hessian-") as workdir:
        vibration = Vibrations(
            structure, name=os.path.join(workdir, "endpoint"),
            delta=float(delta_angstrom), nfree=int(nfree),
        )
        try:
            vibration.run()
            raw = np.asarray(vibration.get_frequencies())
        finally:
            vibration.clean()
    if not np.isfinite(raw).all():
        raise ValueError("ASE endpoint Hessian returned non-finite vibrational frequencies")
    return [
        -abs(float(value.imag)) if abs(float(value.imag)) > 1e-8 else float(value.real)
        for value in raw
    ]


def _ase_transition_state_energy_record(reactant, transition_state, product, *,
        calculator_factory, provenance, atom_map_ids,
        endpoint_force_threshold_eV_per_angstrom,
        transition_state_force_threshold_eV_per_angstrom,
        endpoint_vibration_delta_angstrom=0.01,
        vibration_nfree=2,
        imaginary_frequency_threshold_cm1=20.0):
    import numpy as np
    required = ("engine", "engine_version", "method", "basis_set", "dispersion",
                "solvent_model", "solvent", "temperature_K", "charge",
                "multiplicity", "energy_kind", "electronic_converged", "provenance")
    if not isinstance(provenance, Mapping) or any(
        key not in provenance or provenance[key] in (None, "") for key in required
    ):
        return {"status": "UNRESOLVED", "reason": "transition_state_provenance must declare the full engine/theory/environment record"}
    if str(provenance["energy_kind"]).lower() != "electronic_energy":
        return {"status": "UNRESOLVED", "reason": "ASE calculator total energies are electronic/potential energies; thermal corrections are not inferred"}
    if provenance["electronic_converged"] is not True:
        return {"status": "UNRESOLVED", "reason": "the external calculator has not independently confirmed electronic convergence"}
    symbols = reactant.get_chemical_symbols()
    maps = list(atom_map_ids) if atom_map_ids is not None else list(range(1, len(symbols) + 1))
    if len(maps) != len(symbols) or len(set(int(value) for value in maps)) != len(maps):
        return {"status": "INVALID", "reason": "atom_map_ids must uniquely identify every atom"}
    maps = [int(value) for value in maps]

    def role_record(atoms, force_limit, role):
        atoms = atoms.copy()
        atoms.calc = calculator_factory()
        try:
            energy = float(atoms.get_potential_energy())
            forces = np.asarray(atoms.get_forces(), dtype=float)
        except Exception as exc:
            raise ValueError(f"{role} endpoint/calculator evaluation failed: {exc}") from exc
        if not math.isfinite(energy) or forces.shape != (len(atoms), 3) or not np.isfinite(forces).all():
            raise ValueError(f"{role} endpoint returned non-finite energy or force values")
        maximum = float(np.max(np.linalg.norm(forces, axis=1)))
        frequencies = _ase_harmonic_frequencies(
            atoms, calculator_factory, delta_angstrom=endpoint_vibration_delta_angstrom,
            nfree=vibration_nfree,
        )
        endpoint_imaginary = [
            value for value in frequencies if value < -float(imaginary_frequency_threshold_cm1)
        ]
        geometry = {
            "symbols": atoms.get_chemical_symbols(),
            "positions_angstrom": atoms.get_positions().tolist(),
            "atom_map_ids": maps,
        }
        return {
            "energy_eV": energy,
            "converged": (
                bool(provenance["electronic_converged"]) and maximum <= force_limit
                and not endpoint_imaginary
            ),
            "max_force_eV_per_angstrom": maximum,
            "frequencies_cm1": frequencies,
            "imaginary_frequencies_cm1": endpoint_imaginary,
            "geometry": geometry,
        }

    try:
        reactant_row = role_record(reactant, endpoint_force_threshold_eV_per_angstrom, "reactant")
        product_row = role_record(product, endpoint_force_threshold_eV_per_angstrom, "product")
        ts_force = float(np.max(np.linalg.norm(transition_state.get_forces(), axis=1)))
        ts_row = {
            "energy_eV": float(transition_state.get_potential_energy()),
            "converged": ts_force <= transition_state_force_threshold_eV_per_angstrom,
            "max_force_eV_per_angstrom": ts_force,
            "frequencies_cm1": provenance["_frequencies_cm1"],
            "geometry": {
                "symbols": transition_state.get_chemical_symbols(),
                "positions_angstrom": transition_state.get_positions().tolist(),
                "atom_map_ids": maps,
            },
        }
        record = {key: provenance[key] for key in required if key != "provenance"}
        record["provenance"] = str(provenance["provenance"])
        record.update({
            "reactant": reactant_row, "transition_state": ts_row, "product": product_row,
            "barrier_uncertainty_eV": float(provenance.get("barrier_uncertainty_eV", 0.0)),
        })
        evidence = validate_reaction_energy_evidence(
            record, imaginary_frequency_threshold_cm1=imaginary_frequency_threshold_cm1
        )
        evidence["record"] = record
        evidence["endpoint_max_force_eV_per_angstrom"] = max(
            reactant_row["max_force_eV_per_angstrom"], product_row["max_force_eV_per_angstrom"]
        )
        return evidence
    except (TypeError, ValueError, KeyError) as exc:
        return {"status": "UNRESOLVED", "reason": str(exc)}


def run_ase_neb_path(images,calculator_factory,*,fmax=0.05,max_steps=300,
        spring_eV_per_angstrom2=0.1,climb=True,certify_transition_state=False,
        transition_state_provenance=None,atom_map_ids=None,
        transition_state_fmax=0.03,transition_state_max_steps=500,
        vibration_delta_angstrom=0.01,vibration_nfree=2,
        imaginary_frequency_threshold_cm1=20.0,min_reaction_mode_overlap=0.1,
        endpoint_force_threshold_eV_per_angstrom=0.03,
        endpoint_vibration_delta_angstrom=None):
    """Run climbing-image NEB as an approximate path profile, not a TS proof."""
    try:
        from ase.mep import NEB
        from ase.optimize import FIRE
    except ImportError as exc:
        raise RuntimeError("ASE NEB requires the materials extra") from exc
    if len(images)<3:
        raise ValueError("NEB requires reactant, intermediate image(s), and product")
    prepared=[image.copy() for image in images]
    numbers=prepared[0].get_atomic_numbers()
    for image in prepared:
        if len(image)!=len(prepared[0]) or (image.get_atomic_numbers()!=numbers).any():
            raise ValueError("NEB images need identical atom ordering and composition")
        image.calc=calculator_factory()
    neb=NEB(prepared,k=float(spring_eV_per_angstrom2),climb=bool(climb))
    neb.interpolate(method="idpp")
    optimizer=FIRE(neb,logfile=None)
    converged=bool(optimizer.run(fmax=float(fmax),steps=int(max_steps)))
    energies=[float(image.get_potential_energy()) for image in prepared]
    if not all(math.isfinite(value) for value in energies):
        raise ValueError("NEB returned non-finite energies")
    saddle=max(range(1,len(energies)-1),key=lambda index:energies[index])
    result = {"backend":"ASE-NEB","energies_eV":energies,
        "reactant_energy_eV":energies[0],"product_energy_eV":energies[-1],
        "path_barrier_estimate_eV":energies[saddle]-energies[0],
        "reaction_energy_estimate_eV":energies[-1]-energies[0],
        "highest_image_index":saddle,"converged":converged,
        "transition_state_verified":False,
        "verification_required":"converged dimer refinement, endpoint minima, finite-difference Hessian, one significant imaginary mode aligned with the path tangent, and matching calculation provenance"}
    if certify_transition_state:
        if not converged:
            result["transition_state_evidence"] = {
                "status": "UNRESOLVED", "reason": "NEB path did not converge; TS refinement is not certified"
            }
        else:
            refined = refine_ase_neb_transition_state(
                prepared, calculator_factory, fmax=transition_state_fmax,
                max_steps=transition_state_max_steps,
                vibration_delta_angstrom=vibration_delta_angstrom,
                vibration_nfree=vibration_nfree,
                imaginary_frequency_threshold_cm1=imaginary_frequency_threshold_cm1,
                min_reaction_mode_overlap=min_reaction_mode_overlap,
            )
            result["transition_state_refinement"] = {
                key: value for key, value in refined.items() if key != "atoms"
            }
            if refined["transition_state_verified"]:
                provenance = dict(transition_state_provenance or {})
                provenance["_frequencies_cm1"] = refined["frequencies_cm1"]
                evidence = _ase_transition_state_energy_record(
                    prepared[0], refined["atoms"], prepared[-1],
                    calculator_factory=calculator_factory,
                    provenance=provenance, atom_map_ids=atom_map_ids,
                    endpoint_force_threshold_eV_per_angstrom=endpoint_force_threshold_eV_per_angstrom,
                    transition_state_force_threshold_eV_per_angstrom=transition_state_fmax,
                    endpoint_vibration_delta_angstrom=(
                        vibration_delta_angstrom if endpoint_vibration_delta_angstrom is None
                        else endpoint_vibration_delta_angstrom
                    ),
                    vibration_nfree=vibration_nfree,
                    imaginary_frequency_threshold_cm1=imaginary_frequency_threshold_cm1,
                )
                result["transition_state_evidence"] = {
                    key: value for key, value in evidence.items() if key != "record"
                }
                if evidence.get("status") == "VALID":
                    result["transition_state_verified"] = True
                    result["transition_state_energy_record"] = evidence["record"]
            else:
                result["transition_state_evidence"] = {
                    "status": refined["status"], "reason": refined["reason"]
                }
    return result
