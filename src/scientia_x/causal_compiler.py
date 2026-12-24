"""Finite synthesis of bilinear circuits and progressively smaller causal graphs."""
from itertools import product, combinations

# The output coordinates are ordered by x0*y0, x0*y1, x1*y0, x1*y1.
ROTATION = ((1, 0, 0, -1), (0, 1, 1, 0))


def synthesize(target=ROTATION):
    """Find a minimum product count in the signed two-input grammar.

    A term has one linear form on each operand and two output coefficients.
    Negating either input form can be absorbed into the output coefficients.
    The same product need only be computed once in this grammar.
    """
    if (len(target) != 2 or any(len(row) != 4 for row in target)
            or any(type(v) is not int or abs(v) > 4 for row in target for v in row)):
        raise ValueError("two integer bilinear outputs required")
    inputs = ((1, 0), (0, 1), (1, 1), (1, -1))
    terms = [(a, b, tuple(i*j for i in a for j in b)) for a in inputs for b in inputs]
    tested = 0
    for rank in range(5):
        best = None
        for support in combinations(terms, rank):
            tested += 1
            coeffs = {}
            for weights in product((0, 1, -1), repeat=rank):
                value = tuple(sum(w*t[2][i] for w,t in zip(weights,support)) for i in range(4))
                if value not in coeffs or sum(map(abs, weights)) < sum(map(abs, coeffs[value])):
                    coeffs[value] = weights
            if any(tuple(row) not in coeffs for row in target):
                continue
            outputs = [coeffs[tuple(row)] for row in target]
            additions = sum(sum(map(abs, x))-1 for t in support for x in t[:2])
            additions += sum(max(0, sum(map(abs, y))-1) for y in outputs)
            plan = [[list(a), list(b), [y[i] for y in outputs]] for i,(a,b,_) in enumerate(support)]
            if best is None or additions < best[0]:
                best = (additions, plan)
        if best is not None:
            return dict(products=rank, additions=best[0], terms=best[1], supports=tested)
    raise ValueError("no circuit at the declared bound")


def root(batch):
    if (not 1 <= len(batch) <= 64 or not 1 <= len(batch[0]) <= 512 or
            any(len(row)!=len(batch[0]) or any(type(x) is not int or x < 0 for x in row)
                for row in batch)):
        raise ValueError("rectangular nonnegative token ids required")
    n = len(batch[0])
    nodes = [[-1 if j == 0 else i*n+j-1, x] for i,row in enumerate(batch) for j,x in enumerate(row)]
    return dict(pass_name="dense", nodes=nodes, leaves=[(i+1)*n-1 for i in range(len(batch))],
                final_queries=list(range(len(nodes))), rotation=None)


def improve(parent):
    """Each step consumes its parent's graph. Keys and values stay live for all ancestors."""
    stage = parent["pass_name"]
    if stage == "dense":
        remap, table, nodes = {-1:-1}, {}, []
        for i,(p,t) in enumerate(parent["nodes"]):
            key = (remap[p], t)
            if key not in table:
                table[key] = len(nodes)
                nodes.append(list(key))
            remap[i] = table[key]
        return dict(pass_name="common", nodes=nodes,
                    leaves=[remap[i] for i in parent["leaves"]],
                    final_queries=list(range(len(nodes))), rotation=None)
    if stage == "common":
        return dict(parent, pass_name="live", final_queries=sorted(set(parent["leaves"])))
    if stage == "live":
        return dict(parent, pass_name="synthesized", rotation=synthesize())
    raise ValueError("search exhausted")
