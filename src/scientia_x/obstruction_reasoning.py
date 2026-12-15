"""Bounded exact residual diagnosis and candidate repair for PCRG claims.

Uses conventional polynomial arithmetic; a repaired identity is not evidence
for a scientific model. Every published witness is replayed by PCRG.
"""
from fractions import Fraction
from ._rational_kernel import _snapshot
from .reasoning_graph import (_claim, _normal, _combine, _poly,
                              Budget, MAX_OPS, node, audit)


def _specialize(poly, x, budget):
    """Set first remaining variable to x and collect exact coefficients."""
    budget.charge(1 + 16 * len(poly))
    out = {}
    for e, c in poly.items():
        tail = e[1:]
        v = out.get(tail, Fraction(0)) + c * x ** e[0]
        if max(v.numerator.bit_length(), v.denominator.bit_length()) > 4096:
            raise ArithmeticError('specialization coefficient limit')
        if v:
            out[tail] = v
        else:
            out.pop(tail, None)
    return out


def _witness(poly, d, budget):
    """Nonzero degree-k univariate polynomial has at most k distinct roots.

    At each variable, some specialization among 0..k leaves a nonzero
    remaining polynomial. This avoids a Cartesian grid search.
    """
    point, probes = [], 0
    for _ in range(d):
        k = max(e[0] for e in poly)
        for x in range(k + 1):
            probes += 1
            reduced = _specialize(poly, x, budget)
            if reduced:
                point.append(str(x))
                poly = reduced
                break
        else:
            raise ArithmeticError('nonzero polynomial specialization failed')
    return point, probes


def diagnose(claim, *, max_ops=MAX_OPS):
    """Generate and replay a counterexample or a proof; optionally repair RHS.

    The arithmetic budget is shared across proposal and verifier calls.
    Structural validation and hashing are bounded separately by PCRG.
    An abstention never publishes an unchecked proof or repaired identity.
    """
    claim = _snapshot(claim)
    if type(claim) is not dict or claim.get('kind') != 'claim' or claim != node('claim', claim.get('payload')):
        raise ValueError('expected canonical claim')
    d, left, right = _claim(claim['payload'])
    budget = Budget(max_ops)
    result = dict(status='UNRESOLVED', reason='budget_or_representation_limit',
                  claim_id=claim['id'], nodes=[claim], work=0, probes=0, repair_status='NOT_ATTEMPTED')

    def replay(graph, candidate, expected):
        remaining = budget.limit - budget.used
        if remaining < 1:
            return False
        checked = audit(graph, max_ops=remaining)
        budget.charge(checked['work'])
        return checked['statuses'][candidate['id']] == expected

    try:
        a, b = _normal(left,d,budget), _normal(right,d,budget)
        residual = _combine(a,{e:-c for e,c in b.items()},'add',budget)
        if not residual:
            proof = node('identity',{},[claim['id']])
            if replay([claim,proof],proof,'EXACT_PROOF'):
                result.update(status='EXACT_PROOF',reason='zero_residual',nodes=[claim,proof])
            return result
        point, probes = _witness(residual,d,budget)
        result['probes'] = probes
        witness = node('counterexample',dict(point=point),[claim['id']])
        if not replay([claim,witness],witness,'EXACT_COUNTEREXAMPLE'):
            return result
        result.update(status='EXACT_COUNTEREXAMPLE',reason='nonzero_residual',nodes=[claim,witness],point=point)
        # Repair candidate: RHS + (LHS - RHS). Keep this explicitly separate
        # from the falsified original claim and never infer physical truth.
        try:
            terms = [[list(e),str(c)] for e,c in sorted(residual.items())]
            _poly(terms,d)  # leaf representability, canonical rational bounds
            corrected = node('claim',dict(dimension=d,left=claim['payload']['left'],
                                         right=['add',claim['payload']['right'],terms]))
            proof = node('identity',{},[corrected['id']])
            if replay([corrected,proof],proof,'EXACT_PROOF'):
                result.update(repair_status='EXACT_PROOF',repair_nodes=[corrected,proof],residual=terms)
            else:
                result['repair_status']='UNRESOLVED'
        except (ValueError, ArithmeticError):
            result['repair_status']='UNRESOLVED'
        return result
    except ArithmeticError:
        return result
    finally:
        result['work']=budget.used
