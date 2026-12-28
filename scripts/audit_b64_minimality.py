"""Frozen R26 B64 occurrence accounting and bounded exact length audit.

Every shorter syntactically valid program is considered (without opcode or
operand-order pruning). Finite concrete distinguishing inputs suffice to rule
out each shorter program; equality of sampled outputs never proves equivalence.
Two independent exact 64-bit solvers resolve remaining candidate collisions.
"""
from collections import Counter, defaultdict
from itertools import product
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import random

from replay_independent_bv import artifacts, ROOT, sha_program
from scientia_x.independent_bv_verify import (BACKENDS, MASK, OP_NAMES,
                                            check_equivalence, integer_eval)


def witnesses(nin):
    rng = random.Random(2841 + nin)
    edge = (0, 1, 2, 3, 63, 64, 65, 127, 128, MASK,
            MASK - 1, 1 << 63, (1 << 63)-1, MASK//3, 2*MASK//3)
    return tuple(dict.fromkeys([*(product(edge, repeat=nin)),
                                  *(tuple(rng.getrandbits(64) for _ in range(nin))
                                    for _ in range(24))]))


def steps(nvars):
    for op in range(len(OP_NAMES)):
        for args in product(range(nvars), repeat=1 if op <= 20 else 2):
            yield op, args


def programs(nin, length):
    if length == 0:
        yield ()
    else:
        for prefix in programs(nin, length-1):
            for step in steps(nin+length-1):
                yield prefix+(step,)


def signature(program, inputs):
    return tuple(integer_eval(program, x) for x in inputs)


def check_pair(left, right, nin, timeout_ms):
    results = {backend: check_equivalence(left, right, nin, backend, timeout_ms)['status']
               for backend in BACKENDS}
    if {'sat', 'unsat'} <= set(results.values()):
        raise AssertionError('independent solver disagreement')
    return results


def unique_pairs(rows):
    identical = 0
    groups = defaultdict(list)
    for corpus, task, arm, nin, ref, candidate in rows:
        if ref == candidate:
            identical += 1
        else:
            groups[nin, ref, candidate].append((corpus, task, arm))
    unordered = {(nin, tuple(sorted((ref, candidate)))) for nin, ref, candidate in groups}
    return groups, dict(accepted_occurrences=len(rows), identical_occurrences=identical,
                        nonidentical_occurrences=len(rows)-identical,
                        distinct_ordered_nonidentical_pairs=len(groups),
                        distinct_unordered_nonidentical_pairs=len(unordered),
                        repeated_nonidentical_occurrences=len(rows)-identical-len(groups))


def audit(root=ROOT, timeout_ms=3000):
    ledger, hashes, skipped = artifacts(root)
    groups, accounting = unique_pairs(ledger)
    eligible = sorted((n,a,b) for n,a,b in groups if n <= 2 and 1 <= len(b) <= 3)
    evidence = []
    search_counts = {}
    for nin in sorted({n for n,_,_ in eligible}):
        vectors = witnesses(nin)
        panel = [(a,b) for n,a,b in eligible if n==nin]
        # Index only signatures relevant to the reference panel: enumeration is
        # complete, while irrelevant programs are immediately discarded.
        targets = {signature(a,vectors) for a,b in panel}
        matches = defaultdict(list)
        counts = {}
        for length in range(max(len(b) for _,b in panel)):
            counts[length] = 0
            for p in programs(nin,length):
                counts[length] += 1
                s = signature(p,vectors)
                if s in targets:
                    matches[s].append(p)
        search_counts[nin] = {'witness_count':len(vectors), 'enumerated':counts,
                              'witness_sha256':hashlib.sha256(json.dumps(vectors).encode()).hexdigest()}
        for a,b in panel:
            positive = check_pair(a,b,nin,timeout_ms)
            shorter = [p for p in matches[signature(a,vectors)] if len(p)<len(b)]
            collisions = []
            replacement_minimal = None
            outcome = 'bounded_minimal' if all(x=='unsat' for x in positive.values()) else 'positive_unresolved'
            for p in shorter:
                checks = check_pair(a,p,nin,timeout_ms)
                collisions.append({'program':p,'solver_results':checks})
                if all(x=='unsat' for x in checks.values()):
                    replacement_minimal = all('sat' in r['solver_results'].values()
                                              for r in collisions[:-1])
                    outcome = 'shorter_equivalent_found' if outcome != 'positive_unresolved' else outcome
                    break
                if not any(x=='sat' for x in checks.values()) and outcome == 'bounded_minimal':
                    outcome = 'shorter_collision_unresolved'
            evidence.append({'nin':nin,'reference_sha256':sha_program(a),'candidate_sha256':sha_program(b),
                             'accepted_rows':groups[nin,a,b], 'candidate_length':len(b),
                             'reference_length':len(a), 'positive_solver_results':positive,
                             'shorter_programs':sum(counts[l] for l in range(len(b))),
                             'shorter_signature_collisions':len(shorter), 'collision_checks':collisions,
                             'replacement_minimal':replacement_minimal, 'outcome':outcome})
    # Deliberate nonminimal identity and guaranteed wrong control. Both must
    # pass independent exact checks in the opposite direction of promotion.
    identity = ()
    double = ((2,(0,)),(3,(1,)))
    wrong = ((0,(0,)),)
    control = {'nonminimal_identity':check_pair(double,identity,1,timeout_ms),
               'non_equivalent_not':check_pair(identity,wrong,1,timeout_ms)}
    assert all(x=='unsat' for x in control['nonminimal_identity'].values())
    assert all(x=='sat' for x in control['non_equivalent_not'].values())
    replacements = [r for r in evidence if r['outcome']=='shorter_equivalent_found']
    index_path = root/'docs/evidence/independent-drat-r27/proof-objects-index.json'
    index_raw = index_path.read_bytes()
    index = json.loads(index_raw)
    return {'scope':'Frozen B64 syntactic pair accounting. Minimality only for accepted nonidentical distinct pairs with <=2 inputs and <=3 candidate instructions, in the unpruned 34-opcode ABI, last-register output including empty-program last-input output. Not global across other DSLs or arbitrary lengths.',
            'source_hashes':hashes,'nonproved_arms_excluded':skipped,'accounting':accounting,
            'audit_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'checker_sha256':hashlib.sha256((root/'src/scientia_x/independent_bv_verify.py').read_bytes()).hexdigest(),
            'solver_versions':{backend:importlib.metadata.version(backend) for backend in BACKENDS},
            'timeout_ms':timeout_ms,
            'historical_drat_index':{'sha256':hashlib.sha256(index_raw).hexdigest(),
                                     'proof_occurrences':len(index['aliases']),
                                     'distinct_proof_objects':len(index['objects'])},
            'replacement_minimal_proven':sum(r['replacement_minimal'] for r in replacements),
            'replacement_affected_occurrences':sum(len(r['accepted_rows']) for r in replacements),
            'replacement_pair_instruction_savings':sum(r['candidate_length']-len(r['collision_checks'][-1]['program']) for r in replacements),
            'replacement_occurrence_instruction_savings':sum((r['candidate_length']-len(r['collision_checks'][-1]['program']))*len(r['accepted_rows']) for r in replacements),
            'eligible_distinct_pairs':len(eligible),'skipped_distinct_pairs':len(groups)-len(eligible),
            'search':search_counts,'outcomes':dict(Counter(r['outcome'] for r in evidence)),
            'controls':control,'rows':evidence}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--timeout-ms',type=int,default=3000)
    args=parser.parse_args()
    result=audit(timeout_ms=args.timeout_ms)
    args.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2,sort_keys=True))


if __name__=='__main__':
    main()
