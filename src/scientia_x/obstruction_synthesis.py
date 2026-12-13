"""Exact obstruction extraction on bounded integer Cartesian grids.

Mixed Newton coefficients witness failure of an additive representation.
They are mathematical interactions, not evidence of physical causality.
"""
from fractions import Fraction
from itertools import product
from math import comb
from hashlib import sha256
import json


def _rows(rows, width=None):
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= 4096:
        raise ValueError("expected bounded rows")
    out = {}
    for row in rows:
        if not isinstance(row, (list, tuple)) or not 3 <= len(row) <= 5:
            raise ValueError("expected two to four coordinates and a value")
        if width is None:
            width = len(row)
        if len(row) != width or any(type(v) is not int or abs(v) > 10**12 for v in row):
            raise ValueError("expected bounded integer measurements")
        x = tuple(row[:-1])
        if x in out:
            raise ValueError("duplicate coordinate")
        out[x] = row[-1]
    return out, width


def _binomial(x, k):
    value = Fraction(1)
    for i in range(k):
        value *= Fraction(x-i, i+1)
    return value


def extract(training):
    """Fit a complete unit-spaced grid, independently of any holdout."""
    rows, width = _rows(training)
    axes = [sorted({x[j] for x in rows}) for j in range(width-1)]
    if any(not 2 <= len(a) <= 8 or a != list(range(a[0], a[-1]+1)) for a in axes):
        raise ValueError("expected contiguous unit-spaced axes of length 2–8")
    shape = tuple(map(len, axes))
    origin = tuple(a[0] for a in axes)
    indices = list(product(*(range(n) for n in shape)))
    if len(indices) != len(rows):
        raise ValueError("incomplete Cartesian grid")
    # Separable finite differences: O(d*N*max_axis), not enumeration
    # of all subsets of possible interaction terms.
    values = {i: rows[tuple(a+b for a,b in zip(origin,i))] for i in indices}
    work = 0
    for axis, n in enumerate(shape):
        for other in product(*(range(s) if j != axis else (0,) for j,s in enumerate(shape))):
            line = [other[:axis]+(k,)+other[axis+1:] for k in range(n)]
            data = [values[i] for i in line]
            for k, i in enumerate(line):
                values[i] = sum((-1)**(k-j)*comb(k,j)*data[j] for j in range(k+1))
                work += k+1
    terms = tuple((i,c) for i,c in sorted(values.items()) if c)
    mixed = tuple((i,c) for i,c in terms if sum(k>0 for k in i)>1)
    return {"origin":origin, "shape":shape, "terms":terms, "obstructions":mixed,
            "work":work, "training_digest":sha256(json.dumps(sorted(rows.items())).encode()).hexdigest()}


def predict(model, coordinates, *, additive=False):
    """Exact evaluation; extrapolation is bounded, not presumed valid."""
    if (not isinstance(coordinates,(tuple,list)) or len(coordinates)!=len(model["origin"])
            or any(type(x) is not int or abs(x)>10**12 for x in coordinates)):
        raise ValueError("invalid coordinates")
    shifted = tuple(x-o for x,o in zip(coordinates,model["origin"]))
    if any(abs(x)>128 for x in shifted):
        raise ValueError("extrapolation outside bounded domain")
    total = Fraction(0)
    for index,c in model["terms"]:
        if additive and sum(k>0 for k in index)>1:
            continue
        term = Fraction(c)
        for x,k in zip(shifted,index):
            term *= _binomial(x,k)
        total += term
    return total


def assess(training, holdout):
    """Submit one frozen candidate; never tune on evaluation labels."""
    model = extract(training)
    train, width = _rows(training)
    test, _ = _rows(holdout,width)
    if len(test)<4 or train.keys() & test.keys():
        raise ValueError("expected at least four disjoint evaluation coordinates")
    # Each retained interaction must be exercised by an evaluation coordinate.
    covered = all(any(all(_binomial(x-o,k)!=0 for x,o,k in zip(point,model["origin"],index))
                      for point in test) for index,_ in model["obstructions"])
    predictions = [predict(model,x) for x in sorted(test)]
    additive = [predict(model,x,additive=True) for x in sorted(test)]
    truth = [test[x] for x in sorted(test)]
    error = sum(abs(a-b) for a,b in zip(predictions,truth))
    base = sum(abs(a-b) for a,b in zip(additive,truth))
    status = ("VALIDATED_INTERACTION" if model["obstructions"] and covered and error==0 and base>0
              else "UNRESOLVED")
    return {"status":status,"model":model,"holdout_evaluations":1,
            "exact_error":str(error),"additive_error":str(base),"interaction_coverage":covered,
            "predictions":[str(v) for v in predictions],
            "holdout_digest":sha256(json.dumps(sorted(test.items())).encode()).hexdigest(),
            "interpretation":"Exact polynomial interaction on tested points; not causal identification."}
