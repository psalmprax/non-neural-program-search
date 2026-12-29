"""Finite exact recursive optimizer for archived B64 programs; CLI is opt-in."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
import argparse
import gzip
import hashlib
import importlib.metadata
import json
from pathlib import Path
import random

from audit_b64_minimality import programs, steps
from replay_independent_bv import artifacts, ROOT, sha_program
from scientia_x.independent_bv_verify import (BACKENDS, MASK, validate, integer_eval,
                                             check_equivalence)


def vectors(nin, seed, size):
    rng = random.Random(seed)
    edge = (0, 1, MASK, 1 << 63, (1 << 63)-1, 63, 64, 65)
    anchors = [tuple(edge[(i+j*3)%len(edge)] for j in range(nin)) for i in range(len(edge))]
    return tuple(anchors + [tuple(rng.getrandbits(64) for _ in range(nin)) for _ in range(size)])


def graph(program, nin):
    regs = list(range(nin))
    for op, args in validate(program, nin):
        regs.append((op, tuple(regs[x] for x in args)))
    return regs


def compile_graph(expr, nin):
    """Hash-cons identical DAG nodes; drop dead registers; maintain last-reg ABI."""
    out, memo = [], {i:i for i in range(nin)}
    def emit(node):
        if node in memo:
            return memo[node]
        op, args = node
        idx = tuple(emit(a) for a in args)
        out.append((op,idx))
        memo[node] = nin+len(out)-1
        return memo[node]
    result = emit(expr)
    if result != nin+len(out)-1:
        out.append((21,(result,result))) # copy in the existing ABI
    return tuple(out)


def substitute(node, old, new):
    if node == old:
        return new
    if isinstance(node, int):
        return node
    return node[0], tuple(substitute(x,old,new) for x in node[1])


@lru_cache(maxsize=4)
def two_op_index(nin):
    """All syntactically valid 0/1/2-op input-only expressions; bounded by n<=3."""
    table = defaultdict(set)
    if nin > 3:
        return table
    for length in range(3):
        for p in programs(nin,length):
            table[tuple(integer_eval(p,v) for v in vectors(nin,3741,12))].add(graph(p,nin)[-1])
    return table



@lru_cache(maxsize=16384)
def cuts(node):
    """Every proper front separating a subtree from at most three independent leaves."""
    result = {frozenset((node,))}
    if isinstance(node, int):
        return result
    for parts in product(*(cuts(a) for a in node[1])):
        union = frozenset().union(*parts)
        if len(union) <= 3:
            result.add(union)
    return result


def map_leaves(node, mapping):
    if node in mapping:
        return mapping[node]
    if isinstance(node,int):
        raise ValueError('incomplete cut')
    return node[0], tuple(map_leaves(x,mapping) for x in node[1])


def cut_candidates(old):
    for front in cuts(old):
        if old in front:
            continue
        leaves = sorted(front,key=repr)
        n = len(leaves)
        abstract = map_leaves(old,{x:i for i,x in enumerate(leaves)})
        local = compile_graph(abstract,n)
        signature = tuple(integer_eval(local,v) for v in vectors(n,3741,12))
        for replacement in two_op_index(n).get(signature,()):
            yield map_leaves(replacement,dict(enumerate(leaves)))



def neighbours(p, nin):
    """Enumerate strict shorter programs from a finite, signature-pruned neighbourhood.

    For every distinct SSA register: alias to any prior register; one ABI instruction
    on any ordered tuple of prior registers; any <=2-op input-only program; or
    a <=2-op replacement over each proper cut of up to three DAG leaves. Each
    replacement is substituted in the output DAG and dead/common nodes removed.
    Concrete signatures only remove unequal candidates, never admit equivalence.
    """
    regs = graph(p,nin)
    samples = vectors(nin,3741,12)
    @lru_cache(None)
    def sig(node):
        if isinstance(node,int):
            return tuple(v[node] for v in samples)
        op,args = node
        operands = [sig(a) for a in args]
        small = ((op,tuple(range(len(args)))),)
        return tuple(integer_eval(small,tuple(v)) for v in zip(*operands))
    seen = set()
    normalized = compile_graph(regs[-1],nin)
    if len(normalized)<len(p):
        seen.add(normalized)
    for i,old in enumerate(regs[nin:],nin):
        target = sig(old)
        prefix = regs[:i]
        candidates = set(prefix)
        candidates.update((op,tuple(prefix[a] for a in args)) for op,args in steps(i))
        candidates.update(two_op_index(nin).get(target,()))
        candidates.update(cut_candidates(old))
        for new in candidates:
            if old == new or sig(new)!=target:
                continue
            q = compile_graph(substitute(regs[-1],old,new),nin)
            if len(q)<len(p):
                seen.add(q)
    return sorted(seen,key=lambda x:(len(x),x))


def checks(a,b,nin,timeout):
    results = {solver:check_equivalence(a,b,nin,solver,timeout) for solver in BACKENDS}
    # Timings are intentionally excluded: semantic receipt is deterministic.
    return {solver:{k:r[k] for k in ('status','counterexample')} for solver,r in results.items()}


def all_status(results,status):
    return all(r['status']==status for r in results.values())


def reduce_program(reference, initial, nin, timeout_ms=3000):
    current = validate(initial,nin)
    reference = validate(reference,nin)
    holdout = vectors(nin,771293,64)
    rounds = []
    # Strict integer descent guarantees <= initial instruction count admissions.
    while True:
        round_record = {'before_sha256':sha_program(current),'before_metric':len(current),
                        'attempts':[]}
        candidates = neighbours(current,nin)
        round_record['strict_neighbours'] = len(candidates)
        accepted = None
        for other in candidates:
            attempt = {'candidate':other,'sha256':sha_program(other),'metric':len(other)}
            witness = next((v for v in holdout if integer_eval(current,v)!=integer_eval(other,v)),None)
            if witness is not None:
                attempt.update(decision='heldout_reject',counterexample=witness)
            else:
                local = checks(current,other,nin,timeout_ms)
                attempt['incumbent_checks'] = local
                if not all_status(local,'unsat'):
                    attempt['decision'] = 'not_independently_proved'
                else:
                    overall = checks(reference,other,nin,timeout_ms)
                    attempt['reference_checks'] = overall
                    if not all_status(overall,'unsat'):
                        attempt['decision'] = 'reference_not_independently_proved'
                    else:
                        wrong = other + ((0,(nin+len(other)-1,)),)
                        negative = checks(reference,wrong,nin,timeout_ms)
                        attempt['negative_control'] = negative
                        if not all_status(negative,'sat'):
                            attempt['decision'] = 'negative_control_failed'
                        else:
                            attempt['decision'] = 'accepted'
                            accepted = other
            round_record['attempts'].append(attempt)
            if accepted is not None:
                break
        round_record['after_metric'] = len(accepted) if accepted is not None else len(current)
        round_record['after_sha256'] = sha_program(accepted) if accepted is not None else sha_program(current)
        rounds.append(round_record)
        if accepted is None:
            break
        current = accepted
    return {'initial_sha256':sha_program(initial),'initial_metric':len(initial),
            'final_sha256':sha_program(current),'final_metric':len(current),
            'final_program':current,'rounds':rounds,
            'stop':'no independently proved strictly shorter neighbour under the declared finite proposer'}


def frozen_panel(root):
    records, hashes, skipped = artifacts(root)
    r28_path = root/'docs/evidence/b64-review-r28/audit.json.gz'
    r28 = json.loads(gzip.decompress(r28_path.read_bytes()))
    assert r28['source_hashes'] == hashes
    replacements = {(r['nin'],r['reference_sha256'],r['candidate_sha256']):
                    validate(r['collision_checks'][-1]['program'],r['nin'])
                    for r in r28['rows'] if r['outcome']=='shorter_equivalent_found'}
    groups = defaultdict(list)
    for corpus,task,arm,n,ref,original in records:
        incumbent = replacements.get((n,sha_program(ref),sha_program(original)),original)
        groups[n,ref,original,incumbent].append((corpus,task,arm))
    return groups, hashes, skipped, hashlib.sha256(r28_path.read_bytes()).hexdigest()


def run(root=ROOT, timeout_ms=3000):
    groups,hashes,skipped,r28hash = frozen_panel(root)
    evidence = []
    for (n,ref,original,incumbent),occurrences in sorted(groups.items()):
        r = reduce_program(ref,incumbent,n,timeout_ms)
        r.update(nin=n,reference_sha256=sha_program(ref),original_sha256=sha_program(original),
                 original_metric=len(original),initial_program=incumbent,occurrences=occurrences)
        evidence.append(r)
        if len(evidence)%25 == 0:
            print(f'checked {len(evidence)}/{len(groups)} groups',flush=True)
    # Independent negative control and a planted multi-step fixture not counted as archive gain.
    control = reduce_program((),((0,(0,)),(0,(1,)),(2,(2,)),(3,(3,))),1,timeout_ms)
    negative = checks((),((0,(0,)),),1,timeout_ms)
    assert control['final_metric']==0 and all_status(negative,'sat')
    summary = {'distinct_groups':len(evidence),'occurrences':sum(len(r['occurrences']) for r in evidence),
               'distinct_improved':sum(r['final_metric']<r['initial_metric'] for r in evidence),
               'occurrences_improved':sum(len(r['occurrences']) for r in evidence if r['final_metric']<r['initial_metric']),
               'distinct_before':sum(r['initial_metric'] for r in evidence),
               'distinct_after':sum(r['final_metric'] for r in evidence),
               'occurrence_before':sum(r['initial_metric']*len(r['occurrences']) for r in evidence),
               'occurrence_after':sum(r['final_metric']*len(r['occurrences']) for r in evidence),
               'accepted_rounds':sum(a['decision']=='accepted' for r in evidence for rd in r['rounds'] for a in rd['attempts']),
               'max_accepted_rounds_per_group':max(len(r['rounds'])-1 for r in evidence),
               'decisions':dict(Counter(a['decision'] for r in evidence for rd in r['rounds'] for a in rd['attempts'])),
               'plateau_groups':sum(r['rounds'][-1]['before_metric']==r['rounds'][-1]['after_metric'] for r in evidence)}
    return {'source_hashes':hashes,'r28_incumbent_sha256':r28hash,'excluded_unproved':skipped,
            'solver_versions':{backend:importlib.metadata.version(backend) for backend in BACKENDS},
            'timeout_ms':timeout_ms,'implementation_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'metric':'static B64 instruction count; strict descent, input semantics unchanged',
            'search_seed':3741,'holdout_seed':771293,'summary':summary,'evidence':evidence,
            'planted_recursive_control':control,'negative_control':negative,
            'limitations':['Only finite local neighbourhood and fixed 34-opcode B64 ABI; not a global shortestness proof.',
                           'Timeout/unknown fails closed; incumbents are retained, not newly proved.',
                           'Static instruction count is not measured execution or proof latency.',
                           'No default production-search promotion; frozen accepted artifacts unchanged.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--timeout-ms',type=int,default=3000)
    args = parser.parse_args()
    receipt = run(timeout_ms=args.timeout_ms)
    raw = json.dumps(receipt,sort_keys=True,separators=(',',':')).encode()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_bytes(gzip.compress(raw,mtime=0) if args.out.suffix=='.gz' else raw)
    print(json.dumps(receipt['summary'],indent=2,sort_keys=True))


if __name__ == '__main__':
    main()
