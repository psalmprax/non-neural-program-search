"""Study 29 check (registered): does any test program compute the same function as a training program? Each
program is run on 40 inputs drawn once per vocabulary and input signature; two programs with the same signature and
the same outputs (a crash counts as an output) are checked on 500 more inputs. Programs that crash on all 40 inputs
are counted apart. python3 overlap29.py <test tag> -> results/overlap29_<tag>.json"""
import json
import random
import sys

import run29
import vocab


def inputs(V, voc, sig, n, salt=""):
    rng = random.Random(f"overlap29-{voc}-{','.join(sig)}{salt}")
    return [V.sample_inputs(rng, list(sig)) for _ in range(n)]


def fp(V, prog, sig, ins):
    out = []
    for x in ins:
        env = vocab.run(V, prog, list(sig), x)
        out.append(None if env is None else repr(env[-1]))
    return tuple(out)


def main(tag):
    res = {}
    for voc in run29.VOCS:
        V = run29.V_(voc)
        canon, more = {}, {}
        table = {}
        for seed in run29.REG["training_seeds"]:
            for t in run29.train_tasks(voc, seed):
                sig = tuple(t["sig"])
                if sig not in canon:
                    canon[sig] = inputs(V, voc, sig, 40)
                    more[sig] = inputs(V, voc, sig, 500, "-more")
                table.setdefault((sig, fp(V, t["prog"], sig, canon[sig])), []).append(t["prog"])
        out = {}
        for pos, t in enumerate(run29.load_tasks(voc, tag)):
            sig = tuple(t["sig"])
            if sig not in canon:
                canon[sig] = inputs(V, voc, sig, 40)
                more[sig] = inputs(V, voc, sig, 500, "-more")
            key = fp(V, t["prog"], sig, canon[sig])
            c = out.setdefault(str(t["length"]), {"tasks": 0, "crash on all 40": 0, "same function as a training program": 0, "positions": [], "examples": []})
            c["tasks"] += 1
            if all(x is None for x in key):
                c["crash on all 40"] += 1
                continue
            ref = fp(V, t["prog"], sig, more[sig])
            hit = [p for p in table.get((sig, key), []) if fp(V, p, sig, more[sig]) == ref]
            if hit:
                c["same function as a training program"] += 1
                c["positions"].append(pos)
                if len(c["examples"]) < 5:
                    c["examples"].append({"index": t["index"], "test program": t["prog"], "training program": hit[0]})
        res[voc] = out
        print(voc, {k: {a: b for a, b in v.items() if a not in ("examples", "positions")} for k, v in out.items()}, flush=True)
    json.dump(res, open(f"{run29.RES}/overlap29_{tag}.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
