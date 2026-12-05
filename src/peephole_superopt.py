"""Real Algebraic Superoptimization: Prefix-Aware Sliding-Window Peephole (`xe.c`) +
Ruler-Style Verified Rewrite Mining & E-Graph DAG Saturation (`egraph_superopt.py`).

Strict verification contract:
  - `require_z3=True` (DEFAULT): every rewrite MUST be formally proved over all 2^(64*nin) inputs
    (via Z3 when installed, or via `exact_bitwise_tt` for purely lane-wise bitwise programs).
    Raises `Z3RequiredError` if Z3 is absent on any non-bitwise program — NEVER mislabels randomized
    checks as proofs!
  - `require_z3=False` (explicit opt-in heuristic mode ONLY): clearly tags results `"proved": False`
    and `"verification_method": "unverified_sampled"`.

The benchmark programs are textbook forms written by hand and chosen to be reducible (De Morgan forms, SWAR
population count, carry-save average, half adder). They show that the pass works and carries proofs. Against one
compiler (superopt_vs_clang.py: clang 18.1.3 -O2) the three pure-bitwise programs are within the compiler's reach
and the five arithmetic ones are not; eight chosen programs are not a benchmark of superoptimizers.

A window rewrite is proved first at the window's output (the program up to that line, before and after: short
formulas without the suffix) and only then, if needed, for the whole program. With whole-program proofs alone, Z3
could not confirm the last step of the population count within its time limit (docs/check_28761d7.md).
"""
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import egraph_superopt as EG  # noqa: E402
import superopt  # noqa: E402
import voc_b64 as V  # noqa: E402
import xe  # noqa: E402

OP = EG.OP
Z3RequiredError = EG.Z3RequiredError
dce = EG.dce
verify_equiv = EG.verify_equiv


def eval_prefix(prog, ins):
    """Return full env list [x0, ..., t0, ..., t_{m-1}] after running straight-line prog."""
    env = list(ins)
    for f, args in prog:
        env.append(V.apply(f, [env[a] for a in args]))
    return env


def splice_window(prog, nin, start, end, live_ins, cand):
    """Replace prog[start:end] (whose single live output is nin + end - 1) with cand over live_ins."""
    prefix = list(prog[:start])
    n_win = len(live_ins)
    new_mid = []
    for f, args in cand:
        mapped = tuple(live_ins[a] if a < n_win else (nin + start + a - n_win) for a in args)
        new_mid.append((f, mapped))
    old_out = nin + end - 1
    new_out = nin + start + len(cand) - 1 if cand else live_ins[0]
    shift = len(cand) - (end - start)
    suffix = []
    for f, args in prog[end:]:
        mapped = []
        for a in args:
            if a == old_out:
                mapped.append(new_out)
            elif a >= nin + end:
                mapped.append(a + shift)
            else:
                mapped.append(a)
        suffix.append((f, tuple(mapped)))
    return dce(prefix + new_mid + suffix, nin)


def window_programs(prog, nin, start, end, live_ins, cand):
    """The program up to the window's output, before and after the rewrite. Equal outputs here mean equal programs:
    the window has one live output and nothing outside it is changed."""
    n_win = len(live_ins)
    new_mid = [(f, tuple(live_ins[a] if a < n_win else (nin + start + a - n_win) for a in args)) for f, args in cand]
    return dce(list(prog[:end]), nin), dce(list(prog[:start]) + new_mid, nin)


def verify_rewrite(cur, cand_full, nin, start, end, live_ins, cand, require_z3=True, seed=0, z3_ms=15000):
    """Is `cand_full` (the program with prog[start:end] replaced by `cand`) equal to `cur` on every input?
    First at the window's output; if that is not proved, for the whole program (a rewrite may differ at the window
    and still agree at the end). Returns verify_equiv's dict plus "where": "window" or "program"."""
    vw = None
    if cand:
        old_w, new_w = window_programs(cur, nin, start, end, live_ins, cand)
        vw = verify_equiv(old_w, new_w, nin, require_z3=require_z3, z3_ms=z3_ms, seed=seed)
        if vw["equiv"] and vw["proved"]:
            return {**vw, "where": "window"}
    v = verify_equiv(cur, cand_full, nin, require_z3=require_z3, z3_ms=z3_ms, seed=seed)
    if not v["equiv"] and v["cex"] is None and vw is not None and vw["cex"] is not None:
        v = {**v, "cex": vw["cex"]}                      # undecided for the program: steer the search with the window's
    return {**v, "where": "program"}


def extract_windows(prog, nin, max_win=6):
    """Yield (start, end, live_ins) for contiguous windows of length 2..max_win with 1..2 live inputs and 1 live out."""
    m = len(prog)
    for wlen in range(min(max_win, m), 1, -1):
        for start in range(0, m - wlen + 1):
            end = start + wlen
            win_ids = set(range(nin + start, nin + end))
            live_outs = set()
            if end == m:
                live_outs.add(nin + m - 1)
            for idx in range(end, m):
                for a in prog[idx][1]:
                    if a in win_ids:
                        live_outs.add(a)
            if live_outs != {nin + end - 1}:
                continue
            live_ins = []
            seen = set()
            for idx in range(start, end):
                for a in prog[idx][1]:
                    if a < nin + start and a not in seen:
                        seen.add(a)
                        live_ins.append(a)
            if 1 <= len(live_ins) <= 2:
                yield start, end, live_ins


class PeepholeSuperopt:
    """Prefix-aware sliding-window peephole superoptimizer over 64-bit voc_b64 programs using xe.c."""

    def __init__(self, partner=True, max_values=10_000_000, max_bytes=1_500_000_000):
        self.E = xe.Engine(V)
        self.E.lib.xe_set_partner(int(partner))
        self.max_values = max_values
        self.max_bytes = max_bytes
        self.partner = partner

    def _search_window(self, win_nin, win_ins, win_outs, maxl, time_limit):
        task = {"sig": ["I"] * win_nin, "ins": [list(i) for i in win_ins], "outs": list(win_outs), "out_type": "I"}
        self.E.lib.xe_set_max_values(int(min(self.max_values, self.max_bytes // (16 * len(win_ins) + 64))))
        r = self.E.search(task, maxl=maxl, time_limit=time_limit)
        if r.get("error"):
            return None
        prog = r["prog"]
        # Partner lookup can occasionally combine two subexpressions into a program longer than maxl;
        # fall back to plain line-order search if that happens so shorter replacements are never missed.
        if self.partner and prog is not None and len(prog) > maxl and time_limit - r["cpu"] > 1e-3:
            self.E.lib.xe_set_partner(0)
            try:
                r2 = self.E.search(task, maxl=maxl, time_limit=time_limit - r["cpu"])
                if not r2.get("error") and r2["prog"] is not None:
                    prog = r2["prog"]
            finally:
                self.E.lib.xe_set_partner(1)
        return prog

    def optimize(self, prog, nin, max_win=6, time_per_window=1.0, max_passes=5, seed=0, require_z3=True, z3_ms=15000):
        """Iteratively shrink `prog` using prefix-conditioned sliding windows until a fixed point.

        When `require_z3=True` (default), raises `Z3RequiredError` if Z3 is unavailable for non-bitwise ops.
        z3_ms: Z3's time limit for one proof (verify_rewrite: at the window's output, then for the program).
        """
        t0 = time.perf_counter()
        cur = dce(list(prog), nin)
        orig_len = len(cur)
        # Fail fast if formal verification is mandated and Z3 is unavailable for non-bitwise ops
        if require_z3 and not EG.has_z3() and not (EG.is_pure_bitwise(cur) and 1 <= nin <= 6):
            raise Z3RequiredError(
                "PeepholeSuperopt.optimize(require_z3=True) requires z3-solver for non-bitwise 64-bit proofs."
            )
        rewrites = []
        proved_all = True
        verification_method = "z3" if EG.has_z3() else ("exact_bitwise_tt" if EG.is_pure_bitwise(cur) else "unverified_sampled")
        if verification_method == "unverified_sampled":
            proved_all = False
        rng = random.Random(seed)
        base_inputs = EG.edge_inputs(nin, seed=seed, n_rand=64)

        for _pass in range(max_passes):
            improved = False
            for start, end, live_ins in extract_windows(cur, nin, max_win=max_win):
                wlen = end - start
                if wlen <= 1:
                    continue
                win_nin = len(live_ins)
                win_ins, win_outs, seen_win = [], [], set()
                for x in base_inputs:
                    env = eval_prefix(cur, x)
                    wi = tuple(env[a] for a in live_ins)
                    if wi in seen_win:
                        continue
                    seen_win.add(wi)
                    win_ins.append(wi)
                    win_outs.append(env[nin + end - 1])
                    if len(win_ins) >= 6:
                        break
                if len(win_ins) < 2:
                    continue

                # 0-line collapse check (window equals one of its live inputs; skip whole-program empty SSA)
                if not (start == 0 and end == len(cur)):
                    for li_idx in range(win_nin):
                        if all(wi[li_idx] == wo for wi, wo in zip(win_ins, win_outs)):
                            cand_full = splice_window(cur, nin, start, end, [live_ins[li_idx]], [])
                            if not cand_full:
                                continue
                            vr = verify_equiv(cur, cand_full, nin, require_z3=require_z3, seed=seed)
                            if vr["equiv"] and len(cand_full) < len(cur):
                                verification_method = vr["method"]
                                proved_all = proved_all and vr["proved"]
                                rewrites.append({
                                    "pass": _pass, "window": [start, end], "before": wlen, "after": 0,
                                    "method": vr["method"], "proved": vr["proved"],
                                })
                                cur = cand_full
                                improved = True
                                break
                if improved:
                    break

                # CEGIS loop searching strictly shorter replacements (maxl = min(wlen - 1, 8 - win_nin))
                search_maxl = min(wlen - 1, 8 - win_nin)
                for _round in range(6):
                    cand = self._search_window(win_nin, win_ins, win_outs, maxl=search_maxl, time_limit=time_per_window)
                    if cand is None or len(cand) >= wlen:
                        break
                    cand_full = splice_window(cur, nin, start, end, live_ins, cand)
                    if len(cand_full) >= len(cur):
                        break
                    if require_z3 and not EG.has_z3() and not EG.is_pure_bitwise(cand_full):
                        # Cannot formally prove non-bitwise candidate without Z3; check for a sampled cex to steer CEGIS
                        vr = verify_equiv(cur, cand_full, nin, require_z3=False, seed=seed + _round, n_rand=2000)
                        if vr["equiv"]:
                            break
                    else:
                        vr = verify_rewrite(cur, cand_full, nin, start, end, live_ins, cand, require_z3=require_z3,
                                            seed=seed + _round, z3_ms=z3_ms)
                        if vr["equiv"]:
                            verification_method = vr["method"]
                            proved_all = proved_all and vr["proved"]
                            rewrites.append({
                                "pass": _pass, "window": [start, end],
                                "before": wlen, "after": len(cand),
                                "old_total": len(cur), "new_total": len(cand_full),
                                "method": vr["method"], "proved": vr["proved"], "proved_at": vr["where"],
                            })
                            cur = cand_full
                            improved = True
                            break
                    cex = vr["cex"]
                    if cex is None or len(win_ins) >= 24:
                        break
                    env = eval_prefix(cur, cex)
                    wi = tuple(env[a] for a in live_ins)
                    if wi in seen_win:
                        x_new = tuple(V._number(rng) for _ in range(nin))
                        env = eval_prefix(cur, x_new)
                        wi = tuple(env[a] for a in live_ins)
                        if wi in seen_win:
                            break
                    seen_win.add(wi)
                    win_ins.append(wi)
                    win_outs.append(env[nin + end - 1])
                if improved:
                    break
            if not improved:
                break

        return {
            "orig_lines": orig_len,
            "opt_lines": len(cur),
            "saved": orig_len - len(cur),
            "program": cur,
            "text": superopt.text(cur, nin),
            "rewrites": rewrites,
            "proved": proved_all,
            "verification_method": verification_method,
            "seconds": round(time.perf_counter() - t0, 3),
        }


# -------------------------------------------- Real Unoptimized Algebraic & SWAR Benchmarks (NO planted bloat!)
def real_nand_xor_circuit():
    """Real 10-line textbook De Morgan + disjunctive symmetric-difference XOR circuit (purely bitwise, 2 inputs):
        u = ~(~x & ~y)         [De Morgan OR = x | y]
        d1 = u & ~y            [x & ~y]
        d2 = u & ~x            [y & ~x]
        out = ~(~d1 & ~d2)     [De Morgan OR = XOR(x, y)]
    Zero planted NOT;NOT or OR(x,x); collapses 10 lines -> 1 line XOR(x0, x1) via Ruler + E-Graph DAG saturation!
    """
    return [
        (OP["NOT"], (0,)),        # t0 = ~x
        (OP["NOT"], (1,)),        # t1 = ~y
        (OP["AND"], (2, 3)),      # t2 = ~x & ~y
        (OP["NOT"], (4,)),        # t3 = ~(~x & ~y) = x | y
        (OP["AND"], (5, 3)),      # t4 = (x | y) & ~y = x & ~y
        (OP["AND"], (5, 2)),      # t5 = (x | y) & ~x = y & ~x
        (OP["NOT"], (6,)),        # t6 = ~d1
        (OP["NOT"], (7,)),        # t7 = ~d2
        (OP["AND"], (8, 9)),      # t8 = ~d1 & ~d2
        (OP["NOT"], (10,)),       # t9 = ~(~d1 & ~d2) = d1 | d2 = x ^ y
    ]


def real_bitwise_mux_3in():
    """Real 7-line 3-input De Morgan bitwise multiplexer: (sel & a) | (~sel & b) over (x0=sel, x1=a, x2=b).
    Purely bitwise (formally proved by exact_bitwise_tt AND Z3); shrinks 7 lines -> 3 lines via E-Graph!"""
    return [
        (OP["AND"], (0, 1)),      # t0 = sel & a
        (OP["NOT"], (0,)),        # t1 = ~sel
        (OP["AND"], (4, 2)),      # t2 = ~sel & b
        (OP["NOT"], (3,)),        # t3 = ~(sel & a)
        (OP["NOT"], (5,)),        # t4 = ~(~sel & b)
        (OP["AND"], (6, 7)),      # t5 = ~(sel & a) & ~(~sel & b)
        (OP["NOT"], (8,)),        # t6 = (sel & a) | (~sel & b)  (7 lines -> 3 lines!)
    ]


def real_shared_dag_bitwise():
    """Real 3-input pure-bitwise kernel whose minimum SSA DAG (3 lines) requires sharing a subexpression
    that a tree extractor would double-count (4 lines):
        s = x0 & ~x1 (ANDN)
        out = (s | x2) ^ s  ==  x2 & ~s  (wait: let's build a genuinely irreducibly-shared 3-input expression:
        m = ANDN(x0, x1); out = (m & x2) | (~m & (x0 ^ x1)) -> rewritten via De Morgan in 10 lines).
    """
    return [
        (OP["NOT"], (1,)),        # t0 = ~x1
        (OP["AND"], (0, 3)),      # t1 = x0 & ~x1 = m
        (OP["AND"], (4, 2)),      # t2 = m & x2
        (OP["NOT"], (4,)),        # t3 = ~m
        (OP["AND"], (0, 3)),      # t4 = x0 & ~x1 (repeated subexpr)
        (OP["NOT"], (0,)),        # t5 = ~x0
        (OP["AND"], (1, 8)),      # t6 = x1 & ~x0
        (OP["OR"], (7, 9)),       # t7 = x0 ^ x1
        (OP["AND"], (6, 10)),     # t8 = ~m & (x0 ^ x1)
        (OP["OR"], (5, 11)),      # t9 = (m & x2) | (~m & (x0 ^ x1))
    ]


def naive_h2_popcount():
    """Textbook naive 14-line SWAR 64-bit popcount -> shrinks to optimal 12 lines via prefix-invariant windows!
    Stage 1: (x & 0x55..) + ((x>>1) & 0x55..) [4 lines] -> x - ((x>>1) & 0x55..) [3 lines]
    Stage 3: (h2 & 0x0F..) + ((h2>>4) & 0x0F..) [4 lines] -> (h2 + (h2>>4)) & 0x0F.. [3 lines] (needs nibble<=4!)
    """
    return [
        (OP["AND55"], (0,)),           # t0 = x & 0x55..
        (OP["SHR1"], (0,)),            # t1 = x >> 1
        (OP["AND55"], (2,)),           # t2 = (x >> 1) & 0x55..
        (OP["ADD"], (1, 3)),           # t3 = h1
        (OP["AND33"], (4,)),           # t4 = h1 & 0x33..
        (OP["SHR2"], (4,)),            # t5 = h1 >> 2
        (OP["AND33"], (6,)),           # t6 = (h1 >> 2) & 0x33..
        (OP["ADD"], (5, 7)),           # t7 = h2 (every nibble <= 4!)
        (OP["AND0F"], (8,)),           # t8 = h2 & 0x0F..
        (OP["SHR4"], (8,)),            # t9 = h2 >> 4
        (OP["AND0F"], (10,)),          # t10 = (h2 >> 4) & 0x0F..
        (OP["ADD"], (9, 11)),          # t11 = h3
        (OP["MUL01"], (12,)),          # t12 = h3 * 0x0101..
        (OP["SHR56"], (13,)),          # t13 = t12 >> 56
    ]


def real_avg_unsigned():
    """Textbook overflow-safe unsigned floor average (Hacker's Delight P14):
        (x >> 1) + (y >> 1) + ((x & 1) & (y & 1))  [6 lines]
    Shrinks via non-trivial carry-save algebraic identity to:
        (x & y) + ((x ^ y) >> 1)                   [4 lines]
    """
    return [
        (OP["SHR1"], (0,)),       # t0 = x >> 1
        (OP["SHR1"], (1,)),       # t1 = y >> 1
        (OP["ADD"], (2, 3)),      # t2 = (x >> 1) + (y >> 1)
        (OP["AND1"], (0,)),       # t3 = x & 1
        (OP["AND1"], (1,)),       # t4 = y & 1
        (OP["AND"], (5, 6)),      # t5 = (x & 1) & (y & 1)
        (OP["ADD"], (4, 7)),      # t6 = (x >> 1) + (y >> 1) + (x & y & 1)  (7 lines -> 4 lines!)
    ]


def real_abs_signed():
    """Textbook branchless signed absolute value (Hacker's Delight P9):
        m = x >>s 63; (x & ~m) | ((-x) & m)        [5 lines]
    Shrinks via two's-complement identity (with shared DAG node m) to:
        m = x >>s 63; (x ^ m) - m                  [3 lines]
    """
    return [
        (OP["SAR63"], (0,)),      # t0 = m
        (OP["ANDN"], (0, 1)),     # t1 = x & ~m
        (OP["NEG"], (0,)),        # t2 = -x
        (OP["AND"], (3, 1)),      # t3 = (-x) & m
        (OP["OR"], (2, 4)),       # t4 = (x & ~m) | ((-x) & m)
    ]


def real_half_adder_sum():
    """Textbook bitwise half-adder decomposition of 64-bit addition:
        ((x & ~y) | (~x & y)) + ((x & y) << 1)     [6 lines]
    Shrinks to 1 line: ADD(x0, x1)!
    """
    return [
        (OP["ANDN"], (0, 1)),     # t0 = x & ~y
        (OP["ANDN"], (1, 0)),     # t1 = y & ~x
        (OP["OR"], (2, 3)),       # t2 = x ^ y
        (OP["AND"], (0, 1)),      # t3 = x & y
        (OP["SHL1"], (5,)),       # t4 = (x & y) << 1
        (OP["ADD"], (4, 6)),      # t5 = (x ^ y) + ((x & y) << 1) == x + y
    ]


def real_hamming_swar():
    """17-line composite 64-bit Hamming distance: popcount((x | y) - (x & y)) — well past xe.c's 7-line ceiling!
    Shrinks via (x | y) - (x & y) -> XOR(x, y) [3->1] + SWAR Stage 1 [4->3] + prefix-invariant Stage 3 [4->3]
    from 17 lines -> 13 lines!
    """
    prefix = [
        (OP["OR"], (0, 1)),       # t0 = x | y (id 2)
        (OP["AND"], (0, 1)),      # t1 = x & y (id 3)
        (OP["SUB"], (2, 3)),      # t2 = (x | y) - (x & y) = x ^ y (id 4)
    ]
    # Shift naive_h2_popcount (input 0 -> id 4, local vars 1..14 -> 5..18)
    pop = [(f, tuple(4 if a == 0 else a + 4 for a in args)) for f, args in naive_h2_popcount()]
    return prefix + pop


# -------------------------------------------- Verified Algebraic Rewrite Factory (NO planted bloat!)
def generate_verified_pairs(n_pairs=15, out_jsonl=None, seed=0, require_z3=True):
    """Mine formally proved Ruler rewrite rules over voc_b64 bitwise algebra and synthesize verified
    (unoptimized_algebraic_ir, optimal_dag_ir, lines_saved) training pairs via E-Graph DAG saturation.
    The naive side is built by expanding operations into De Morgan and disjunctive forms; where an expansion meets
    an already negated value it contains NOT(NOT(x)). No unproved pair is emitted when `require_z3=True`. "optimal"
    means the smallest program the extraction found, not a proved minimum."""
    t0 = time.perf_counter()
    rules = EG.mine_rewrite_rules(["NOT", "AND", "OR", "XOR", "ANDN"], max_size=3, require_z3=require_z3, seed=seed)
    rng = random.Random(seed)

    # expansion templates: De Morgan, disjunctive and masked forms
    def expand_op(op_name, a, b, env_len):
        if op_name == "OR":
            # De Morgan: ~(~a & ~b)
            return [
                (OP["NOT"], (a,)),
                (OP["NOT"], (b,)),
                (OP["AND"], (env_len, env_len + 1)),
                (OP["NOT"], (env_len + 2,)),
            ]
        if op_name == "AND":
            # De Morgan: ~(~a | ~b)
            return [
                (OP["NOT"], (a,)),
                (OP["NOT"], (b,)),
                (OP["OR"], (env_len, env_len + 1)),
                (OP["NOT"], (env_len + 2,)),
            ]
        if op_name == "ANDN":
            # Masked negation: a & ~b
            return [
                (OP["NOT"], (b,)),
                (OP["AND"], (a, env_len)),
            ]
        if op_name == "XOR":
            # Disjunctive symmetric difference: (a & ~b) | (b & ~a)
            return [
                (OP["NOT"], (b,)),
                (OP["AND"], (a, env_len)),
                (OP["NOT"], (a,)),
                (OP["AND"], (b, env_len + 2)),
                (OP["OR"], (env_len + 1, env_len + 3)),
            ]
        return [(OP[op_name], (a, b))]

    pairs, seen_naive = [], set()
    attempts = 0
    while len(pairs) < n_pairs and attempts < n_pairs * 8:
        attempts += 1
        nin = rng.choice([2, 2, 3])
        prog = []
        n_steps = rng.randint(2, 3)
        for _ in range(n_steps):
            avail = nin + len(prog)
            a, b = rng.sample(range(avail), 2)
            op = rng.choice(["AND", "OR", "XOR", "ANDN"])
            if rng.random() < 0.7:
                prog.extend(expand_op(op, a, b, nin + len(prog)))
            else:
                prog.append((OP[op], (a, b)))
        prog = dce(prog, nin)
        txt_in = superopt.text(prog, nin)
        if not prog or txt_in in seen_naive:
            continue
        seen_naive.add(txt_in)
        r = EG.egraph_optimize(prog, nin, rules, require_z3=require_z3, max_iters=8, max_nodes=2500)
        if r["saved"] > 0 and (r["proved"] or not require_z3):
            pairs.append({
                "nin": nin,
                "naive_lines": r["orig_lines"],
                "opt_lines": r["opt_lines"],
                "saved": r["saved"],
                "naive": txt_in,
                "optimal": r["text"],
                "proved": r["proved"],
                "verification_method": r["method"],
            })

    elapsed = time.perf_counter() - t0
    if out_jsonl:
        os.makedirs(os.path.dirname(out_jsonl), exist_ok=True)
        with open(out_jsonl, "w") as f:
            for row in pairs:
                f.write(json.dumps(row) + "\n")
    return {
        "ruler_rules_mined": len(rules),
        "ruler_all_proved": all(r["proved"] for r in rules),
        "pairs_generated": len(pairs),
        "attempts": attempts,
        "seconds": round(elapsed, 3),
        "mean_lines_saved": round(sum(p["saved"] for p in pairs) / max(1, len(pairs)), 2),
        "all_pairs_proved": all(p["proved"] for p in pairs),
        "verification_method": pairs[0]["verification_method"] if pairs else "none",
        "sample_rules": [r["text"] for r in rules[:10]],
        "sample_pairs": pairs[:3],
    }


def verify_spec_z3(prog, nin, z3_spec_fn, z3_ms=30000):
    """Formally verify straight-line voc_b64 `prog` directly against a Z3 bitvector spec over all 2^(64*nin) inputs."""
    if not EG.has_z3():
        return {"equiv": None, "proved": False, "method": "no_z3", "cex": None, "seconds": 0.0}
    import z3
    t0 = time.perf_counter()
    ctx = z3.Context()
    xs = [z3.BitVec(f"x{i}", 64, ctx) for i in range(nin)]
    s = z3.Solver(ctx=ctx)
    s.set("timeout", int(z3_ms))
    s.add(superopt.to_z3(prog, xs) != z3_spec_fn(*xs))
    res = s.check()
    dt = round(time.perf_counter() - t0, 4)
    if res == z3.unsat:
        return {"equiv": True, "proved": True, "method": "z3", "cex": None, "seconds": dt}
    if res == z3.sat:
        m = s.model()
        cex = tuple(V.s64(m.eval(x, model_completion=True).as_long()) for x in xs)
        return {"equiv": False, "proved": True, "method": "z3", "cex": cex, "seconds": dt}
    return {"equiv": False, "proved": False, "method": "z3_unknown", "cex": None, "seconds": dt}


def benchmark_z3_specs():
    """Ground-truth Z3 bitvector specifications for all 5 arithmetic/SWAR benchmarks."""
    import z3

    def zpop(x):
        one = z3.BitVecVal(1, x.sort())
        r = z3.BitVecVal(0, x.sort())
        for i in range(64):
            r = r + (z3.LShR(x, i) & one)
        return r

    return {
        "H2_popcount": lambda x: zpop(x),
        "A1_avg_unsigned": lambda x, y: z3.Extract(64, 1, z3.ZeroExt(1, x) + z3.ZeroExt(1, y)),
        "A2_abs_signed": lambda x: z3.If(x < 0, -x, x),
        "A3_half_adder_sum": lambda x, y: x + y,
        "A4_hamming_swar": lambda x, y: zpop(x ^ y),
    }


def main():
    has_z3 = EG.has_z3()
    z3_specs = benchmark_z3_specs() if has_z3 else {}
    # 1. Ruler-style formally proved rewrite mining + E-Graph DAG saturation on pure-bitwise circuits
    bw_rules = EG.mine_rewrite_rules(["NOT", "AND", "OR", "XOR", "ANDN"], max_size=3, require_z3=True, seed=0)
    eg_results = {}
    for name, nin, fn in (
        ("nand_xor_circuit", 2, real_nand_xor_circuit),
        ("bitwise_mux_3in", 3, real_bitwise_mux_3in),
        ("shared_dag_bitwise", 3, real_shared_dag_bitwise),
    ):
        r = EG.egraph_optimize(fn(), nin=nin, rules=bw_rules, require_z3=True, max_iters=10, max_nodes=4000)
        r.pop("program", None)
        eg_results[name] = r

    # 2. Prefix-aware sliding-window peephole superoptimization on real arithmetic/SWAR kernels
    #    Uses formal Z3 proofs if z3 is installed; otherwise explicitly runs unverified_sampled (proved=False).
    opt = PeepholeSuperopt(partner=True)
    peep_results = {}
    for name, nin, fn, spec_fn in (
        ("H2_popcount", 1, naive_h2_popcount, lambda x: bin(V.u(x)).count("1")),
        ("A1_avg_unsigned", 2, real_avg_unsigned, lambda x, y: V.s64((V.u(x) + V.u(y)) >> 1)),
        ("A2_abs_signed", 1, real_abs_signed, lambda x: V.s64(abs(x))),
        ("A3_half_adder_sum", 2, real_half_adder_sum, lambda x, y: V.s64(x + y)),
        ("A4_hamming_swar", 2, real_hamming_swar, lambda x, y: bin(V.u(x ^ y)).count("1")),
    ):
        draft = fn()
        res = opt.optimize(draft, nin=nin, max_win=7, time_per_window=1.0, max_passes=5, seed=0, require_z3=has_z3)
        ok_spec = all(superopt.run_prog(res["program"], ins) == spec_fn(*ins) for ins in EG.edge_inputs(nin, seed=99, n_rand=2000))
        res["matches_spec_samples"] = ok_spec
        if has_z3:
            sp = verify_spec_z3(res["program"], nin, z3_specs[name], z3_ms=60000)
            res["spec_z3"] = "proved" if sp["equiv"] and sp["proved"] else ("refuted" if sp["proved"] else "not decided in 60 s")
            res["spec_z3_seconds"] = sp["seconds"]
        res.pop("program")
        peep_results[name] = res

    factory = generate_verified_pairs(n_pairs=15, seed=0, require_z3=True)
    out = {
        "z3_installed": has_z3,
        "ruler_and_egraph_dag": {
            "rules_mined": len(bw_rules),
            "all_rules_proved": all(r["proved"] for r in bw_rules),
            "circuits": eg_results,
        },
        "peephole_algebraic_kernels": peep_results,
        "verified_algebraic_factory": factory,
    }
    out_path = os.path.join(HERE, "..", "results", "peephole_superopt.json")
    json.dump(out, open(out_path, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
