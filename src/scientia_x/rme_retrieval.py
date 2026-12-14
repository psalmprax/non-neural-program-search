"""Finite automatic operator binding over a declared polynomial argument pool.

No unrestricted unification, autonomous operator discovery or persistent trust.
A catalog pin binds content, not authority. Every used operator and final
program are replayed against external polynomial claims.
"""
from itertools import product
import json
from ._rational_kernel import Budget, MAX_OPS, _bounded, _int, _json, _poly
from .computational_dag import compile_dag, pin, verify
from .rme_operator import _digest, _substitute, _inline
from ._rme_binding_screen import BindingScreen, residues
from ._rme_binding_join import square_join


class _BindingBudgetExhausted(ArithmeticError):
    pass


class _BindingBudget(Budget):
    def charge(self, n):
        if self.used + n > self.limit:
            raise _BindingBudgetExhausted('binding work limit')
        super().charge(n)


def _default_pool(d):
    variables = [[[[int(i == j) for i in range(d)], '1']] for j in range(d)]
    return variables + [[[[0]*d,c], *x] for c in ('1','-1') for x in variables] + [
        [[x[0][0],'-1']] for x in variables]


def retrieve_operator(target, catalog, *, dimension, expected_catalog_pin,
                      argument_pool=None, max_ops=MAX_OPS, max_search_ops=20000,
                      max_bindings=256, screen=True, infer=True):
    """Select verified transfer or expanded CSE under a cumulative work cap.

    Default pool: variables, translations by +1/-1 and negative variables.
    Caller may instead supply up to 24 canonical polynomial arguments.
    Round-robin enumeration interleaves catalog entries, without claiming
    completeness outside this finite grammar. Optional modular mismatch
    screening cannot accept a binding. An exact complement join is optional
    for a proved affine square target and a square-of-sum source. Tiny
    searches bypass screening setup. Catalog acquisition, input
    parsing, hashing, sorting and allocation are not fully metered. No OS
    limits. Stable, already authorized inputs required during copying.
    """
    if type(screen) is not bool or type(infer) is not bool:
        raise ValueError('invalid screening policy')
    d = _int(dimension,1,4)
    cap = _int(max_search_ops,0,MAX_OPS)
    bound = _int(max_bindings,0,256)
    budget = Budget(max_ops)
    _bounded(target); _bounded(catalog)
    target,catalog = (json.loads(_json(x)) for x in (target,catalog))
    expected = _poly(target,d)
    if type(catalog) is not list or not 1 <= len(catalog) <= 8 or _digest(catalog)!=expected_catalog_pin:
        raise ValueError('catalog size or commitment mismatch')
    entries, seen = [], set()
    for entry in catalog:
        if type(entry) is not dict or set(entry)!={'operator','operator_pin'}:
            raise ValueError('invalid catalog entry')
        op,p = entry['operator'],entry['operator_pin']
        if (type(op) is not dict or set(op)!={'schema','field','arity','source','program','program_pin'}
                or op['schema']!='rme-polynomial-operator-v1' or op['field']!='Q'
                or _digest(op)!=p or p in seen):
            raise ValueError('invalid or duplicate operator')
        seen.add(p)
        arity = _int(op['arity'],1,4)
        entries.append((op,p,_poly(op['source'],arity)))
    pool = _default_pool(d) if argument_pool is None else argument_pool
    _bounded(pool)
    pool = json.loads(_json(pool))
    if type(pool) is not list or not 1 <= len(pool) <= 24:
        raise ValueError('invalid argument pool size')
    parsed = [_poly(a,d) for a in pool]
    if len({_json(a) for a in pool})!=len(pool):
        raise ValueError('duplicate argument')
    out = dict(status='UNRESOLVED',scope='finite_polynomial_binding_no_global_completeness',
               work=0,search_work=0,bindings=0,matches=0,replayed=0,
               screened_out=0,exact_checks=0,unresolved_bindings=0,screen=screen,
               infer=infer,join_screened_out=0,
               catalog_pin=expected_catalog_pin,pool_pin=_digest(pool),
               target_pin=_digest([d,target]),operator_reports=[],search_status='DEFERRED')

    def remaining(b):
        left = b.limit-b.used
        if not left:
            raise ArithmeticError('work limit')
        return left

    def score(item):
        return item['selected_cost'],len(_json(item['program'])),item['program_pin']

    try:
        base = compile_dag(target,dimension=d,max_ops=remaining(budget))
        budget.charge(base['work'])
        if base['status']!='COMPILED': return out
        v = verify(base['program'],target,dimension=d,expected_pin=base['program_pin'],max_ops=remaining(budget))
        budget.charge(v['work'])
        if v['status']!='EXACT_PROOF': return out
        best = dict(program=base['program'],program_pin=base['program_pin'],
                    selected_cost=v['arithmetic_cost'],selected_origin='expanded_cse')
        out.update(baseline_cost=v['arithmetic_cost'],baseline_work=budget.used)
        allowance = min(cap,budget.limit-budget.used)
        if allowance and bound:
            trial = _BindingBudget(allowance)
            active = []
            incomplete = False
            try:
                trial.charge(sum(1+len(a) for a in pool))
                sieve = None
                for op,p,source in entries:
                    report = dict(operator_pin=p,status='UNRESOLVED',work=0)
                    out['operator_reports'].append(report)
                    before = trial.used
                    try:
                        trial.charge(1)
                        proof = verify(op['program'],op['source'],dimension=op['arity'],
                                       expected_pin=op['program_pin'],max_ops=remaining(trial))
                        trial.charge(proof['work'])
                        report['status'] = proof['status']
                        if proof['status']=='EXACT_PROOF':
                            count=len(pool)**op['arity']
                            join=None
                            mod_source=None
                            use_screen=screen and min(count,bound)>=16
                            if use_screen and infer and op['arity']==2:
                                join=square_join(source,expected,parsed,d,trial)
                            if join is not None:
                                report['screen']='exact_complement'
                            elif use_screen:
                                if sieve is None:
                                    sieve=BindingScreen(expected,parsed,d,trial)
                                mod_source=residues(source,trial)
                                report['screen']='modular'
                            else:
                                report['screen']='none'
                            active.append((op,p,source,join,mod_source,
                                           iter(product(range(len(pool)),repeat=op['arity'])),count))
                        elif proof['status']!='REJECTED':
                            incomplete = True
                    except ValueError:
                        report['status']='INVALID_OPERATOR'
                    finally:
                        report['work']=trial.used-before
                while active and out['bindings']<bound:
                    next_round=[]
                    for op,p,source,join,mod_source,bindings,left in active:
                        if out['bindings']==bound:
                            next_round.append((op,p,source,join,mod_source,bindings,left))
                            continue
                        trial.charge(1)
                        ids=next(bindings)
                        if left>1:
                            next_round.append((op,p,source,join,mod_source,bindings,left-1))
                        out['bindings']+=1
                        try:
                            if join is not None and join.rejects(ids,trial):
                                out['screened_out']+=1
                                out['join_screened_out']+=1
                                continue
                            if join is None and sieve and sieve.rejects(mod_source,ids,trial):
                                out['screened_out']+=1
                                continue
                            out['exact_checks']+=1
                            if _substitute(source,[parsed[i] for i in ids],d,trial)!=expected:
                                continue
                            out['matches']+=1
                            args=[pool[i] for i in ids]
                            candidate=_inline(op['program'],args,d,trial)
                            digest=pin(candidate)
                            v=verify(candidate,target,dimension=d,expected_pin=digest,max_ops=remaining(trial))
                            trial.charge(v['work'])
                            if v['status']!='EXACT_PROOF':
                                incomplete=True
                                out['unresolved_bindings']+=1
                                continue
                            out['replayed']+=1
                            item=dict(program=candidate,program_pin=digest,selected_cost=v['arithmetic_cost'],
                                      selected_origin='operator',operator_pin=p,binding=args)
                            if score(item)<score(best): best=item
                        except _BindingBudgetExhausted:
                            out['unresolved_bindings']+=1
                            raise
                        except (ArithmeticError,ValueError):
                            # Representation failure of this binding is not a
                            # proof against it or any subsequent binding.
                            incomplete=True
                            out['unresolved_bindings']+=1
                            continue
                    active=next_round
                out['search_status']='CAPPED_OR_UNRESOLVED' if active or incomplete else 'POOL_EXHAUSTED'
            except ArithmeticError:
                out['search_status']='BUDGET_OR_REPRESENTATION_LIMIT'
            finally:
                budget.charge(trial.used)
                out['search_work']=trial.used
        out.update(best,status='EXACT_PROOF')
        return out
    except ArithmeticError:
        return out
    finally:
        out['work']=budget.used
