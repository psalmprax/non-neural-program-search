"""Infer integer-valued polynomial coordinates from consecutive state observations."""
from math import comb


def infer(states, max_degree=8):
    if (type(max_degree) is not int or not 0 <= max_degree <= 16 or
        not isinstance(states,list) or not max_degree+4 <= len(states) <= 128):
        raise ValueError("insufficient observations or invalid degree bound")
    width = len(states[0])
    if not 1 <= width <= 16 or any(len(row)!=width or any(type(x) is not int for x in row) for row in states):
        raise ValueError("expected rectangular integer state observations")
    coordinates = []
    for column in zip(*states):
        differences = list(column)
        coefficients = []
        for _ in range(max_degree+1):
            coefficients.append(differences[0])
            differences = [b-a for a,b in zip(differences,differences[1:])]
            if not any(differences):
                break
        else:
            raise ValueError("polynomial degree exceeds search bound")
        coordinates.append(coefficients)
    return coordinates


def state_at(coordinates, index):
    if type(index) is not int or index < 0:
        raise ValueError("nonnegative index required")
    return [sum(c*comb(index,j) for j,c in enumerate(poly)) for poly in coordinates]
