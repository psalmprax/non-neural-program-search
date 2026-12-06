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
        max_energy_uncertainty_eV:float|None=None) -> dict[str,Any]:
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
        imaginary=[v for v in frequencies if v < -1e-6]
        if len(imaginary)!=1:
            return {"status":"INVALID","reason":"TS must have exactly one imaginary vibrational frequency",
                    "imaginary_mode_count":len(imaginary)}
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


def run_ase_neb_path(images,calculator_factory,*,fmax=0.05,max_steps=300,
        spring_eV_per_angstrom2=0.1,climb=True):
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
    return {"backend":"ASE-NEB","energies_eV":energies,
        "reactant_energy_eV":energies[0],"product_energy_eV":energies[-1],
        "path_barrier_estimate_eV":energies[saddle]-energies[0],
        "reaction_energy_estimate_eV":energies[-1]-energies[0],
        "highest_image_index":saddle,"converged":converged,
        "transition_state_verified":False,
        "verification_required":"refine highest image and calculate a Hessian with exactly one imaginary mode"}
