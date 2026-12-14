"""Bounded exact Horner representation search, with PCRG replay.

Searches conventional variable-order decompositions, not new mathematical
primitives. Costs count arithmetic in an expression tree, not wall time,
bit complexity, shared subexpressions, or hardware costs.
"""
from fractions import Fraction
from itertools import permutations
from .reasoning_graph import (_claim, _normal, _poly, _bounded, _int, _json,
                              Budget, MAX_OPS, node, audit)


def _leaf(p):
    return [[list(e), str(c)] for e, c in sorted(p.items()) if c]


def _cost(expr, budget):
    budget.charge(1)
    if not expr or type(expr[0]) is list:
        budget.charge(len(expr))
        return max(0,len(expr)-1)+sum(max(0,sum(e)-1)+(int(c!='1') if any(e) else 0)
                                      for e,c in expr)
    op=expr[0]
    if op=='neg': return 1+_cost(expr[1],budget)
    if op=='pow': return _cost(expr[1],budget)+max(0,expr[2]-1)
    return 1+_cost(expr[1],budget)+_cost(expr[2],budget)


def _add(a,b):
    if not a: return b
    if not b: return a
    return ['add',a,b]


def _mul_power(a,j,k,d):
    if not k or not a: return a
    e=[0]*d;e[j]=k
    if a==[[[0]*d,'1']]: return [[e,'1']]
    # Collapse a single monomial leaf to avoid multiplying by 1 or
    # charging an avoidable extra operation for a constant coefficient.
    if type(a[0]) is list and len(a)==1:
        ex,c=a[0]
        if sum(ex)+k<=6:
            ex=ex[:];ex[j]+=k
            return [[ex,c]]
    return ['mul',a,[[e,'1']]]


def _horner(p,j,solve,d,budget):
    budget.charge(1+len(p))
    groups={}
    for e,c in p.items():
        f=list(e);f[j]=0
        groups.setdefault(e[j],{})[tuple(f)]=c
    if not groups: return []
    powers=sorted(groups,reverse=True)
    prev=powers[0]; acc=solve(groups[prev])
    for k in powers[1:]:
        acc=_add(_mul_power(acc,j,prev-k,d),solve(groups[k]));prev=k
    return _mul_power(acc,j,prev,d)


def optimize(claim, *, max_ops=MAX_OPS, max_states=2048):
    """Minimize evaluation tree cost over bounded adaptive Horner candidates.

    Compare against expanded and every fixed global variable order. Each
    adaptive subproblem can choose a different next variable; memoization
    shares proposal work only, not evaluated arithmetic. Verify the selected
    expression with the existing graph kernel. Fail closed on incomplete
    search or verification; never claim an unrestricted optimum.
    """
    _bounded(claim)
    if type(claim) is not dict or claim.get('kind')!='claim' or claim!=node('claim',claim.get('payload')):
        raise ValueError('expected canonical claim')
    d,left,right=_claim(claim['payload'])
    max_states=_int(max_states,1,8192)
    budget=Budget(max_ops)
    out=dict(status='UNRESOLVED',reason='budget_or_representation_limit',work=0,states=0,
             scope='bounded_adaptive_horner_tree_no_cse')
    cache={}
    def score(expr): return _cost(expr,budget)
    def best(expressions):
        return min(expressions,key=lambda e:(score(e),_json(e)))
    def fixed(p,order):
        budget.charge(1)
        if not order or len(p)<=1: return _leaf(p)
        j=order[0]
        return _horner(p,j,lambda q:fixed(q,order[1:]),d,budget)
    def adaptive(p):
        budget.charge(1+len(p))
        key=tuple(sorted(p.items()))
        if key in cache: return cache[key]
        if out['states']>=max_states: raise ArithmeticError('state budget exhausted')
        out['states']+=1
        active=[j for j in range(d) if any(e[j] for e in p)]
        expanded=_leaf(p)
        result=best([expanded]+[_horner(p,j,adaptive,d,budget) for j in active]) if len(p)>1 else expanded
        cache[key]=result
        return result
    try:
        p=_normal(left,d,budget)
        if p!=_normal(right,d,budget):
            out.update(reason='input_identity_false');return out
        expanded=_leaf(p);_poly(expanded,d)
        # A candidate must fit PCRG's grammar. Invalid candidates are excluded
        # from this benchmark, not interpreted as non-equivalent.
        def representable(expr):
            try:
                _claim(dict(dimension=d,left=expanded,right=expr))
                node('claim',dict(dimension=d,left=expanded,right=expr))
                return True
            except ValueError:
                return False
        baseline_start=budget.used
        fixed_candidates=[expanded]+[fixed(p,o) for o in permutations(range(d))]
        fixed_valid=[e for e in fixed_candidates if representable(e)]
        baseline=best(fixed_valid)
        out['fixed_search_work']=budget.used-baseline_start
        adaptive_start=budget.used
        candidate=adaptive(p)
        out['adaptive_search_work']=budget.used-adaptive_start
        selected=best([baseline,candidate]) if representable(candidate) else baseline
        original=claim['payload']['left']
        # Always include the actual submitted expression as a no-regression control.
        selected=best([selected,original])
        costs=dict(original=score(original),expanded=score(expanded),best_fixed=score(baseline),selected=score(selected))
        proof_claim=node('claim',dict(dimension=d,left=original,right=selected))
        proof=node('identity',{},[proof_claim['id']])
        remaining=budget.limit-budget.used
        if remaining<1:return out
        checked=audit([proof_claim,proof],max_ops=remaining)
        out['verification_work']=checked['work']
        budget.charge(checked['work'])
        if checked['statuses'][proof['id']]!='EXACT_PROOF':return out
        out.update(status='EXACT_PROOF',reason='verified_equivalent',costs=costs,
                   expression=selected,nodes=[proof_claim,proof],fixed_orders=len(fixed_candidates)-1,
                   adaptive_candidate_representable=representable(candidate),
                   improved_over_input=costs['selected']<costs['original'])
        return out
    except (ArithmeticError,ValueError):
        return out
    finally:
        out['work']=budget.used
