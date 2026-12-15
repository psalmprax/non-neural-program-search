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


def _boolean_catalog(n):
    """Full balanced complement-canonical permission grammar (n <= 4)."""
    size = 1 << n
    universe = (1 << size)-1
    cuts = tuple(sum(1 << x for x in range(size) if x & (1 << i)) for i in range(n))
    catalog = []
    for selected in combinations(range(1, size), size//2):
        table = sum(1 << x for x in selected)
        if all(table & cut and table & (universe ^ cut)
               and (universe ^ table) & cut and (universe ^ table) & (universe ^ cut)
               for cut in cuts):
            catalog.append(table)
    return tuple(sorted(catalog))


def anf_cost(n, table):
    """Sum monomial degrees in canonical GF(2) algebraic normal form.

    This is a declared synthetic cost, not a physical gate or latency cost.
    """
    if type(n) is not int or n not in (3, 4) or type(table) is not int or not 0 <= table < 1 << (1 << n):
        raise ValueError('invalid ANF table')
    coeff = [_bit(table, x) for x in range(1 << n)]
    for i in range(n):
        for x in range(1 << n):
            if x & (1 << i):
                coeff[x] ^= coeff[x ^ (1 << i)]
    return sum(x.bit_count() for x, v in enumerate(coeff) if v)


def milp_compare(n, slots, *, cost_model='anf', seconds=3, nodes=10000):
    """Full Boolean MILP comparator for independent single-response faults.

    Solver bounds/status are diagnostics, not formal certificates. A separately
    replayed incumbent is retained if the solver exhausts its budget. Certify
    optimum only when the independent packing/cheapest-operator bound meets
    the replayed cost. Time/node limits are solver limits, not OS enforcement.
    SciPy/HiGHS is an optional development comparator, imported lazily.
    """
    if (type(n) is not int or n not in (3, 4) or type(slots) is not int
            or not 1 <= slots <= 16 or cost_model not in ('unit', 'anf')
            or type(seconds) is not int or not 1 <= seconds <= 30
            or type(nodes) is not int or not 1 <= nodes <= 100000):
        raise ValueError('invalid MILP contract')
    size = 1 << n
    lower = next(k for k in range(1, 17) if size*(k+1) <= 1 << k)
    catalog = _boolean_catalog(n)
    costs = {t: 1 if cost_model == 'unit' else anf_cost(n, t) for t in catalog}
    bound = sum(sorted(costs.values())[:lower])
    best = None

    def consider(schedule):
        nonlocal best
        if (not schedule or len(schedule) > slots or any(t not in costs for t in schedule)):
            return
        check = replay(n, schedule)
        if check['correct'] != check['trajectories']:
            return
        candidate = (sum(costs[t] for t in schedule), tuple(sorted(schedule)))
        if best is None or candidate < best:
            best = candidate

    def receipt(solver):
        cost, schedule = best if best else (None, ())
        return dict(status=('IMPOSSIBLE_PACKING_BOUND' if slots < lower else
                            'CERTIFIED_OPTIMAL' if cost == bound else
                            'FEASIBLE_UNCERTIFIED' if best else 'UNRESOLVED'),
                    cost=cost, schedule=schedule, lower_bound=bound,
                    packing_slots=lower, catalog_size=len(catalog), solver=solver)

    if slots < lower:
        return receipt('NOT_RUN')
    # Conventional witnesses are available independently of the optimizer.
    if n == 3:
        consider((30, 102, 120, 172, 178, 202))
    else:
        consider(parity_bound(n, slots)['schedule'])
    try:
        import numpy as np
        from scipy.optimize import Bounds, LinearConstraint, milp
    except ImportError:
        return receipt('UNAVAILABLE')
    pairs = tuple(combinations(range(size), 2))
    matrix = np.asarray([[int(_bit(t, a) != _bit(t, b)) for t in catalog]
                         for a, b in pairs] + [[1]*len(catalog)], dtype=float)
    result = milp(np.asarray([costs[t] for t in catalog], dtype=float),
                  integrality=np.ones(len(catalog)), bounds=Bounds(0, 1),
                  constraints=LinearConstraint(matrix, [3]*len(pairs)+[lower],
                                               [np.inf]*len(pairs)+[slots]),
                  options=dict(time_limit=float(seconds), node_limit=nodes, mip_rel_gap=0.0))
    if result.x is not None and np.isfinite(result.x).all() and np.max(np.abs(result.x-np.rint(result.x))) <= 1e-6:
        consider(tuple(t for t, x in zip(catalog, result.x) if x > .5))
    return receipt(int(result.status))


def matched_schedule_search(n, slots, *, evaluations=128, seed=23):
    """Finite development comparator: uniform, mutation, obstruction guidance.

    All arms share the same catalog, start and exact schedule scoring budget.
    Count pair/slot scoring and the shared index construction separately;
    these are not matched wall/CPU/physical-resource budgets.
    """
    from random import Random
    if (type(n) is not int or n not in (3, 4) or type(slots) is not int
            or not 1 <= slots <= 16 or type(evaluations) is not int
            or not 1 <= evaluations <= 4096 or type(seed) is not int
            or not 0 <= seed < 2**32):
        raise ValueError('invalid comparison contract')
    pairs = tuple(combinations(range(1 << n), 2))
    catalog = _boolean_catalog(n)
    costs = {t: anf_cost(n, t) for t in catalog}
    separates = {t: tuple(int(_bit(t, a) != _bit(t, b)) for a, b in pairs)
                 for t in catalog}
    pools = tuple(tuple(t for t in catalog if separates[t][i]) for i in range(len(pairs)))
    initial = tuple(sorted(Random(seed).sample(catalog, slots)))

    def score(schedule):
        distances = tuple(map(sum, zip(*(separates[t] for t in schedule))))
        return (sum(max(0, 3-d) for d in distances), sum(costs[t] for t in schedule),
                schedule), distances

    arms = {}
    for arm in ('uniform', 'mutation', 'obstruction'):
        rng = Random(seed)
        best, distances = score(initial)
        selection_scans = 0
        for _ in range(evaluations-1):
            if arm == 'uniform':
                candidate = tuple(sorted(rng.sample(catalog, slots)))
            else:
                current = list(best[2])
                available = catalog
                if arm == 'obstruction' and min(distances) < 3:
                    available = pools[min(range(len(pairs)), key=lambda i: (distances[i], i))]
                # Bound selection by one pass, including the empty-pool case.
                selection_scans += len(available)
                choices = [t for t in available if t not in current]
                if choices:
                    current[rng.randrange(slots)] = rng.choice(choices)
                candidate = tuple(sorted(current))
            value, ds = score(candidate)
            if value < best:
                best, distances = value, ds
        check = replay(n, best[2])
        arms[arm] = dict(schedule=best[2], deficits=best[0], cost=best[1],
                         evaluations=evaluations, pair_slot_checks=evaluations*len(pairs)*slots,
                         selection_scans=selection_scans,
                         feasible=check['correct'] == check['trajectories'], distance=check['distance'])
    return dict(catalog_size=len(catalog), index_pair_checks=len(catalog)*len(pairs),
                arms=arms)


# Integer-scaled dual certificates for the finite full-Boolean cost model.
_DUAL_SCALE = 1_000_000


def _cost_problem(n, cost_model, domain_ids):
    if type(n) is not int or n not in (3, 4) or cost_model not in ('unit', 'anf'):
        raise ValueError('invalid finite cost model')
    catalog = _boolean_catalog(n)
    costs = tuple(1 if cost_model == 'unit' else anf_cost(n, t) for t in catalog)
    if domain_ids is None:
        domains, exclusions, distance = (0,)*len(catalog), (0,), 3
    else:
        if type(domain_ids) not in (tuple, list) or len(domain_ids) != len(catalog):
            raise ValueError('invalid full-catalog fault domains')
        domains = tuple(domain_ids)
        if len(domains) != len(catalog) or any(type(d) is not int or not 0 <= d < 4 for d in domains):
            raise ValueError('invalid full-catalog fault domains')
        labels = sorted(set(domains))
        if len(labels) < 3:
            raise ValueError('at least three fault domains required')
        # Every truth pair must differ outside ANY two domains. This is
        # equivalent to distinguishing it in at least three domains.
        exclusions = tuple((1 << a) | (1 << b) for a, b in combinations(labels, 2))
        distance = 1
    rows = tuple((a, b, mask) for a, b in combinations(range(1 << n), 2)
                 for mask in exclusions)
    lower = next(k for k in range(1, 17) if (1 << n)*(k+1) <= 1 << k)
    if domain_ids is not None:
        # Removing any two domains must leave an injective n-bit code.
        # Sum the necessary >=n surviving-slot inequalities over all pairs.
        count = len(labels)
        lower = max(lower, (count*n + count-3)//(count-2))
    return catalog, costs, domains, rows, distance, lower


def verify_cost_bound(n, weights, *, cost_model='anf', domain_ids=None):
    """Check a finite integer dual lower bound without trusting solver status.

    For 0<=x<=1 and Ax>=b, any nonnegative y gives
    c*x >= b*y - sum(max(0,(A^T*y)_j-c_j)). Weights are scaled integers.
    Reconstruct the full permission grammar and each coefficient, not a
    caller-supplied solver matrix. This certifies only the declared costs.
    """
    catalog, costs, domains, rows, distance, lower = _cost_problem(n, cost_model, domain_ids)
    if (type(weights) not in (tuple, list) or len(weights) != len(rows)+1
            or any(type(w) is not int or not 0 <= w <= 10**12 for w in weights)):
        raise ValueError('invalid dual certificate')
    weighted_rows = [[] for _ in range(4)]
    for (a, b, mask), weight in zip(rows, weights[:-1]):
        if weight:
            for d in range(4):
                if not mask & (1 << d):
                    weighted_rows[d].append((a, b, weight))
    numerator = distance*sum(weights[:-1])+lower*weights[-1]
    for t, cost, d in zip(catalog, costs, domains):
        total = weights[-1]+sum(w for a, b, w in weighted_rows[d] if _bit(t, a) != _bit(t, b))
        numerator -= max(0, total-cost*_DUAL_SCALE)
    # Integer costs allow a conservative ceiling of the rational bound.
    return max(sum(sorted(costs)[:lower]), -(-numerator//_DUAL_SCALE))


def certified_cost_compare(n, slots, *, cost_model='anf', domain_ids=None, seconds=3, nodes=10000,
                           proof_work=500000):
    """Full nonlinear finite comparator with independently replayable bounds.

    A grouped fault may flip any subset of one declared response domain.
    Grouped replay is limited to eleven selected operators. LP and MILP each
    get the declared solver time, not an OS-level total resource guarantee.
    The bound verifier uses integer arithmetic even if the LP is inaccurate.
    """
    if (type(slots) is not int or not 1 <= slots <= (11 if domain_ids is not None else 16)
            or type(seconds) is not int or not 1 <= seconds <= 30
            or type(nodes) is not int or not 1 <= nodes <= 100000
            or type(proof_work) is not int or not 0 <= proof_work <= MAX_WORK):
        raise ValueError('invalid certified optimization limits')
    catalog, costs, domains, rows, distance, lower = _cost_problem(n, cost_model, domain_ids)
    # All solver, bound and replay arms must share the same validated fault
    # model, even if the caller changes a mutable domain assignment later.
    domain_ids = None if domain_ids is None else domains
    cost_map, domain_map = dict(zip(catalog, costs)), dict(zip(catalog, domains))
    best = None
    weights = (0,)*(len(rows)+1)

    def consider(schedule):
        nonlocal best
        if not schedule or len(schedule) > slots or len(set(schedule)) != len(schedule) or any(t not in cost_map for t in schedule):
            return
        check = (replay(n, schedule) if domain_ids is None else
                 replay_domain_faults(n, schedule, [domain_map[t] for t in schedule]))
        if check['correct'] == check['trajectories']:
            candidate = (sum(cost_map[t] for t in schedule), tuple(sorted(schedule)))
            if best is None or candidate < best:
                best = candidate

    def receipt(lp, solver):
        bound = verify_cost_bound(n, weights, cost_model=cost_model, domain_ids=domain_ids)
        dual_bound, proof, spent = bound, None, 0
        while best and best[0] > bound and spent < proof_work:
            proof = certify_below_cost(n, slots, best[0]-1, cost_model=cost_model,
                                       domain_ids=domain_ids, max_work=proof_work-spent)
            spent += proof['work']
            if proof['status'] == 'NO_CODE_AT_OR_BELOW_COST':
                bound = best[0]
                break
            if proof['status'] != 'FEASIBLE':
                break
            consider(proof['schedule'])
        cost, schedule = best if best else (None, ())
        if best and bound > cost:
            raise ArithmeticError('verified bound contradicts replayed incumbent')
        return dict(status=('IMPOSSIBLE_PACKING_BOUND' if slots < lower else
                            'CERTIFIED_OPTIMAL' if best and cost == bound else
                            'FEASIBLE_UNCERTIFIED' if best else 'UNRESOLVED'),
                    cost=cost, schedule=schedule, lower_bound=bound, dual_weights=weights,
                    dual_lower_bound=dual_bound, exact_proof=proof, proof_work=spent,
                    catalog_size=len(catalog), lp_status=lp, solver_status=solver)

    if slots < lower:
        return receipt('NOT_RUN', 'NOT_RUN')
    if n == 3:
        consider((30, 102, 120, 172, 178, 202))
    else:
        consider(parity_bound(n, slots)['schedule'])
    if domain_ids is not None:
        masks = tuple(m for m in range(1, 1 << n) if m.bit_count() >= 2)
        tables = {m: sum(((x & m).bit_count() % 2) << x for x in range(1 << n)) for m in masks}
        known = weighted_parity(n, slots, {m: cost_map[t] for m, t in tables.items()},
                                {m: domain_map[t] for m, t in tables.items()})
        consider(known['schedule'])
    try:
        import numpy as np
        from scipy.optimize import Bounds, LinearConstraint, linprog, milp
    except ImportError:
        return receipt('UNAVAILABLE', 'UNAVAILABLE')
    tables = np.asarray(catalog, dtype=np.int64)
    domain_bits = 1 << np.asarray(domains, dtype=np.int64)
    matrix = np.empty((len(rows)+1, len(catalog)), dtype=np.int8)
    for i, (a, b, mask) in enumerate(rows):
        matrix[i] = (((tables >> a) ^ (tables >> b)) & 1) & ((domain_bits & mask) == 0)
    matrix[-1] = 1
    rhs = [distance]*len(rows)+[lower]
    lp = linprog(costs, A_ub=-matrix, b_ub=-np.asarray(rhs), bounds=(0, 1),
                 method='highs', options={'time_limit': float(seconds)})
    dual = getattr(getattr(lp, 'ineqlin', None), 'marginals', None)
    if dual is not None and np.isfinite(dual).all():
        weights = tuple(min(10**12, max(0, int(round(-float(v)*_DUAL_SCALE)))) for v in dual)
    result = milp(costs, integrality=np.ones(len(catalog)), bounds=Bounds(0, 1),
                  constraints=LinearConstraint(matrix, rhs, [np.inf]*len(rows)+[slots]),
                  options=dict(time_limit=float(seconds), node_limit=nodes, mip_rel_gap=0.0))
    if result.x is not None and np.isfinite(result.x).all() and np.max(np.abs(result.x-np.rint(result.x))) <= 1e-6:
        consider(tuple(t for t, x in zip(catalog, result.x) if x > .5))
    return receipt(int(lp.status), int(result.status))


def certify_below_cost(n, slots, cutoff, *, cost_model='anf', domain_ids=None, max_work=MAX_WORK):
    """Independent bounded exact search for a code of integer cost <= cutoff.

    Search the full distinct Boolean grammar, in nondecreasing cost order.
    Prune only by the packing bound, remaining minimum costs and necessary
    suffix coverage. Count search nodes and attempted extensions. Exhaustion
    never certifies infeasibility. No dependence on a numerical solver.
    """
    if (type(slots) is not int or not 1 <= slots <= (11 if domain_ids is not None else 16)
            or type(cutoff) is not int or not 0 <= cutoff <= 512
            or type(max_work) is not int or not 1 <= max_work <= MAX_WORK):
        raise ValueError('invalid exact cost proof budget')
    catalog, costs, domains, rows, distance, lower = _cost_problem(n, cost_model, domain_ids)
    if domain_ids is not None:
        return _certify_grouped(n, slots, cutoff, catalog, costs, domains, lower, max_work)
    cheapest = sorted(costs)
    threshold = cutoff-sum(cheapest[:lower-1])
    ordered = sorted((c, t, d) for t, c, d in zip(catalog, costs, domains) if c <= threshold)
    full = (1 << len(rows))-1
    covers = tuple(sum(1 << i for i, (a, b, mask) in enumerate(rows)
                       if not mask & (1 << d) and _bit(t, a) != _bit(t, b))
                   for c, t, d in ordered)
    suffix = [(0, 0, 0)]*(len(ordered)+1)
    prefix = [0]
    for cost, _, _ in ordered:
        prefix.append(prefix[-1]+cost)
    for i in range(len(ordered)-1, -1, -1):
        a, b, c = suffix[i+1]; v = covers[i]
        suffix[i] = (a | v, b | (a & v), c | (b & v))
    work, found = 0, None

    def tick():
        nonlocal work
        if work == max_work:
            raise ArithmeticError('exact cost proof budget exhausted')
        work += 1

    def visit(start, remaining, chosen, a, b, c):
        nonlocal found
        tick()
        if (a if distance == 1 else c) == full and len(chosen) >= lower:
            found = tuple(sorted(ordered[i][1] for i in chosen))
            return True
        if len(chosen) == slots:
            return False
        need = max(1, lower-len(chosen))
        if start+need > len(ordered) or prefix[start+need]-prefix[start] > remaining:
            return False
        sa, sb, sc = suffix[start]
        possible = (a | sa) if distance == 1 else (c | (b & sa) | (a & sb) | sc)
        if possible != full:
            return False
        for i in range(start, len(ordered)-need+1):
            tick()
            if prefix[i+need]-prefix[i] > remaining:
                break
            v = covers[i]
            if visit(i+1, remaining-ordered[i][0], chosen+(i,), a | v, b | (a & v), c | (b & v)):
                return True
        return False

    if slots < lower or sum(cheapest[:lower]) > cutoff:
        return dict(status='NO_CODE_AT_OR_BELOW_COST', work=0, schedule=(), cutoff=cutoff)
    try:
        visit(0, cutoff, (), 0, 0, 0)
    except ArithmeticError:
        return dict(status='UNRESOLVED_BUDGET', work=work, schedule=(), cutoff=cutoff)
    if found is not None:
        cost_map, domain_map = dict(zip(catalog, costs)), dict(zip(catalog, domains))
        check = (replay(n, found) if domain_ids is None else replay_domain_faults(
            n, found, [domain_map[t] for t in found]))
        if check['correct'] != check['trajectories'] or sum(cost_map[t] for t in found) > cutoff:
            raise ArithmeticError('exact search witness failed independent replay')
    return dict(status='FEASIBLE' if found else 'NO_CODE_AT_OR_BELOW_COST',
                work=work, schedule=found or (), cutoff=cutoff)


def _certify_grouped(n, slots, cutoff, catalog, costs, domains, lower, max_work):
    """Exact domain-portfolio join for three or four fixed fault domains.

    Removing any two domains must leave an injective code. Enumerate all
    possible counts satisfying this necessary information bound, then join
    domain-local portfolios of equal count. Equivalent coverage at greater
    cost is dominated because domains have disjoint operator identities.
    Count pattern visits, portfolio extensions and join attempts separately
    from the shared catalog and coverage preprocessing.
    """
    from itertools import product
    labels = sorted(set(domains))
    width = len(labels)-2
    pairs = tuple(combinations(range(1 << n), 2))
    full = (1 << len(pairs))-1
    groups = [sorted((c, t) for t, c, d in zip(catalog, costs, domains) if d == label)
              for label in labels]
    prefix = []
    for group in groups:
        sums = [0]
        for c, _ in group:
            sums.append(sums[-1]+c)
        prefix.append(sums)
    work, found = 0, None

    def tick():
        nonlocal work
        if work == max_work:
            raise ArithmeticError('grouped proof budget exhausted')
        work += 1

    def portfolios(i, count, cap):
        group, sums, best = groups[i], prefix[i], {}
        # Every table in a feasible local portfolio must leave enough cost
        # for the other count-1 cheapest tables (a relaxed lower bound).
        limit = cap-sums[max(0, count-1)]
        selected = [(c, t, sum(1 << j for j, (a, b) in enumerate(pairs)
                               if _bit(t, a) != _bit(t, b)))
                    for c, t in group if c <= limit]

        def visit(start, need, cost, coverage, tables):
            if not need:
                if width == 1 and coverage != full:
                    return
                key = (cost, tables)
                if coverage not in best or key < best[coverage]:
                    best[coverage] = key
                return
            if start+need > len(selected) or cost+sums[start+need]-sums[start] > cap:
                return
            for j in range(start, len(selected)-need+1):
                tick()
                if cost+sums[j+need]-sums[j] > cap:
                    break
                c, t, cover = selected[j]
                visit(j+1, need-1, cost+c, coverage | cover, tables+(t,))
        visit(0, count, 0, 0, ())
        return sorted((cost, tables, coverage) for coverage, (cost, tables) in best.items())

    def join(arms, remaining, chosen):
        nonlocal found
        if not arms:
            found = tuple(sorted(t for _, tables, _ in chosen for t in tables))
            return True
        tail_cost = sum(arm[0][0] for arm in arms[1:])
        for candidate in arms[0]:
            tick()
            cost, _, coverage = candidate
            if cost+tail_cost > remaining:
                break
            if width == 2 and any(coverage | prior[2] != full for prior in chosen):
                continue
            if join(arms[1:], remaining-cost, chosen+(candidate,)):
                return True
        return False

    def receipt(status):
        return dict(status=status, work=work, schedule=found or (), cutoff=cutoff)

    if slots < lower or sum(sorted(costs)[:lower]) > cutoff:
        return receipt('NO_CODE_AT_OR_BELOW_COST')
    try:
        for counts in product(*(range(min(slots, len(g))+1) for g in groups)):
            tick()
            if (not lower <= sum(counts) <= slots
                    or any(sum(counts[i] for i in indices) < n
                           for indices in combinations(range(len(labels)), width))):
                continue
            minimum = sum(s[k] for s, k in zip(prefix, counts))
            if minimum > cutoff:
                continue
            arms = [portfolios(i, k, prefix[i][k]+cutoff-minimum) for i, k in enumerate(counts)]
            if all(arms) and join(sorted(arms, key=len), cutoff, ()):
                break
    except ArithmeticError:
        return receipt('UNRESOLVED_BUDGET')
    if found is not None:
        cost_map, domain_map = dict(zip(catalog, costs)), dict(zip(catalog, domains))
        check = replay_domain_faults(n, found, [domain_map[t] for t in found])
        if check['correct'] != check['trajectories'] or sum(cost_map[t] for t in found) > cutoff:
            raise ArithmeticError('grouped proof witness failed independent replay')
    return receipt('FEASIBLE' if found else 'NO_CODE_AT_OR_BELOW_COST')
