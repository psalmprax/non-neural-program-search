"""Lean-check the arithmetic implication of a verified RDTE V cut dual.

The input tensor rank theorem and planar price intervals are NOT formalized
by this module. The checker proves the finite natural-number inequalities
conditional on the cut capacity premises.
"""
from .gico import verify_bound, _cross
from .lean_identity import _check


def render_dual(points,edges,shape,values,certificate,pin):
    if not verify_bound(points,edges,shape,values,certificate,pin):
        raise ValueError("invalid pinned cut certificate")
    es=certificate["edges"]
    names=[f"b{i}" for i in range(len(es))]
    def total(terms):
        return " + ".join(terms) or "0"
    premises=[]
    for i,(cut,d) in enumerate(certificate["cuts"]):
        if certificate["weights"][i]:
            terms=[name for e,name in zip(es,names) if _cross(e,cut)]
            premises.append(f"(h{i} : {d} ≤ {total(terms)})")
    cost=total([f"{q} * {name}" for q,name in zip(certificate["costs"],names)])
    return ("import Init\nset_option autoImplicit false\n"
            "set_option maxHeartbeats 400000\n"
            f"theorem gico_dual ({' '.join(names)} : Nat) {' '.join(premises)} :\n"
            f"    {certificate['bound']} ≤ {cost} := by\n"
            "  omega\n#print axioms gico_dual\n")


def verify_dual(points,edges,shape,values,certificate,pin):
    try:
        source=render_dual(points,edges,shape,values,certificate,pin)
    except ValueError:
        return {"status":"INVALID_INPUT"}
    return _check(source,"gico_dual")
