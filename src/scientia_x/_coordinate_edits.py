"""Bounded edits of verified coordinates and raw variables, independent of labels."""

from itertools import chain, islice, zip_longest

from .operation_memory import _bounded


EDITS = ("identity", "add", "sub", "mul", "square_add", "cube_add")


def _key(node):
    """Canonicalize associative, commutative operations only for deduplication."""
    if len(node) == 2:
        return node
    op, left, right = node
    a, b = _key(left), _key(right)
    if op in ("add", "mul"):
        terms = (a[1:] if a[0] == op else (a,)) + (b[1:] if b[0] == op else (b,))
        return (op, *sorted(terms))
    return op, a, b


def _compose(lefts, variables, edit):
    for left in lefts:
        op, term = edit, left
        if edit in ("square_add", "cube_add"):
            op, term = "add", ("mul", left, left)
            if edit == "cube_add":
                term = ("mul", term, left)
        for right in variables:
            if left != right:
                yield op, term, right


def variants(names, library, edit, limit):
    """Visit at most limit operation bindings and yield at most limit coordinates.

    Alternate a library proposal and a raw proposal so a large library cannot
    consume the entire search. An identity edit only reuses existing operations.
    """
    if (type(limit) is not int or not 1 <= limit <= 256 or edit not in EDITS
            or not isinstance(names, (list, tuple)) or not 1 <= len(names) <= 16
            or any(not isinstance(n, str) or not n.strip() or len(n) > 128 for n in names)
            or len(set(names)) != len(names)):
        raise ValueError("invalid coordinate edit, variables or limit")
    names = tuple(names)
    known = () if library is None else islice(library._instances(names), limit)
    candidates = known
    if edit != "identity":
        raw = tuple(("var", n) for n in names)
        candidates = chain.from_iterable(zip_longest(
            _compose(known, raw, edit), _compose(raw, raw, edit)))
    seen = set()
    for expr in candidates:
        if expr is None:
            continue
        try:
            expr = _bounded(expr, names)
        except ValueError:
            # Composing an admissible source can exceed memory's syntax bounds.
            continue
        key = _key(expr)
        if key not in seen:
            seen.add(key)
            yield expr
            if len(seen) == limit:
                return
