"""Study 28, development only (seed 100): per vocabulary and program length, how often a generated task needs its
length, how long the exact search takes to certify it, and how often the plain search fits / is right within
0.1, 1 and 3 CPU seconds. python3 explore28.py <vocabulary> <length> <tasks> [cert_limit_s]
-> results/explore28_<vocabulary>_<length>.json"""
import importlib
import json
import os
import random
import sys
import time

import numpy as np

import vocab
import xe

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def main(name, L, n, cert_limit=60.0):
    V = importlib.import_module("voc_" + name)
    E = xe.Engine(V)
    rng = random.Random(200000 + 1000 * 100 + 900 + L)
    made = kept = timeouts = 0
    cert_s, rows = [], []
    t0 = time.time()
    while kept < n and time.time() - t0 < 1500:
        t = vocab.make_task(V, rng, L)
        made += 1
        c0 = time.process_time()
        r = E.exact(t, L - 1, time_limit=cert_limit)
        cs = time.process_time() - c0
        if r["stopped"]:
            timeouts += 1
            continue
        if r["prog"] is not None:
            continue
        kept += 1
        cert_s.append(cs)
        fr = vocab.fresh_inputs(V, t, 2600003 + 7 * kept)
        s = E.search(t, maxl=L, time_limit=3.0, perm=vocab.order(V, 1))
        right = s["prog"] is not None and vocab.check(V, t, s["prog"]) and vocab.right_on(V, t, s["prog"], fr)
        if s["prog"] is not None:
            assert vocab.check(V, t, s["prog"]) and len(s["prog"]) == L, (t, s)
        rows.append({"cpu": s["cpu"] if s["prog"] else None, "right": bool(right), "exec": s["exec"], "values": s["values"], "fresh": len(fr)})
    out = {"vocabulary": name, "length": L, "made": made, "kept": kept, "cert_timeouts": timeouts,
           "cert_s_median": float(np.median(cert_s)) if cert_s else None, "cert_s_max": float(max(cert_s)) if cert_s else None,
           "lines_per_s": float(np.mean([r["exec"] for r in rows if r["cpu"] is None]) / 3.0) if any(r["cpu"] is None for r in rows) else None}
    for T in (0.1, 1.0, 3.0):
        out[f"fits {T:g}"] = round(100 * float(np.mean([r["cpu"] is not None and r["cpu"] <= T for r in rows])), 1) if rows else None
        out[f"right {T:g}"] = round(100 * float(np.mean([r["cpu"] is not None and r["cpu"] <= T and r["right"] for r in rows])), 1) if rows else None
    out["fresh min"] = min((r["fresh"] for r in rows), default=None)
    json.dump(out, open(f"{RES}/explore28_{name}_{L}.json", "w"), indent=1)
    print(json.dumps(out))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), *(float(x) for x in sys.argv[4:]))
