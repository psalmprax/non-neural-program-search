"""Confirm the cause of the Steane single-error failure by patching a scratch copy in memory.

Usage: css_decoder_cause.py SRC OUT.json   (ran against commit 6bbdc0d; nothing on disk is changed)
"""
import sys, itertools, inspect, json
sys.path.insert(0, sys.argv[1])
import qec_x as q, qec_x_advanced as qa

src = inspect.getsource(qa.decode_css_bp_osd)
old = """            signed = llr if ((candidate >> v) & 1) == 0 else -llr
            total += math.log1p(math.exp(max(-60.0, min(60.0, -signed))))"""
assert old in src
patched = src.replace(old, """            total += prior if ((candidate >> v) & 1) else 0.0""").replace("def decode_css_bp_osd", "def decode_css_bp_osd_prior_cost")
ns = dict(vars(qa))
exec(patched, ns)
fixed = ns["decode_css_bp_osd_prior_cost"]


def rowspace(rows):
    s = {0}
    for r in rows:
        s |= {a ^ r for a in s}
    return s


def table(dec, checks, stabs, n, w):
    S = rowspace(stabs); ok = fail = 0
    for pos in itertools.combinations(range(n), w):
        e = sum(1 << i for i in pos)
        syn = [bin(e & c).count("1") & 1 for c in checks]
        d = dec(checks, syn, n_qubits=n, p=0.01)
        if d["status"] == "DECODED" and (e ^ d["correction_mask"]) in S:
            ok += 1
        else:
            fail += 1
    return ok, fail


st = q.steane_7_1_3()
tor = [c for c in q.propose_css_candidates(18) if c["n_qubits"] == 18][0]
rows = []
for name, c, n in (("Steane", st, 7), ("toric 18", tor, 18)):
    for w in (1, 2):
        a = table(qa.decode_css_bp_osd, c["hz"], c["hx"], n, w)
        b = table(fixed, c["hz"], c["hx"], n, w)
        rows.append({"code": name, "error_weight": w, "as_committed": {"corrected": a[0], "failed": a[1]},
                     "ranked_by_channel_prior": {"corrected": b[0], "failed": b[1]}})
        print(rows[-1])
json.dump(rows, open(sys.argv[2], "w"), indent=1)
