"""Verified rational-polynomial templates and bounded substitution.

Reuse an already proposed mathematical representation across new arguments.
No automatic pattern matching, partial functions, persistent trust, or
claim of superiority over the same hand-designed template.
"""
from hashlib import sha256
import json
from ._rational_kernel import Budget, MAX_OPS, _bounded, _int, _json, _poly, _combine
from .computational_dag import MAX_INSTRUCTIONS, compile_dag, pin, verify


def _digest(value):
    _bounded(value)
    return sha256(_json(value)).hexdigest()


def certify_operator(source, program, *, arity, expected_pin, max_ops=MAX_OPS):
    """Admit a proposed representation only after exact formal-variable replay."""
    arity = _int(arity, 1, 4)
    _bounded(source); _bounded(program)
    source = json.loads(_json(source)); program = json.loads(_json(program))
    _poly(source, arity)
    proof = verify(program, source, dimension=arity, expected_pin=expected_pin,
                   max_ops=max_ops)
    out = dict(status=proof['status'], work=proof['work'])
    if proof['status'] == 'EXACT_PROOF':
        operator = dict(schema='rme-polynomial-operator-v1', field='Q', arity=arity,
                        source=source, program=program, program_pin=expected_pin)
        out.update(operator=operator, operator_pin=_digest(operator))
    return out


def _substitute(source, args, dimension, budget):
    """Direct monomial substitution, separate from DAG inlining."""
    out = {}
    for e, c in source.items():
        budget.charge(1)
        term = {(0,)*dimension:c}
        for a,k in zip(args,e):
            for _ in range(k):
                term = _combine(term,a,'mul',budget)
        out = _combine(out,term,'add',budget)
    return out


def _inline(template, arguments, dimension, budget):
    instructions, cache, arg_roots = [], {}, {}

    def emit(row):
        budget.charge(1)
        key = tuple(row)
        if key not in cache:
            if len(instructions) == MAX_INSTRUCTIONS:
                raise ArithmeticError('instruction limit')
            cache[key] = len(instructions)
            instructions.append(list(key))
        return cache[key]

    def remaining():
        left = budget.limit-budget.used
        if not left:
            raise ArithmeticError('work limit')
        return left

    def lower(program, formal):
        ids = []
        for row in program['instructions']:
            budget.charge(1)
            op = row[0]
            if op == 'var' and formal:
                j = row[1]
                if j not in arg_roots:
                    c = compile_dag(arguments[j],dimension=dimension,max_ops=remaining())
                    budget.charge(c['work'])
                    if c['status'] != 'COMPILED':
                        raise ArithmeticError('argument compilation')
                    arg_roots[j] = lower(c['program'],False)
                idx = arg_roots[j]
            elif op in ('var','const'):
                idx = emit(row)
            elif op == 'neg':
                idx = emit([op,ids[row[1]]])
            else:
                idx = emit([op,*sorted(ids[j] for j in row[1:])])
            ids.append(idx)
        return ids[program['output']]

    output = lower(template,True)
    return dict(schema='rme-arithmetic-dag-v1',dimension=dimension,
                instructions=instructions,output=output)


def apply_operator(operator, arguments, target, *, expected_operator_pin,
                   dimension, max_ops=MAX_OPS, max_transfer_ops=MAX_OPS):
    """Replay, bind typed arguments and independently check the substituted target.

    Acquire and verify expanded CSE before optional inlining. One total
    counted budget covers all required work and optional transfer; a
    smaller transfer cap cannot discard a valid baseline. Baseline and
    operator acquisition outside this call must be charged separately.
    Caller supplies stable authorized inputs. No OS resource limit.
    """
    d = _int(dimension,1,4)
    cap = _int(max_transfer_ops,0,MAX_OPS)
    budget = Budget(max_ops)
    _bounded(operator); _bounded(arguments); _bounded(target)
    operator,arguments,target = (json.loads(_json(x)) for x in (operator,arguments,target))
    if (type(operator) is not dict or set(operator)!={'schema','field','arity','source','program','program_pin'}
            or operator['schema']!='rme-polynomial-operator-v1' or operator['field']!='Q'
            or _digest(operator)!=expected_operator_pin):
        raise ValueError('operator commitment or schema mismatch')
    arity = _int(operator['arity'],1,4)
    if type(arguments) is not list or len(arguments)!=arity:
        raise ValueError('argument arity mismatch')
    source = _poly(operator['source'],arity)
    args = [_poly(a,d) for a in arguments]
    expected = _poly(target,d)
    out = dict(status='UNRESOLVED',work=0,transfer_work=0,
               operator_pin=expected_operator_pin,application_pin=_digest([d,arguments,target]),
               scope='verified_rational_polynomial_transfer')

    def remaining():
        left = budget.limit-budget.used
        if not left:
            raise ArithmeticError('work limit')
        return left

    try:
        proof = verify(operator['program'],operator['source'],dimension=arity,
                       expected_pin=operator['program_pin'],max_ops=remaining())
        budget.charge(proof['work'])
        if proof['status']!='EXACT_PROOF':
            if proof['status']=='REJECTED': out['status']='REJECTED'
            return out
        if _substitute(source,args,d,budget)!=expected:
            out['status']='REJECTED'; return out
        baseline = compile_dag(target,dimension=d,max_ops=remaining())
        budget.charge(baseline['work'])
        if baseline['status']!='COMPILED': return out
        v = verify(baseline['program'],target,dimension=d,expected_pin=baseline['program_pin'],max_ops=remaining())
        budget.charge(v['work'])
        if v['status']!='EXACT_PROOF': return out
        best = dict(program=baseline['program'],program_pin=baseline['program_pin'],
                    selected_cost=v['arithmetic_cost'],selected_origin='expanded_cse')
        out.update(baseline_cost=v['arithmetic_cost'],required_work=budget.used,transfer_status='DEFERRED')
        allowance = min(cap,budget.limit-budget.used)
        if allowance:
            trial = Budget(allowance)
            try:
                candidate = _inline(operator['program'],arguments,d,trial)
                p = pin(candidate)
                if trial.used==trial.limit: raise ArithmeticError('verification budget')
                v = verify(candidate,target,dimension=d,expected_pin=p,max_ops=trial.limit-trial.used)
                trial.charge(v['work'])
                out['transfer_status']=v['status']
                if v['status']=='EXACT_PROOF':
                    out['transfer_cost']=v['arithmetic_cost']
                    if (v['arithmetic_cost'],len(_json(candidate)),p)<(best['selected_cost'],len(_json(best['program'])),best['program_pin']):
                        best=dict(program=candidate,program_pin=p,selected_cost=v['arithmetic_cost'],selected_origin='template')
            except (ArithmeticError,ValueError):
                out['transfer_status']='UNRESOLVED'
            finally:
                budget.charge(trial.used)
                out['transfer_work']=trial.used
        out.update(best,status='EXACT_PROOF')
        return out
    except ArithmeticError:
        return out
    finally:
        out['work']=budget.used
