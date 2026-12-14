"""015B development-only finite code synthesis; not a physical oracle.

Greedy joint row/column generation, with exact finite replay. A successful
code is a feasibility witness, not an optimality certificate unless it
matches the independent packing lower bound.
"""
from itertools import combinations

MAX_WORK = 2_000_000
MAX_SCORES = 10_000_000


def _bit(table, x):
    return (table >> x) & 1


def _distance(schedule, a, b):
    return sum(_bit(t, a) != _bit(t, b) for t in schedule)


def synthesize(n, slots, *, arm='joint', max_work=MAX_WORK,
               max_scores=MAX_SCORES):
    """Count raw candidate tables inspected (including inadmissible ones).

    Arms share the grammar, tie-break and cost per call. Full eagerly loads
    all operators/all pairs; rows loads all operators but adds violated pairs;
    joint generates operators on demand for the current violated pairs.
    joint_batch adds the entire most-deficient pair frontier. A separate
    score budget bounds pair/operator evaluations, not total CPU time.
    Budget exhaustion and greedy failure are abstentions, never infeasibility.
    """
    if (type(n) is not int or n not in (3, 4) or type(slots) is not int
            or not 1 <= slots <= 16 or type(max_work) is not int
            or not 1 <= max_work <= MAX_WORK or type(max_scores) is not int
            or not 1 <= max_scores <= MAX_SCORES
            or arm not in ('full', 'rows', 'joint', 'joint_batch')):
        raise ValueError('invalid finite synthesis contract')
    size = 1 << n
    pairs = tuple(combinations(range(size), 2))
    lower = next(k for k in range(1, 17) if size * (k + 1) <= 1 << k)
    used = scores = 0
    schedule = []
    active = set(pairs if arm == 'full' else ())

    def receipt(status):
        return dict(status=status, schedule=tuple(schedule), work=used,
                    active_pairs=len(active), lower_bound=lower, score_evaluations=scores,
                    optimal=status == 'FEASIBLE' and len(schedule) == lower)

    if slots < lower:
        return receipt('IMPOSSIBLE_PACKING_BOUND')

    def scan():
        nonlocal used
        # Charge before inspecting each raw balanced truth table.
        for ones in combinations(range(1, size), size // 2):
            if used >= max_work:
                raise ArithmeticError('operator work exhausted')
            used += 1
            table = sum(1 << x for x in ones)
            if all(any(_bit(table, x) == v and (x >> i) & 1 == b
                       for x in range(size))
                   for i in range(n) for v in (0, 1) for b in (0, 1)):
                yield table

    try:
        catalog = tuple(scan()) if arm in ('full', 'rows') else None
        while True:
            violations = [p for p in pairs if _distance(schedule, *p) < 3]
            if not violations:
                return receipt('FEASIBLE')
            if len(schedule) == slots:
                return receipt('UNRESOLVED_GREEDY')
            # Add the lexicographically first most deficient pair.
            if arm == 'joint_batch':
                least = min(_distance(schedule, *p) for p in violations)
                active.update(p for p in violations if _distance(schedule, *p) == least)
            else:
                active.add(min(violations, key=lambda p: (_distance(schedule, *p), p)))
            needed = sorted(active.intersection(violations))
            best, score = None, 0
            for table in (catalog if catalog is not None else scan()):
                if table in schedule:
                    continue
                if scores + len(needed) > max_scores:
                    return receipt('UNRESOLVED_SCORE_BUDGET')
                scores += len(needed)
                gain = sum(_bit(table, a) != _bit(table, b) for a, b in needed)
                if gain > score:
                    best, score = table, gain
                    # The first maximum possible score is a certified best
                    # greedy choice; no need to generate the unused suffix.
                    if score == len(needed):
                        break
            if best is None:
                return receipt('UNRESOLVED_GREEDY')
            schedule.append(best)
    except ArithmeticError:
        return receipt('UNRESOLVED_BUDGET')


def replay(n, schedule):
    """Independent scalar checks of permissions and all one-flip trajectories."""
    if type(n) is not int or n not in (3, 4) or type(schedule) not in (tuple, list):
        raise ValueError('invalid replay contract')
    size = 1 << n
    if not 1 <= len(schedule) <= 16 or any(type(t) is not int or not 0 <= t < 1 << size for t in schedule):
        raise ValueError('invalid schedule')
    if len(set(schedule)) != len(schedule):
        raise ValueError('duplicate operator')
    words = [tuple((t // (2 ** x)) % 2 for t in schedule) for x in range(size)]
    for col in zip(*words):
        if col[0] or sum(col) != size // 2:
            raise ValueError('unbalanced or noncanonical operator')
        for i in range(n):
            for v in (0, 1):
                if len({(x // (2 ** i)) % 2 for x, y in enumerate(col) if y == v}) != 2:
                    raise ValueError('singleton exposure')
    distance = min(sum(x != y for x, y in zip(a, b)) for a, b in combinations(words, 2))
    correct = 0
    for truth, word in enumerate(words):
        for fault in range(-1, len(schedule)):
            received = tuple(v ^ int(i == fault) for i, v in enumerate(word))
            survivors = [j for j, candidate in enumerate(words)
                         if sum(a != b for a, b in zip(received, candidate)) <= 1]
            correct += survivors == [truth]
    return dict(distance=distance, correct=correct, trajectories=size * (len(schedule) + 1))


def parity_bound(n, slots, *, max_work=MAX_WORK):
    """Search the distinct non-singleton parity subgrammar at increasing size.

    Linear distance depends only on nonzero XOR differences. Each candidate
    charges one subset inspection; this is not comparable to raw table work.
    Optimality across the Boolean grammar is claimed only at the packing bound.
    """
    if (type(n) is not int or n not in (3, 4) or type(slots) is not int
            or not 1 <= slots <= 16 or type(max_work) is not int
            or not 1 <= max_work <= MAX_WORK):
        raise ValueError('invalid parity synthesis contract')
    size = 1 << n
    lower = next(k for k in range(1, 17) if size * (k + 1) <= 1 << k)
    masks = tuple(m for m in range(1, size) if m.bit_count() >= 2)
    work = 0

    def receipt(status, selected=()):
        schedule = tuple(sum(((x & m).bit_count() % 2) << x
                             for x in range(size)) for m in selected)
        return dict(status=status, masks=selected, schedule=schedule,
                    subset_inspections=work, lower_bound=lower,
                    optimal=status == 'FEASIBLE' and len(schedule) == lower)

    if slots < lower:
        return receipt('IMPOSSIBLE_PACKING_BOUND')
    for count in range(lower, min(slots, len(masks)) + 1):
        for selected in combinations(masks, count):
            if work == max_work:
                return receipt('UNRESOLVED_BUDGET')
            work += 1
            if all(sum((m & d).bit_count() % 2 for m in selected) >= 3
                   for d in range(1, size)):
                return receipt('FEASIBLE', selected)
    return receipt('NO_CODE_IN_PARITY_SUBGRAMMAR')


def weighted_parity(n, slots, costs, domains, *, max_work=MAX_WORK):
    """Exact bounded weighted subset search in the distinct parity grammar.

    costs and domains map every permitted mask to a positive integer cost
    and a domain ID. One fault may flip any subset of a single domain's
    responses. Two codewords are distinguishable iff their difference
    intersects at least three domains. Exhaustion is not an optimum proof.
    """
    if (type(n) is not int or n not in (3, 4) or type(slots) is not int
            or not 1 <= slots <= 16 or type(max_work) is not int
            or not 1 <= max_work <= MAX_WORK):
        raise ValueError('invalid weighted search budget')
    masks = tuple(m for m in range(1, 1 << n) if m.bit_count() >= 2)
    if (type(costs) is not dict or type(domains) is not dict
            or len(costs) != len(masks) or len(domains) != len(masks)
            or any(type(m) is not int for m in (*costs, *domains))
            or set(costs) != set(masks) or set(domains) != set(masks)
            or any(type(v) is not int or not 1 <= v <= 1000000 for v in costs.values())
            or any(type(v) is not int or not 0 <= v <= 31 for v in domains.values())):
        raise ValueError('invalid cost/domain contract')
    work, best = 0, None
    lower = next(k for k in range(1, 17) if (1 << n)*(k+1) <= 1 << k)

    def receipt(status):
        selected = best[2] if best is not None else ()
        return dict(status=status, masks=selected, cost=best[0] if best else None,
                    schedule=tuple(sum(((x & m).bit_count() % 2) << x
                                       for x in range(1 << n)) for m in selected),
                    work=work, lower_bound=lower)

    if slots < lower:
        return receipt('IMPOSSIBLE_PACKING_BOUND')
    for count in range(lower, min(slots, len(masks))+1):
        for selected in combinations(masks, count):
            if work == max_work:
                return receipt('UNRESOLVED_BUDGET')
            work += 1
            key = (sum(costs[m] for m in selected), count, selected)
            if best is not None and key >= best:
                continue
            if all(len({domains[m] for m in selected if (m & d).bit_count() % 2}) >= 3
                   for d in range(1, 1 << n)):
                best = key
    return receipt('OPTIMAL_PARITY_SUBGRAMMAR' if best else 'NO_CODE_IN_PARITY_SUBGRAMMAR')


def replay_domain_faults(n, schedule, domain_ids):
    """Scalar exhaustive channel replay, independently of the search test."""
    if type(schedule) not in (tuple, list) or not 1 <= len(schedule) <= 11:
        raise ValueError('weighted replay schedule limit')
    # Reuse the independent permission checks before enumerating domain errors.
    replay(n, schedule)
    if (type(domain_ids) not in (tuple, list) or len(domain_ids) != len(schedule)
            or any(type(i) is not int or not 0 <= i <= 31 for i in domain_ids)):
        raise ValueError('invalid replay domains')
    errors = {0}
    for domain in set(domain_ids):
        positions = [i for i, d in enumerate(domain_ids) if d == domain]
        for count in range(1, len(positions)+1):
            for selected in combinations(positions, count):
                errors.add(sum(1 << i for i in selected))
    decoder = {}
    ambiguous = set()
    trajectories = []
    for truth in range(1 << n):
        word = sum(((t // (2 ** truth)) % 2) << i for i, t in enumerate(schedule))
        for error in sorted(errors):
            received = word ^ error
            if received in decoder and decoder[received] != truth:
                ambiguous.add(received)
            decoder[received] = truth
            trajectories.append((truth, received))
    return dict(correct=sum(r not in ambiguous and decoder[r] == x for x, r in trajectories),
                trajectories=len(trajectories), error_patterns=len(errors),
                ambiguous_words=len(ambiguous))
