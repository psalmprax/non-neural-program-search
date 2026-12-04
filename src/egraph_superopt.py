"""Real E-Graph Equality Saturation + DAG-Aware SSA Extraction + Ruler-Style Verified Rewrite Mining
over 64-bit machine operations (`voc_b64`).

Verification contract (NEVER mislabels randomized checks as proofs):
  - Default `require_z3=True` mandates formal proofs:
      * When `z3` is installed: proves universal 64-bit equivalence over all 2^(64*nin) inputs ("method": "z3", "proved": True).
      * When `z3` is absent AND both programs use ONLY lane-wise bitwise operations {NOT, AND, OR, XOR, ANDN}
        (1 <= nin <= 6): proves universal 64-bit equivalence mathematically via exact 2^nin truth-table
        evaluation ("method": "exact_bitwise_tt", "proved": True).
      * When `z3` is absent AND any carry/shift/arithmetic/comparison op appears: RAISES `Z3RequiredError`
        when `require_z3=True`!
  - Only when a caller explicitly passes `require_z3=False` does unverified edge+random sampling run,
    and it is ALWAYS tagged `"proved": False, "method": "unverified_sampled"`.
"""
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import superopt  # noqa: E402
import voc_b64 as V  # noqa: E402

OP = {name: i for i, name in enumerate(V.NAMES)}
ARITY = {name: len(f[1]) for name, f in zip(V.NAMES, V.FUNCS)}
BITWISE_OPS = frozenset({"NOT", "AND", "OR", "XOR", "ANDN"})
BITWISE_IDS = frozenset(OP[n] for n in BITWISE_OPS)


class Z3RequiredError(RuntimeError):
    """Raised when a formal proof is required for non-bitwise 64-bit operations but z3-solver is unavailable."""


def has_z3():
    try:
        import z3  # noqa: F401
        return True
    except ImportError:
        return False


def is_pure_bitwise(prog):
    """True iff every instruction in `prog` is a lane-wise bitwise operation (zero cross-bit carries/shifts)."""
    return all(f in BITWISE_IDS for f, _ in prog)


def exact_bitwise_prove(prog_a, prog_b, nin):
    """Exact mathematical proof of universal 64-bit equivalence over ALL 2^(64*nin) inputs for pure lane-wise
    bitwise programs (1 <= nin <= 6). Because bitwise ops act identically and independently on all 64 bit lanes,
    universal 64-bit equivalence holds iff all 2^nin single-bit assignments agree.

    Returns (is_equiv, cex_or_None).
    """
    if not (1 <= nin <= 6):
        raise ValueError("exact_bitwise_prove supports 1 <= nin <= 6")
    if not (is_pure_bitwise(prog_a) and is_pure_bitwise(prog_b)):
        raise ValueError("exact_bitwise_prove requires purely bitwise programs")
    # Pack all 2^nin truth-table rows into the lower 2^nin bits of 64-bit lane masks
    n_rows = 1 << nin
    ins = []
    for k in range(nin):
        mask = 0
        for row in range(n_rows):
            if (row >> k) & 1:
                mask |= 1 << row
        ins.append(V.s64(mask))
    va = V.u(superopt.run_prog(prog_a, ins))
    vb = V.u(superopt.run_prog(prog_b, ins))
    diff = (va ^ vb) & ((1 << n_rows) - 1)
    if diff == 0:
        return True, None
    # Extract concrete 64-bit counterexample (replicated across all 64 bits: 0 or -1)
    bad_row = (diff & -diff).bit_length() - 1
    cex = tuple(-1 if ((bad_row >> k) & 1) else 0 for k in range(nin))
    return False, cex


def edge_inputs(nin, seed=0, n_rand=2000):
    rng = random.Random(seed)
    edges = [
        0, 1, -1, 2, -2, 3, 7, 15, 16, 31, 32, 63, 64, 127, 128, 255,
        (1 << 63) - 1, -(1 << 63), 0x5555555555555555, V.s64(0xAAAAAAAAAAAAAAAA),
        0x3333333333333333, 0x0F0F0F0F0F0F0F0F, 0x0101010101010101,
    ]
    if nin == 1:
        pts = [(x,) for x in edges]
        pts += [(V._number(rng),) for _ in range(n_rand)]
        return pts
    if nin == 2:
        diverse = [
            (0, 0), (1, -1), (-1, 1), (-1, -1),
            (0x5555555555555555, 0x3333333333333333),
            ((1 << 63) - 1, -(1 << 63)),
            (7, 15), (V.s64(0xAAAAAAAAAAAAAAAA), 0x0F0F0F0F0F0F0F0F),
        ]
        div_set = set(diverse)
        grid = [(edges[i], edges[j]) for i in range(min(12, len(edges))) for j in range(min(12, len(edges)))]
        pts = diverse + [p for p in grid if p not in div_set]
        pts += [(V._number(rng), V._number(rng)) for _ in range(n_rand)]
        return pts
    pts = [tuple(edges[(i + k) % len(edges)] for k in range(nin)) for i in range(min(24, len(edges)))]
    pts += [tuple(V._number(rng) for _ in range(nin)) for _ in range(n_rand)]
    return pts


def verify_equiv(prog_a, prog_b, nin, require_z3=True, z3_ms=15000, n_rand=10000, seed=0):
    """Verify full-program equivalence of prog_a and prog_b on all 64-bit inputs.

    Returns dict:
      {"equiv": bool, "proved": bool, "method": str, "cex": tuple_or_None}

    When `require_z3=True` (default):
      - Uses Z3 if installed -> proved=True, method="z3".
      - Uses exact truth-table proof if both programs are purely bitwise -> proved=True, method="exact_bitwise_tt".
      - Otherwise RAISES `Z3RequiredError` (never fakes a proof with randomized testing).
    """
    if has_z3():
        import z3
        ctx = z3.Context()
        xs = [z3.BitVec(f"x{i}", 64, ctx) for i in range(nin)]
        s = z3.Solver(ctx=ctx)
        s.set("timeout", int(z3_ms))
        s.add(superopt.to_z3(prog_a, xs) != superopt.to_z3(prog_b, xs))
        res = s.check()
        if res == z3.unsat:
            return {"equiv": True, "proved": True, "method": "z3", "cex": None}
        if res == z3.sat:
            m = s.model()
            cex = tuple(V.s64(m.eval(x, model_completion=True).as_long()) for x in xs)
            return {"equiv": False, "proved": True, "method": "z3", "cex": cex}
        return {"equiv": False, "proved": False, "method": "z3_unknown", "cex": None}

    if is_pure_bitwise(prog_a) and is_pure_bitwise(prog_b) and 1 <= nin <= 6:
        ok, cex = exact_bitwise_prove(prog_a, prog_b, nin)
        return {"equiv": ok, "proved": True, "method": "exact_bitwise_tt", "cex": cex}

    if require_z3:
        raise Z3RequiredError(
            "z3-solver is required for formal 64-bit equivalence proofs of non-bitwise operations. "
            "Install `z3-solver` (or pass require_z3=False for explicit unverified_sampled mode)."
        )

    for ins in edge_inputs(nin, seed=seed, n_rand=n_rand):
        if superopt.run_prog(prog_a, ins) != superopt.run_prog(prog_b, ins):
            return {"equiv": False, "proved": False, "method": "unverified_sampled", "cex": ins}
    return {"equiv": True, "proved": False, "method": "unverified_sampled", "cex": None}


def dce(prog, nin):
    """Dead-code elimination preserving the final output of straight-line SSA `prog`."""
    if not prog:
        return []
    live = {nin + len(prog) - 1}
    for idx in range(len(prog) - 1, -1, -1):
        vid = nin + idx
        if vid in live:
            for a in prog[idx][1]:
                live.add(a)
    remap = {i: i for i in range(nin)}
    out = []
    for idx, (f, args) in enumerate(prog):
        vid = nin + idx
        if vid in live:
            remap[vid] = nin + len(out)
            out.append((f, tuple(remap[a] for a in args)))
    return out


# --------------------------------------------------------------------------------- Pattern <-> SSA Helpers
def pat_size(pat):
    """Number of operator nodes in a pattern (pattern variables ('?', name) cost 0)."""
    if pat[0] == "?":
        return 0
    return 1 + sum(pat_size(k) for k in pat[1])


def pat_vars(pat):
    if pat[0] == "?":
        return {pat[1]}
    out = set()
    for k in pat[1]:
        out |= pat_vars(k)
    return out


def pat_show(pat):
    if pat[0] == "?":
        return f"?{pat[1]}"
    return f"{pat[0]}({', '.join(pat_show(k) for k in pat[1])})"


def pat_to_ssa(pat, var_order):
    """Compile a pattern tree over `var_order` (e.g. ['a', 'b']) into a straight-line voc_b64 SSA program
    plus its output variable index (which may be an input index < nin if pat is just a variable)."""
    vmap = {v: i for i, v in enumerate(var_order)}
    prog = []
    memo = {}

    def emit(p):
        if p in memo:
            return memo[p]
        if p[0] == "?":
            return vmap[p[1]]
        op_id = OP[p[0]]
        args = tuple(emit(k) for k in p[1])
        vid = len(var_order) + len(prog)
        prog.append((op_id, args))
        memo[p] = vid
        return vid

    out_vid = emit(pat)
    return prog, out_vid


def _eval_pat_ssa(pat, var_order, ins):
    prog, out_vid = pat_to_ssa(pat, var_order)
    if not prog:
        return ins[out_vid]
    return superopt.run_prog(prog, ins)


def _verify_rule_pats(lhs, rhs, var_order, require_z3=True, z3_ms=10000):
    """Formally verify rewrite rule `lhs == rhs` over `var_order`."""
    nin = len(var_order)
    pl, out_l = pat_to_ssa(lhs, var_order)
    pr, out_r = pat_to_ssa(rhs, var_order)
    # If either side is a bare variable (empty SSA), verify via Z3 or exact bitwise / direct eval
    if not pl or not pr:
        # Wrap bare variable x_k safely for verify_equiv using identity on non-empty side?
        # Better: handle bare variable directly in Z3 / exact_bitwise / sampling!
        def eval_side(prog, out_vid, ins):
            return ins[out_vid] if not prog else superopt.run_prog(prog, ins)

        if has_z3():
            import z3
            ctx = z3.Context()
            xs = [z3.BitVec(f"x{i}", 64, ctx) for i in range(nin)]
            el = xs[out_l] if not pl else superopt.to_z3(pl, xs)
            er = xs[out_r] if not pr else superopt.to_z3(pr, xs)
            s = z3.Solver(ctx=ctx)
            s.set("timeout", int(z3_ms))
            s.add(el != er)
            res = s.check()
            if res == z3.unsat:
                return {"equiv": True, "proved": True, "method": "z3", "cex": None}
            if res == z3.sat:
                m = s.model()
                cex = tuple(V.s64(m.eval(x, model_completion=True).as_long()) for x in xs)
                return {"equiv": False, "proved": True, "method": "z3", "cex": cex}
            return {"equiv": False, "proved": False, "method": "z3_unknown", "cex": None}

        if is_pure_bitwise(pl) and is_pure_bitwise(pr) and 1 <= nin <= 6:
            n_rows = 1 << nin
            ins = []
            for k in range(nin):
                mask = 0
                for row in range(n_rows):
                    if (row >> k) & 1:
                        mask |= 1 << row
                ins.append(V.s64(mask))
            va = V.u(eval_side(pl, out_l, ins))
            vb = V.u(eval_side(pr, out_r, ins))
            diff = (va ^ vb) & ((1 << n_rows) - 1)
            if diff == 0:
                return {"equiv": True, "proved": True, "method": "exact_bitwise_tt", "cex": None}
            bad_row = (diff & -diff).bit_length() - 1
            cex = tuple(-1 if ((bad_row >> k) & 1) else 0 for k in range(nin))
            return {"equiv": False, "proved": True, "method": "exact_bitwise_tt", "cex": cex}

        if require_z3:
            raise Z3RequiredError(
                "z3-solver is required for formal 64-bit proofs of non-bitwise rewrite rules."
            )
        for ins in edge_inputs(nin, seed=0, n_rand=4000):
            if eval_side(pl, out_l, ins) != eval_side(pr, out_r, ins):
                return {"equiv": False, "proved": False, "method": "unverified_sampled", "cex": ins}
        return {"equiv": True, "proved": False, "method": "unverified_sampled", "cex": None}

    return verify_equiv(pl, pr, nin, require_z3=require_z3, z3_ms=z3_ms, n_rand=4000)


# --------------------------------------------------------------------------------- Real E-Graph (egg-style)
class EGraph:
    """Hashconsed E-Graph with union-find, congruence-closure rebuild, e-matching, equality saturation,
    and DAG-aware SSA extraction (counting shared common subexpressions once)."""

    def __init__(self):
        self.parent = []          # union-find parent pointers
        self.hashcons = {}        # canonical ENode -> eclass id
        self.classes = {}         # canonical eclass id -> set[ENode]
        self.parents = {}         # canonical eclass id -> list[(ENode, eclass_id)]
        self.worklist = []        # dirty eclass ids pending congruence closure

    def find(self, cid):
        p = self.parent
        root = cid
        while p[root] != root:
            root = p[root]
        while p[cid] != root:
            nxt = p[cid]
            p[cid] = root
            cid = nxt
        return root

    def canonicalize(self, enode):
        op, kids = enode
        return (op, tuple(self.find(c) for c in kids))

    def add(self, enode):
        enode = self.canonicalize(enode)
        cid = self.hashcons.get(enode)
        if cid is not None:
            return self.find(cid)
        cid = len(self.parent)
        self.parent.append(cid)
        self.hashcons[enode] = cid
        self.classes[cid] = {enode}
        self.parents[cid] = []
        for c in enode[1]:
            self.parents[c].append((enode, cid))
        return cid

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return ra
        if len(self.classes[ra]) < len(self.classes[rb]):
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.classes[ra] |= self.classes.pop(rb)
        self.parents[ra].extend(self.parents.pop(rb))
        self.worklist.append(ra)
        return ra

    def rebuild(self):
        """Restore hashcons and congruence-closure invariants after batched unions."""
        while self.worklist:
            todo = list({self.find(c) for c in self.worklist})
            self.worklist.clear()
            for cid in todo:
                self._repair(cid)
        # Canonicalize e-nodes stored inside each live e-class
        for cid, nodes in list(self.classes.items()):
            self.classes[cid] = {self.canonicalize(n) for n in nodes}

    def _repair(self, cid):
        cid = self.find(cid)
        old_parents = self.parents.get(cid, [])
        self.parents[cid] = []
        for p_node, _ in old_parents:
            self.hashcons.pop(p_node, None)
        dedup = {}
        for p_node, p_cls in old_parents:
            new_node = self.canonicalize(p_node)
            p_cls = self.find(p_cls)
            if new_node in dedup:
                self.union(dedup[new_node], p_cls)
            prev = self.hashcons.get(new_node)
            if prev is not None and self.find(prev) != self.find(p_cls):
                self.union(prev, p_cls)
            canon_cls = self.find(p_cls)
            dedup[new_node] = canon_cls
            self.hashcons[new_node] = canon_cls
        self.parents[self.find(cid)].extend(dedup.items())

    def total_nodes(self):
        return sum(len(ns) for ns in self.classes.values())

    def add_pat(self, pat, subst):
        if pat[0] == "?":
            return self.find(subst[pat[1]])
        kids = tuple(self.add_pat(k, subst) for k in pat[1])
        return self.add((pat[0], kids))

    def add_ssa(self, prog, nin):
        """Insert a straight-line voc_b64 SSA program into the e-graph; returns root e-class id."""
        env = [self.add((f"x{i}", ())) for i in range(nin)]
        for f, args in prog:
            env.append(self.add((V.NAMES[f], tuple(env[a] for a in args))))
        return env[-1]

    def ematch_class(self, pat, cid, subst):
        cid = self.find(cid)
        if pat[0] == "?":
            v = pat[1]
            if v in subst:
                if self.find(subst[v]) == cid:
                    yield subst
            else:
                ns = dict(subst)
                ns[v] = cid
                yield ns
            return
        op, subpats = pat
        for node_op, kids in self.classes.get(cid, ()):
            if node_op != op or len(kids) != len(subpats):
                continue
            states = [subst]
            for sp, kc in zip(subpats, kids):
                nxt = []
                for st in states:
                    nxt.extend(self.ematch_class(sp, kc, st))
                states = nxt
                if not states:
                    break
            yield from states

    def _lookup_pat(self, pat, subst):
        """Read-only hashcons lookup of `pat` under `subst`; returns canonical eclass id if already present, else None."""
        if pat[0] == "?":
            return self.find(subst[pat[1]])
        kids = []
        for k in pat[1]:
            kc = self._lookup_pat(k, subst)
            if kc is None:
                return None
            kids.append(kc)
        cid = self.hashcons.get((pat[0], tuple(kids)))
        return self.find(cid) if cid is not None else None

    def saturate(self, rules, max_iters=10, max_nodes=4000, max_matches_per_iter=2000):
        """Run equality saturation until fixed point (saturation) or resource limit.
        Prioritizes shrinking rules over equal-size/expanding rules, skips already-merged RHS matches,
        and enforces per-rule fairness so commutativity cannot starve simplifying rules.
        Returns {'saturated': bool, 'iters': int, 'classes': int, 'nodes': int}."""
        # Prioritize shrinking rules (pat_size(rhs) < pat_size(lhs)) before equal-size/commutativity rules
        ordered_rules = sorted(rules, key=lambda lr: (pat_size(lr[1]) - pat_size(lr[0]), pat_size(lr[1]), pat_size(lr[0])))
        n_rules = max(1, len(ordered_rules))
        eq_rule_cap = max(48, max_matches_per_iter // n_rules)
        saturated = False
        iters = 0
        for it in range(max_iters):
            iters = it + 1
            if self.total_nodes() >= max_nodes:
                break
            # Read phase: collect ONLY non-trivial matches (skipping already-merged RHS pairs)
            matches = []
            cids = list(self.classes.keys())
            for lhs, rhs in ordered_rules:
                is_shrinking = pat_size(rhs) < pat_size(lhs)
                rule_cap = max_matches_per_iter if is_shrinking else eq_rule_cap
                rule_hits = 0
                for cid in cids:
                    rcid_canon = self.find(cid)
                    for subst in self.ematch_class(lhs, rcid_canon, {}):
                        existing = self._lookup_pat(rhs, subst)
                        if existing is not None and existing == rcid_canon:
                            continue
                        matches.append((rcid_canon, rhs, subst))
                        rule_hits += 1
                        if rule_hits >= rule_cap or len(matches) >= max_matches_per_iter:
                            break
                    if rule_hits >= rule_cap or len(matches) >= max_matches_per_iter:
                        break
                if len(matches) >= max_matches_per_iter:
                    break
            # Write phase
            before_classes = len(self.classes)
            before_nodes = self.total_nodes()
            unions = 0
            for cid, rhs, subst in matches:
                if self.total_nodes() >= max_nodes:
                    break
                rcid = self.add_pat(rhs, subst)
                if self.find(cid) != self.find(rcid):
                    self.union(cid, rcid)
                    unions += 1
            self.rebuild()
            if unions == 0 and len(self.classes) == before_classes and self.total_nodes() == before_nodes:
                saturated = True
                break
        return {
            "saturated": saturated,
            "iters": iters,
            "classes": len(self.classes),
            "nodes": self.total_nodes(),
        }

    def _min_tree_costs(self):
        """Bellman-Ford fixed point giving acyclic minimum tree-cost & best node per e-class."""
        INF = 10**9
        cost = {cid: INF for cid in self.classes}
        best = {}
        changed = True
        while changed:
            changed = False
            for cid, nodes in self.classes.items():
                for nd in nodes:
                    op, kids = nd
                    if op.startswith("x") and not kids:
                        c = 0
                    elif all(cost.get(self.find(k), INF) < INF for k in kids):
                        c = 1 + sum(cost[self.find(k)] for k in kids)
                    else:
                        continue
                    if c < cost[cid]:
                        cost[cid] = c
                        best[cid] = nd
                        changed = True
        return cost, best

    def extract_dag(self, root_cid, nin, max_states=3000):
        """DAG-aware extraction: finds the minimum-instruction acyclic SSA program representing `root_cid`,
        counting every shared common subexpression (e-class) ONCE instead of double-counting trees!

        Returns (ssa_prog, out_var_idx_or_None) where ssa_prog is a list of (op_id, args) in voc_b64.
        Note: if root_cid simplifies all the way to an input variable x_i, ssa_prog is [] and out_var_idx = i.
        """
        root_cid = self.find(root_cid)
        tcost, tbest = self._min_tree_costs()
        if root_cid not in tbest:
            raise RuntimeError("e-graph extraction found no acyclic derivation for root")

        # 1. Greedy sharing-aware initial upper bound (gives immediate valid acyclic DAG)
        def greedy_extract(start_cid):
            chosen = {}

            def pick(c, visiting):
                c = self.find(c)
                if c in chosen:
                    return True
                visiting.add(c)
                cands = []
                for nd in self.classes[c]:
                    op, kids = nd
                    fkids = tuple(self.find(k) for k in kids)
                    if any(k in visiting for k in fkids):
                        continue
                    if op.startswith("x") and not fkids:
                        est, tree_est = 0, 0
                    elif all(k in tcost and tcost[k] < 10**9 for k in fkids):
                        # Discount already-materialized e-classes to 0 (DAG sharing credit!)
                        est = 1 + sum(0 if k in chosen else tcost[k] for k in set(fkids))
                        tree_est = 1 + sum(tcost[k] for k in fkids)
                    else:
                        continue
                    cands.append((est, tree_est, op, fkids, nd))
                if not cands:
                    visiting.remove(c)
                    return False
                cands.sort(key=lambda x: (x[0], x[1], x[2]))
                for _, _, _, fkids, nd in cands:
                    snap = dict(chosen)
                    chosen[c] = (nd[0], fkids)
                    ok = True
                    for k in fkids:
                        if not pick(k, visiting):
                            ok = False
                            break
                    if ok:
                        visiting.remove(c)
                        return True
                    chosen.clear()
                    chosen.update(snap)
                visiting.remove(c)
                return False

            if not pick(start_cid, set()):
                # Deterministic O(|V|) fallback to Bellman-Ford acyclic minimum-tree derivation
                chosen.clear()
                stack = [self.find(start_cid)]
                while stack:
                    c = self.find(stack.pop())
                    if c in chosen:
                        continue
                    op, kids = tbest[c]
                    fkids = tuple(self.find(k) for k in kids)
                    chosen[c] = (op, fkids)
                    for k in fkids:
                        if k not in chosen:
                            stack.append(k)
            return chosen

        best_chosen = greedy_extract(root_cid)

        def dag_op_count(chosen_map):
            return sum(1 for op, kids in chosen_map.values() if not (op.startswith("x") and not kids))

        best_cost = dag_op_count(best_chosen)

        # 2. Bounded branch-and-bound DAG search to find strictly smaller shared SSA DAGs!
        states = 0

        def has_cycle(chosen_map, start_c, target_c):
            # True if start_c reaches target_c in chosen_map
            stack = [start_c]
            seen = set()
            while stack:
                u = stack.pop()
                if u == target_c:
                    return True
                if u in seen or u not in chosen_map:
                    continue
                seen.add(u)
                for k in chosen_map[u][1]:
                    stack.append(k)
            return False

        def bnb(frontier, chosen_map, cur_ops):
            nonlocal best_cost, best_chosen, states
            if cur_ops >= best_cost or states >= max_states:
                return
            # Pop next unchosen e-class from frontier
            while frontier and frontier[-1] in chosen_map:
                frontier.pop()
            if not frontier:
                if cur_ops < best_cost:
                    best_cost = cur_ops
                    best_chosen = dict(chosen_map)
                return
            states += 1
            c = frontier.pop()
            # Lower bound: at least 1 op if c cannot be an input var
            has_var = any(op.startswith("x") and not kids for op, kids in self.classes[c])
            if not has_var and cur_ops + 1 >= best_cost:
                frontier.append(c)
                return
            frontier_set = set(frontier)
            cands = []
            for nd in self.classes[c]:
                op, kids = nd
                fkids = tuple(self.find(k) for k in kids)
                if c in fkids or any(has_cycle(chosen_map, k, c) for k in fkids):
                    continue
                if op.startswith("x") and not fkids:
                    est = 0
                elif all(k in tcost and tcost[k] < 10**9 for k in fkids):
                    est = 1 + sum(0 if (k in chosen_map or k in frontier_set) else tcost[k] for k in set(fkids))
                else:
                    continue
                cands.append((est, op, fkids))
            cands.sort(key=lambda x: (x[0], x[1]))
            # Limit branching factor per e-class so branch-and-bound stays fast
            for _, op, fkids in cands[:10]:
                inc = 0 if (op.startswith("x") and not fkids) else 1
                if cur_ops + inc >= best_cost:
                    continue
                chosen_map[c] = (op, fkids)
                added = [k for k in fkids if k not in chosen_map]
                bnb(frontier + added, chosen_map, cur_ops + inc)
                del chosen_map[c]
            frontier.append(c)

        bnb([root_cid], {}, 0)

        # 3. Emit topological straight-line voc_b64 SSA program from best_chosen
        var_id = {}
        prog = []

        def emit(c):
            c = self.find(c)
            if c in var_id:
                return var_id[c]
            op, kids = best_chosen[c]
            if op.startswith("x") and not kids:
                vid = int(op[1:])
                var_id[c] = vid
                return vid
            arg_ids = tuple(emit(k) for k in kids)
            vid = nin + len(prog)
            prog.append((OP[op], arg_ids))
            var_id[c] = vid
            return vid

        out_vid = emit(root_cid)
        if not prog:
            return [], out_vid
        return dce(prog, nin), None


# ----------------------------------------------------------------- Ruler-Style Verified Rewrite Miner
def mine_rewrite_rules(op_names=None, max_size=3, require_z3=True, include_comm=True, seed=0):
    """Ruler-style bottom-up verified rewrite rule mining (Nandi et al. OOPSLA 2021):
      1. Bottom-up enumerates candidate pattern terms over (?a, ?b) using `op_names`.
      2. Partitions terms by characteristic vector (cvec) over 64-bit inputs.
      3. Minimizes rule set via e-graph derivability check (drops rules already implied by earlier rules).
      4. Formally verifies every kept rule (`exact_bitwise_tt` for pure bitwise ops, mandatory Z3 for
         non-bitwise ops when `require_z3=True`); appends any counterexample to cvec (CEGIS refinement).

    Returns list of dicts: {'lhs': pat, 'rhs': pat, 'text': str, 'method': str, 'proved': bool}.
    """
    if op_names is None:
        op_names = ["NOT", "AND", "OR", "XOR", "ANDN"]
    op_names = list(op_names)
    var_order = ["a", "b"]
    all_bitwise = all(n in BITWISE_OPS for n in op_names)
    if not all_bitwise and require_z3 and not has_z3():
        raise Z3RequiredError(
            "mine_rewrite_rules with non-bitwise ops requires z3-solver when require_z3=True."
        )

    # Initial cvec inputs: 4 exact lane-wise bitwise rows + diverse 64-bit edge/random pairs
    cvec_ins = [(0, 0), (0, -1), (-1, 0), (-1, -1)]
    if not all_bitwise:
        cvec_ins += edge_inputs(2, seed=seed, n_rand=28)[:36]

    def compute_cvec(pat):
        return tuple(_eval_pat_ssa(pat, var_order, ins) for ins in cvec_ins)

    # E-graph tracking mined rules for Ruler redundancy elimination
    accepted = []          # list of (lhs, rhs)
    accepted_meta = []     # list of dicts

    def is_derivable(lhs, rhs):
        if not accepted:
            return False
        eg = EGraph()
        va = eg.add(("x0", ()))
        vb = eg.add(("x1", ()))
        sub = {"a": va, "b": vb}
        cl = eg.add_pat(lhs, sub)
        cr = eg.add_pat(rhs, sub)
        if eg.find(cl) == eg.find(cr):
            return True
        eg.saturate(accepted, max_iters=6, max_nodes=800)
        return eg.find(cl) == eg.find(cr)

    # Enumerate canonical terms bottom-up by AST size, deduplicated by cvec!
    # Keep up to `max_per_class` small terms per cvec to capture bidirectional algebraic rules
    by_size = {0: [("?", "a"), ("?", "b")]}
    cvec_classes = {}      # cvec -> list[pat]
    all_terms = []

    def register_term(t):
        cv = compute_cvec(t)
        cvec_classes.setdefault(cv, []).append(t)
        all_terms.append(t)

    for t in by_size[0]:
        register_term(t)

    # Commutative binary ops in voc_b64
    comm_ops = {"AND", "OR", "XOR", "ADD", "MUL", "EQ"}
    if include_comm:
        for op in op_names:
            if op in comm_ops:
                lhs = (op, (("?", "a"), ("?", "b")))
                rhs = (op, (("?", "b"), ("?", "a")))
                vr = _verify_rule_pats(lhs, rhs, var_order, require_z3=require_z3)
                if vr["equiv"]:
                    accepted.append((lhs, rhs))
                    accepted_meta.append({
                        "lhs": lhs, "rhs": rhs,
                        "text": f"{pat_show(lhs)} -> {pat_show(rhs)}",
                        "method": vr["method"], "proved": vr["proved"],
                    })

    # Canonical representative pool per cvec (1 representative per cvec per size keeps enumeration tiny & fast!)
    rep_by_size = {0: list(by_size[0])}

    for sz in range(1, max_size + 1):
        new_terms = []
        # Unary ops of total size sz: op(child of size sz - 1)
        for op in op_names:
            if ARITY[op] == 1:
                for ch in rep_by_size.get(sz - 1, []):
                    new_terms.append((op, (ch,)))
            else:
                # Binary ops of total size sz: s1 + s2 == sz - 1
                for s1 in range(0, sz):
                    s2 = sz - 1 - s1
                    c1s = rep_by_size.get(s1, [])
                    c2s = rep_by_size.get(s2, [])
                    for t1 in c1s:
                        for t2 in c2s:
                            if op in comm_ops and s1 > s2:
                                continue
                            new_terms.append((op, (t1, t2)))

        # Register new terms, collecting candidate equivalences against existing cvec classes
        candidates = []
        reps_this_sz = []
        for t in new_terms:
            cv = compute_cvec(t)
            if cv in cvec_classes:
                # Found a cvec match! Propose rewrite(s) against the canonical smallest term in this cvec class
                canon = min(cvec_classes[cv], key=lambda p: (pat_size(p), pat_show(p)))
                if pat_size(t) > pat_size(canon):
                    candidates.append((t, canon))
                elif pat_size(t) == pat_size(canon) and t != canon:
                    candidates.append((t, canon))
                    candidates.append((canon, t))
                cvec_classes[cv].append(t)
            else:
                cvec_classes[cv] = [t]
                reps_this_sz.append(t)
            all_terms.append(t)
        rep_by_size[sz] = reps_this_sz

        # Ruler rule-minimization + formal verification loop
        candidates.sort(key=lambda lr: (pat_size(lr[0]), pat_size(lr[1]), pat_show(lr[0]), pat_show(lr[1])))
        seen_pairs = set()
        for lhs, rhs in candidates:
            if (lhs, rhs) in seen_pairs or lhs == rhs:
                continue
            seen_pairs.add((lhs, rhs))
            # Only rules whose RHS variables are a subset of LHS variables can be validly applied in e-matching!
            if not pat_vars(rhs).issubset(pat_vars(lhs)):
                continue
            if compute_cvec(lhs) != compute_cvec(rhs):
                continue
            if is_derivable(lhs, rhs):
                continue
            vr = _verify_rule_pats(lhs, rhs, var_order, require_z3=require_z3)
            if vr["equiv"]:
                accepted.append((lhs, rhs))
                accepted_meta.append({
                    "lhs": lhs, "rhs": rhs,
                    "text": f"{pat_show(lhs)} -> {pat_show(rhs)}",
                    "method": vr["method"], "proved": vr["proved"],
                })
            elif vr["cex"] is not None and vr["cex"] not in cvec_ins:
                # Ruler CEGIS: add counterexample to cvec and re-bucket existing terms & size reps!
                cvec_ins.append(vr["cex"])
                cvec_classes.clear()
                rep_by_size.clear()
                for term in all_terms:
                    cv_t = compute_cvec(term)
                    if cv_t not in cvec_classes:
                        cvec_classes[cv_t] = [term]
                        rep_by_size.setdefault(pat_size(term), []).append(term)
                    else:
                        cvec_classes[cv_t].append(term)

    return accepted_meta


def egraph_optimize(prog, nin, rules, require_z3=True, max_iters=10, max_nodes=4000):
    """Optimize an arbitrary-length straight-line voc_b64 SSA program via E-Graph equality saturation
    and DAG-aware SSA extraction, verifying full-program equivalence before returning."""
    t0 = time.perf_counter()
    cur = dce(list(prog), nin)
    rule_pairs = [(r["lhs"], r["rhs"]) if isinstance(r, dict) else r for r in rules]

    eg = EGraph()
    root = eg.add_ssa(cur, nin)
    sat_info = eg.saturate(rule_pairs, max_iters=max_iters, max_nodes=max_nodes)
    opt_prog, out_var = eg.extract_dag(root, nin)

    if out_var is not None:
        # Simplified all the way to an input variable; verify via bare-var check
        if not cur:
            vr = {"equiv": True, "proved": True, "method": "trivial", "cex": None}
        else:
            # Verify cur == x_{out_var}
            vr = _verify_rule_pats(
                _ssa_to_pat(cur, nin), ("?", f"v{out_var}"),
                [f"v{i}" for i in range(nin)], require_z3=require_z3,
            )
        if not vr["equiv"]:
            raise RuntimeError(f"egraph_optimize produced non-equivalent identity rewrite: {vr}")
        return {
            "orig_lines": len(cur), "opt_lines": 0, "saved": len(cur),
            "program": [], "identity_var": out_var, "text": f"x{out_var}",
            "proved": vr["proved"], "method": vr["method"],
            "saturation": sat_info, "seconds": round(time.perf_counter() - t0, 4),
        }

    vr = verify_equiv(cur, opt_prog, nin, require_z3=require_z3)
    if not vr["equiv"]:
        raise RuntimeError(f"egraph_optimize produced non-equivalent program: {vr}")
    return {
        "orig_lines": len(cur),
        "opt_lines": len(opt_prog),
        "saved": len(cur) - len(opt_prog),
        "program": opt_prog,
        "text": superopt.text(opt_prog, nin),
        "proved": vr["proved"],
        "method": vr["method"],
        "saturation": sat_info,
        "seconds": round(time.perf_counter() - t0, 4),
    }


def _ssa_to_pat(prog, nin):
    env = [("?", f"v{i}") for i in range(nin)]
    for f, args in prog:
        env.append((V.NAMES[f], tuple(env[a] for a in args)))
    return env[-1]
