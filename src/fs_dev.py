"""Development runs of feature synthesis (dev seed 100 only).  Usage: python3 fs_dev.py list|loop [n_train]"""
import paths  # results are read from and written to ../results
import sys, time
import numpy as np
import featsynth as FS

lang = sys.argv[1]
ntr = int(sys.argv[2]) if len(sys.argv) > 2 else 5000

if lang == "list":
    from dsl import make_dataset, FEAT_CARD, NPRIM
    import autofeat, lab
    from lab import Proto, evaluate
    train, val, test = make_dataset(ntr, "uniform", 1001), make_dataset(1500, "uniform", 1002), make_dataset(300, "uniform", 1003)
    L = np.array([len(t["prog"]) for t in test])
    kit = FS.list_kit()

    def run(name, proto):
        t0 = time.time()
        X, y = proto.dataset(train); Xv, yv = proto.dataset(val)
        rs = time.time() - t0
        m = lab.Boosted().fit(X, y, Xv, yv, proto.cards)
        cands, _, ss = evaluate(m, proto, test, 1000)
        c = np.array([x if x is not None else 10**9 for x in cands])
        print(f"{name:26s} @100 {np.mean(c<=100):.3f} @1000 {np.mean(c<=1000):.3f} long {np.mean(c[L>=5]<=1000):.3f} | {len(proto.cards)-2} feats, "
              f"{1e6*rs/(len(y)+len(yv)):.0f} us/row, search {ss:.1f}s ({1e6*ss/sum(min(x, 1000) for x in c):.0f} us/candidate)", flush=True)
    mk = lambda F: Proto("exec:fs", lambda cur, tgt: F([cur], tgt), F.cards)
    run("hand + grammar (60)", Proto("exec:b", autofeat.both, FEAT_CARD + autofeat.CARDS))
    for kind in ("sym", "full"):
        sel, log = FS.select(train[:2500], kit, kind, mk, NPRIM, 2)
        print(f"# pool {kind}: {log['pool']} candidates, pool {log['pool_s']:.0f}s select {log['select_s']:.0f}s, selected {log['selected']}; top: {log['top'][:6]}", flush=True)
        run(f"synthesised, pool {kind}", mk(FS.Featurizer(sel, kit)))
else:
    import reglang as R, klearn
    train, val, test = R.make_dataset(ntr, 10001), R.make_dataset(1500, 10002), R.make_dataset(300, 10003)
    L = np.array([len(t["prog"]) for t in test])
    kit = FS.loop_kit()
    print(f"# loop kit: {len(kit.fn)} behaviourally distinct transformers from bodies of <= 2 tokens, e.g. {kit.names[:8]}", flush=True)

    class SynthProto(R.RProto):
        def __init__(self, F):
            self.kind, self.F = "synth", F
            self.cards = F.cards + [R.NT + 1, R.NT + 1, R.MAXLEN]

        def row(self, task, prefix, st):
            d = len(prefix)
            objs = [[s[j] for s in st] for j in range(4)] + [task["ins"]]
            return self.F(objs, task["outs"]) + (prefix[-1] if d else R.START, prefix[-2] if d > 1 else R.START, d)

    def run(name, proto, ff=0.8):
        t0 = time.time()
        X, y = proto.dataset(train); Xv, yv = proto.dataset(val)
        rs = time.time() - t0
        m = klearn.BoostedK(R.NT, feature_fraction=ff).fit(X, y, Xv, yv)
        cands, _, ss = R.evaluate(m, proto, test, 1000)
        c = np.array([x if x is not None else 10**9 for x in cands])
        print(f"{name:26s} @100 {np.mean(c<=100):.3f} @1000 {np.mean(c<=1000):.3f} len4 {np.mean(c[L==4]<=1000):.2f} len5 {np.mean(c[L==5]<=1000):.2f} | "
              f"{len(proto.cards)-3} feats, {1e3*rs/(len(y)+len(yv)):.2f} ms/row, search {ss:.0f}s", flush=True)
    run("hand grammar on traces", R.RProto("trace"), 0.5)
    sel, log = FS.select(train[:1200], kit, "sym", SynthProto, R.NT, 3, static=(4,))
    print(f"# pool sym: {log['pool']} candidates, {log['rows']} rows, pool {log['pool_s']:.0f}s select {log['select_s']:.0f}s, selected {log['selected']}", flush=True)
    for d in log["top"]:
        print("#     ", d)
    F = FS.Featurizer(sel, kit, static=(4,))
    print(f"# selected features use {F.n_transforms} (object, transform) pairs per node", flush=True)
    run("synthesised, pool sym", SynthProto(F))
