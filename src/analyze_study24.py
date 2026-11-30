"""Study 24: the registered tests B1-B5 and the descriptive results (docs/prereg_study24.md).
Usage: python3 analyze_study24.py [tag]     (tag "test": the benchmark and own tasks; "dev": the development seed)
Arms, seeds, time limit and tests are read from docs/prereg_study24.json."""
import glob, json, os, pickle, sys
import numpy as np

def main():                                                   # nothing runs on import (30 November); the output is unchanged
    HERE = os.path.dirname(os.path.abspath(__file__))
    RES = os.path.join(HERE, "..", "results")
    REG = json.load(open(os.path.join(HERE, "..", "docs", "prereg_study24.json")))
    tag = sys.argv[1] if len(sys.argv) > 1 else "test"
    T, BUDGET, NB = REG["T"], REG["budget"], 10000
    SEEDS = REG["seeds"] if tag == "test" else {"zero": [REG["dev_seed"]], "matched": [REG["dev_seed"]]}
    ARMS = list(REG["arms"])
    CONDS = ["zero", "matched"]
    ZIP3 = ("ZIPWITH(+)", "ZIPWITH(-)", "ZIPWITH(*)")

    # ---- load: per condition, seed and arm, a dict task id -> result
    runs, meta = {}, {}
    for c in CONDS:
        for s in SEEDS[c]:
            fs = sorted(glob.glob(f"{RES}/results24_{tag}_{c}_{s}_*of*.json"))
            assert fs, f"no results for {c} {s}"
            for f in fs:
                r = json.load(open(f))
                assert r["T"] == T, (f, r["T"])
                for j, i in enumerate(r["idx"]):
                    meta[i] = (r["split"][j], r["ref_len"][j])
                    for k in ARMS:
                        runs.setdefault((c, s, k), {})[i] = r["arms"][k][j]
    ids = sorted(meta)
    split = np.array([meta[i][0] for i in ids]); L = np.array([meta[i][1] for i in ids])
    pos = {i: n for n, i in enumerate(ids)}
    N = len(ids)


    def measure(c, k, what):
        """Per task: mean over the condition's training seeds that ran the task (nan where none did)."""
        acc, cnt = np.zeros(N), np.zeros(N)
        for s in SEEDS[c]:
            for i, x in runs[(c, s, k)].items():
                fit = x["prog"] is not None and x["cands"] <= BUDGET
                v = {"fits": fit, "right": fit and bool(x["right"]), "right_time": x["prog"] is not None and x["cpu"] <= T and bool(x["right"]),
                     "fits_time": x["prog"] is not None and x["cpu"] <= T}[what]
                acc[pos[i]] += v; cnt[pos[i]] += 1
        return np.where(cnt > 0, acc / np.maximum(cnt, 1), np.nan), cnt


    M = {(c, k, w): measure(c, k, w)[0] for c in CONDS for k in ARMS for w in ("fits", "right", "right_time", "fits_time")}
    nseed = {c: measure(c, ARMS[0], "fits")[1] for c in CONDS}
    lines = []


    def say(s=""):
        print(s); lines.append(s)


    def boot(d, mask, strata, seed=24):
        rng = np.random.default_rng(seed)
        parts = [np.where(mask & (strata == g))[0] for g in sorted(set(strata[mask]))]
        tot = sum(len(p) for p in parts)
        acc = np.zeros(NB)
        for p in parts:
            acc += d[p][rng.integers(0, len(p), (NB, len(p)))].sum(1)
        lo, hi = np.percentile(acc / tot, [2.5, 97.5])
        return float(d[mask].mean()), float(lo), float(hi)


    def verdict(lo, hi, floor):
        return "PASS" if lo > floor else "FAIL" if hi < floor else "INCONCLUSIVE"


    out = {"tag": tag, "T": T, "seeds": SEEDS, "tasks": int(N), "by_split": {}, "tests": {}, "descriptive": {}, "published": REG.get("published")}
    splits = [s for s in REG["splits_order"] if np.any(split == s)]
    say(f"Study 24, {tag}: {N} tasks; training seeds zero-shot {SEEDS['zero']}, matched {SEEDS['matched']}; budget {BUDGET:,} candidates; time limit {T} s")
    say("right = solved within 10,000 candidates and equal to the reference program on 20 fresh inputs; fits = solved on the 3 examples. Mean over training seeds.")
    say()
    hdr = f"{'tasks':28s} {'n':>5s} {'seeds':>5s} | " + " | ".join(f"{c[:4]} {k:5s} right  fits" for c in CONDS for k in ARMS)
    say(hdr)


    def row(name, mask):
        cells = []
        o = {"n": int(mask.sum()), "seeds": int(np.nanmin([nseed[c][mask].min() for c in CONDS]))}
        for c in CONDS:
            for k in ARMS:
                r, f = float(np.nanmean(M[(c, k, "right")][mask])), float(np.nanmean(M[(c, k, "fits")][mask]))
                o[f"{c}_{k}"] = {"right": r, "fits": f, "right_time": float(np.nanmean(M[(c, k, "right_time")][mask])), "fits_time": float(np.nanmean(M[(c, k, "fits_time")][mask]))}
                cells.append(f"{100*r:15.1f} {100*f:5.1f}")
        out["by_split"][name] = o
        say(f"{name:28s} {o['n']:5d} {o['seeds']:5d} | " + " | ".join(cells))


    for sp in splits:
        row(sp, split == sp)
        for l in sorted(set(L[split == sp])):
            if len(set(L[split == sp])) > 1:
                row(f"  {sp[:18]} {l} lines", (split == sp) & (L == l))
    reg_mask = np.isin(split, REG["test_splits"]) if tag == "test" else np.ones(N, bool)
    row("registered set", reg_mask)
    say()
    say(f"Registered tests ({int(reg_mask.sum())} tasks of {' and '.join(REG['test_splits']) if tag == 'test' else 'the development set'}; per task the mean over three training seeds; paired bootstrap over tasks within split, {NB:,} resamples)")
    for t in REG["tests"]:
        x, y, w, floor = t["x"], t["y"], t["measure"], t["floor"]
        a, b = M[(x[0], x[1], w)], M[(y[0], y[1], w)]
        d = a - b
        mean, lo, hi = boot(d, reg_mask, split)
        v = verdict(lo, hi, floor)
        out["tests"][t["name"]] = {"what": t["what"], "x": float(a[reg_mask].mean()), "y": float(b[reg_mask].mean()), "diff": mean, "lo": lo, "hi": hi, "floor": floor, "verdict": v, "n": int(reg_mask.sum())}
        say(f"  {t['name']} {x[0]} {x[1]} - {y[0]} {y[1]} ({w}): {100*a[reg_mask].mean():.1f}% - {100*b[reg_mask].mean():.1f}% = {100*mean:+.1f} points ({100*lo:+.1f} to {100*hi:+.1f})  {v}   [{t['what']}]")
    say()
    say("Descriptive (no pass mark)")


    def desc(name, x, y, w, mask):
        a, b = M[(x[0], x[1], w)], M[(y[0], y[1], w)]
        ok = mask & ~np.isnan(a) & ~np.isnan(b)
        if not ok.any():
            return
        mean, lo, hi = boot(a - b, ok, split)
        out["descriptive"][name] = {"x": float(a[ok].mean()), "y": float(b[ok].mean()), "diff": mean, "lo": lo, "hi": hi, "n": int(ok.sum())}
        say(f"  {name}: {100*a[ok].mean():.1f}% - {100*b[ok].mean():.1f}% = {100*mean:+.1f} ({100*lo:+.1f} to {100*hi:+.1f}), {int(ok.sum())} tasks")


    for sp in splits:
        m = split == sp
        desc(f"{sp}: matched pairs - matched none, right", ("matched", "pairs"), ("matched", "none"), "right", m)
        desc(f"{sp}: zero pairs - zero none, right", ("zero", "pairs"), ("zero", "none"), "right", m)
        desc(f"{sp}: matched pairs - zero pairs, right", ("matched", "pairs"), ("zero", "pairs"), "right", m)
        desc(f"{sp}: matched gen - matched pairs, right", ("matched", "gen"), ("matched", "pairs"), "right", m)
    desc("registered set: zero gen - zero pairs, right", ("zero", "gen"), ("zero", "pairs"), "right", reg_mask)
    desc("registered set: matched gen - matched none, right", ("matched", "gen"), ("matched", "none"), "right", reg_mask)
    desc("registered set: matched none - zero none, right", ("matched", "none"), ("zero", "none"), "right", reg_mask)
    desc("registered set: matched gen - zero gen, right", ("matched", "gen"), ("zero", "gen"), "right", reg_mask)
    desc("registered set: matched pairs - matched none, fits", ("matched", "pairs"), ("matched", "none"), "fits", reg_mask)
    desc("registered set: zero pairs - zero none, right within the time limit", ("zero", "pairs"), ("zero", "none"), "right_time", reg_mask)
    desc("registered set: matched gen - matched pairs, right within the time limit", ("matched", "gen"), ("matched", "pairs"), "right_time", reg_mask)
    for l in (4, 5):
        desc(f"registered set, {l} lines: matched pairs - matched none, right", ("matched", "pairs"), ("matched", "none"), "right", reg_mask & (L == l))

    # ---- further breakdowns need the tasks themselves
    tasks_file = os.path.join(os.environ.get("NNPS_CACHE20", "/home/claude/data/cache20"), f"tasks24_{tag}.pkl")
    if os.path.exists(tasks_file):
        sys.path.insert(0, HERE)
        import deepcoder as DC
        ts = pickle.load(open(tasks_file, "rb"))
        sig = np.array(["".join(ts[i]["sig"]) for i in ids])
        unused = np.array([any(j not in {a for _, args in ts[i]["prog"] for a in args} for j in range(len(ts[i]["sig"]))) for i in ids])
        lastn = np.array([DC.NAMES[ts[i]["prog"][-1][0]] for i in ids])
        kind = np.where(np.isin(lastn, ZIP3), "ZIPWITH + - *", np.where(np.char.startswith(lastn, "ZIPWITH"), "ZIPWITH min max", "other"))
        say()
        say("Benchmark tasks of the registered set by kind (right, mean over seeds): matched none / matched pairs / zero pairs")
        out["by_kind"] = {}
        bm = reg_mask & (split != "OWN")
        for name, m in [("one list as input", sig == "L"), ("two lists", sig == "LL"), ("list and number", sig == "LI"), ("an input the program does not use", unused), ("every input used", ~unused),
                        ("last line ZIPWITH + - *", kind == "ZIPWITH + - *"), ("last line ZIPWITH min max", kind == "ZIPWITH min max"), ("other last line", kind == "other")]:
            mm = bm & m
            if mm.any():
                v = [float(np.nanmean(M[(c, k, "right")][mm])) for c, k in (("matched", "none"), ("matched", "pairs"), ("zero", "pairs"))]
                out["by_kind"][name] = {"n": int(mm.sum()), "matched_none": v[0], "matched_pairs": v[1], "zero_pairs": v[2]}
                say(f"  {name:36s} {int(mm.sum()):5d}  {100*v[0]:5.1f} / {100*v[1]:5.1f} / {100*v[2]:5.1f}")
    say()
    say("Of the programs that fit the 3 examples, the share right on fresh inputs (all runs pooled):")
    out["fits_that_are_right"] = {}
    for sp in splits:
        cells = []
        for c in CONDS:
            for k in ARMS:
                f = r = 0
                for s in SEEDS[c]:
                    for i, x in runs[(c, s, k)].items():
                        if meta[i][0] == sp and x["prog"] is not None and x["cands"] <= BUDGET:
                            f += 1; r += bool(x["right"])
                out["fits_that_are_right"][f"{sp} {c} {k}"] = r / max(f, 1)
                cells.append(f"{c[:4]} {k} {100*r/max(f,1):.0f}%")
        say(f"  {sp:28s} " + ", ".join(cells))
    say()
    say("Per training seed, registered set, right: " + "; ".join(f"{c} {k}: " + "/".join(f"{100*np.mean([(x['prog'] is not None and x['cands'] <= BUDGET and bool(x['right'])) for i, x in runs[(c, s, k)].items() if reg_mask[pos[i]]]):.1f}" for s in SEEDS[c]) for c in CONDS for k in ARMS))
    say("Time per candidate (us): " + ", ".join(f"{c} {k} {1e6*sum(x['cpu_end'] for s in SEEDS[c] for x in runs[(c, s, k)].values())/sum(x['n'] for s in SEEDS[c] for x in runs[(c, s, k)].values()):.1f}" for c in CONDS for k in ARMS))
    nsol = sum(1 for v in runs.values() for x in v.values() if x["prog"] is not None)
    say(f"Solutions re-executed on their examples and compared with the reference program on fresh inputs: {nsol:,} in {sum(len(v) for v in runs.values()):,} runs")
    if out["published"] and tag == "test":
        p = out["published"]
        say()
        say(f"For orientation only (another measure, budget and training set): {p['note']}")
        m = split == "NONE"
        say("  this system on NONE, programs that fit within 10,000 candidates: " + ", ".join(f"{c} {k} {100*np.nanmean(M[(c, k, 'fits')][m]):.1f}%" for c in CONDS for k in ARMS))
    suffix = "" if tag == "test" else f"_{tag}"
    json.dump(out, open(f"{RES}/summary_study24{suffix}.json", "w"), indent=1)
    open(f"{RES}/analysis_study24{suffix}_output.txt", "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
