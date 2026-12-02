"""cmx on study 18's payment tokens (BankSim; token = category x amount quartile; one stream per customer; time split
train / validation / test as in studies 17 and 18). Exploratory, after the fact: study 18's numbers are known.

The shared model learns on the training period, customer after customer (mode 7); each customer's state is carried
on in bytes; validation and test are scored with the model frozen (mode 4: only the customer's own state learns).
Settings fixed before scoring: nbits 6, hbits 20, lbits 8, limit_g 255, limit_l 60, lr 6; no side contexts.
python3 cmx_banksim.py -> results/cmx_banksim.json
"""
import json
import os
import time

import numpy as np

import cmx

CACHE = os.environ.get("NNPS_CACHE18", "/home/claude/data/cache18")
RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def main():
    z = np.load(os.path.join(CACHE, "B.npz"))
    S, P, C = z["S"], z["period"], z["customer"]
    keep = S >= 0
    S, P, C = S[keep], P[keep], C[keep]
    order = np.argsort(C, kind="stable")                    # already by customer, then time
    S, P, C = S[order], P[order], C[order]
    starts = np.flatnonzero(np.r_[True, C[1:] != C[:-1]])
    ends = np.r_[starts[1:], len(C)]
    m = cmx.CMX(nbits=6, hbits=20, lbits=8, limit_g=255, limit_l=60, lr=6)
    t0 = time.process_time()
    ents = {}
    for a, b in zip(starts, ends):                          # training period: everything learns
        seg = S[a:b][P[a:b] == 0]
        e = m.entity()
        if len(seg):
            _, e = m.score(e, seg, mode=7)
        ents[int(C[a])] = e
    t_train = time.process_time() - t0
    bits = {1: [], 2: []}
    t0 = time.process_time()
    for a, b in zip(starts, ends):                          # validation, then test: the model frozen
        e = ents[int(C[a])]
        for per in (1, 2):
            seg = S[a:b][P[a:b] == per]
            if len(seg):
                c, e = m.score(e, seg, mode=4)
                bits[per].append(c)
    t_score = time.process_time() - t0
    out = {"tokens": {"validation": int(sum(len(x) for x in bits[1])), "test": int(sum(len(x) for x in bits[2]))},
           "bits per token": {"validation": float(np.concatenate(bits[1]).mean()), "test": float(np.concatenate(bits[2]).mean())},
           "entity state bytes": m.esize, "model bytes": None, "cpu seconds": {"train": round(t_train, 1), "score": round(t_score, 1)},
           "study 18, test period (README)": {"Kneser-Ney 3-gram": 2.883, "ctxmix (registered)": 2.864, "ctxmix + side contexts": 2.823,
                                              "GRU 64": 2.780},
           "study 18, validation": {"ctxmix (registered)": 2.876, "ctxmix + side contexts": 2.838}}
    path = os.path.join(RES, "cmx_banksim.model")
    m.save(path)
    out["model bytes"] = os.path.getsize(path)
    os.remove(path)
    json.dump(out, open(os.path.join(RES, "cmx_banksim.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
