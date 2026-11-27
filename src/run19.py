"""Study 19: the context mixer of study 18 on a public benchmark, enwik8 (the first 10^8 bytes of the English Wikipedia
dump of 3 March 2006; Large Text Compression Benchmark, Hutter Prize). The file is not in the repository.

Protocol C, compression (the benchmark's own protocol): the model starts empty, learns while it codes, and writes a
real compressed file with an arithmetic coder; the file is decoded again and compared byte for byte.
Protocol L, language modelling (the split of the neural papers): learn the first 90 MB, validate on the next 5 MB,
test on the last 5 MB, everything learned frozen; and the same while it keeps learning.

Run with python3 -I (the data file is a download and is passed as an argument):

  python3 -I run19.py check <enwik8 | enwik8.gz | enwik8.zip>   verify size, MD5 and SHA-1 against the official values
  python3 -I run19.py sweep <enwik8>                            settings, on the first 10 MB only
  python3 -I run19.py compress <enwik8> <out.cmx>               protocol C with the setting the sweep fixed
  python3 -I run19.py decompress <out.cmx> <enwik8>             decode and compare
  python3 -I run19.py lm <enwik8>                               protocol L
  python3 -I run19.py dry <megabytes>                           the same machinery on local program text (no download)
"""
import glob, gzip, hashlib, json, os, resource, sys, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                                        # -I leaves the script's folder off the path
import numpy as np
import ctxmix as CX

RES = os.path.join(HERE, "..", "results")
SIZE, MD5, SHA1 = 100_000_000, "a1fa5ffddb56f4953e226637dabbb36a", "57b8363b814821dc9d47aa4d41f58733519076b2"
MARK = b"</page>\n"                                             # an article ends here; the next stream starts after it
PREFIX = 10_000_000                                             # every choice of protocol C is made on these first bytes

# the text setting of study 18 with the weights per tree node (nnps/sequence.py TEXT), unchanged
BASE = dict(nbits=8, orders=10, text=True, local_orders=(1, 2, 3, 4, 5, 6), local_text=(0, 1, 7), match=(4, 10), limit_g=255, limit_l=30,
            lr=0.02, opt="adagrad", apm=True, node_mixer=True)
MODES = {"one stream": (b"", False), "articles, learning at once": (MARK, False), "articles, added when they end": (MARK, True)}
# single changes tried on the prefix; each is kept if it saves more than 0.002 bits per character there
CHANGES = {"without the program-text contexts (character above, indentation)": {"text": False, "text_models": (0, 1, 2, 3, 7)},
           "global counts up to 1023": {"limit_g": 1023}, "local counts up to 255": {"limit_l": 255},
           "match lengths 6 and 16": {"match": (6, 16)}, "match lengths 8 and 24": {"match": (8, 24)},
           "contexts of up to 8 characters": {"orders": 8}, "contexts of up to 6 characters": {"orders": 6},
           "mixer step 0.01": {"lr": 0.01}, "mixer step 0.05": {"lr": 0.05}, "tables of half the size": {"hbits_max": 21}}
KEEP = 0.002


def read(path):
    if path.endswith(".gz"):
        return gzip.open(path, "rb").read()
    if path.endswith(".zip"):
        z = zipfile.ZipFile(path)
        return z.read(z.namelist()[0])
    return open(path, "rb").read()


def verified(path):
    data = read(path)
    ok = len(data) == SIZE and hashlib.md5(data).hexdigest() == MD5 and hashlib.sha1(data).hexdigest() == SHA1
    if not ok:
        raise SystemExit(f"{path}: {len(data):,} bytes, md5 {hashlib.md5(data).hexdigest()}, sha1 {hashlib.sha1(data).hexdigest()}: NOT the official enwik8")
    return data


def bpc(nbytes, n):
    return 8.0 * nbytes / n


def pack(data, cfg, mode, step=0):
    """Compress with a fresh model; returns (file bytes, seconds, sizes at every `step` symbols)."""
    term, delayed = MODES[mode]
    m = CX.ContextMixer(**cfg)
    t0 = time.time()
    blob = m.compress(data, terminator=term, delayed=delayed, step=step)
    secs, marks, mem = time.time() - t0, m.marks.copy(), m.memory_mb()
    m.close()
    return blob, secs, marks, mem


def with_boundaries(data, start_new=True):
    """Symbols with -1 where a new article starts (after every end mark), as the compressor places them."""
    s = np.frombuffer(data, dtype=np.uint8).astype(np.int32)
    ends = []
    i = data.find(MARK)
    while i >= 0:
        ends.append(i + len(MARK))
        i = data.find(MARK, i + len(MARK))
    ends = np.array([e for e in ends if e < len(s)], dtype=np.int64)
    out = np.insert(s, ends, -1)
    return np.concatenate([[-1], out]).astype(np.int32) if start_new else out


def local_text(n):
    """A stand-in of n bytes made from Python files installed on this machine (sorted, joined by the article mark)."""
    import sysconfig
    root = sysconfig.get_paths()["purelib"]
    parts, size = [], 0
    for p in sorted(glob.glob(os.path.join(root, "**", "*.py"), recursive=True)):
        b = open(p, "rb").read()
        if b and MARK not in b:
            parts.append(b + b"\n" + MARK)
            size += len(parts[-1])
            if size >= n:
                break
    return b"".join(parts)[:n]


def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


if __name__ == "__main__":
    what = sys.argv[1]
    say = lambda m: print(m, flush=True)
    if what == "check":
        data = verified(sys.argv[2])
        plain = os.path.join(os.path.dirname(os.path.abspath(sys.argv[2])), "enwik8")
        if not os.path.exists(plain):
            open(plain, "wb").write(data)
        say(f"official enwik8: {len(data):,} bytes, md5 {MD5}, sha1 {SHA1}; plain file at {plain}; {data.count(MARK):,} articles end inside it")
    elif what == "sweep":
        data = verified(sys.argv[2])[:PREFIX]
        path = os.path.join(RES, "results19_sweep.json")
        rec = json.load(open(path)) if os.path.exists(path) else {"prefix_bytes": PREFIX, "runs": {}}

        def run(name, cfg, mode):
            if name not in rec["runs"]:
                blob, secs, _, mem = pack(data, cfg, mode)
                rec["runs"][name] = {"bytes": len(blob), "bpc": bpc(len(blob), len(data)), "seconds": secs, "tables_mb": mem}
                json.dump(rec, open(path, "w"), indent=1)
            r = rec["runs"][name]
            say(f"{name:78s} {r['bytes']:>10,} bytes  {r['bpc']:.4f} bits per character  {r['seconds']:5.0f}s")
            return r["bpc"]
        scores = {mode: run(f"base, {mode}", BASE, mode) for mode in MODES}
        mode = min(scores, key=scores.get)
        base = scores[mode]
        kept, singles = {}, {}
        for name, change in CHANGES.items():
            singles[name] = run(f"{mode}: {name}", {**BASE, **change}, mode)
            if base - singles[name] > KEEP:
                kept[name] = change
        cfg = dict(BASE)
        for change in kept.values():
            cfg.update(change)
        final, score = cfg, base
        if kept:
            both = run(f"{mode}: " + " + ".join(kept), cfg, mode) if len(kept) > 1 else singles[next(iter(kept))]
            best = min(singles, key=singles.get)
            if both <= singles[best]:
                score = both
            else:                                               # the combination is not better than the best single change: use that one
                final, score, kept = {**BASE, **CHANGES[best]}, singles[best], {best: CHANGES[best]}
        rec["final"] = {"mode": mode, "changes": list(kept), "cfg": {k: (list(v) if isinstance(v, tuple) else v) for k, v in final.items()}, "prefix_bpc": score}
        json.dump(rec, open(path, "w"), indent=1)
        say(f"fixed for the whole file: {mode}; changes kept: {list(kept) or 'none'}; {score:.4f} bits per character on the first {PREFIX:,} bytes")
    elif what in ("compress", "dry"):
        if what == "dry":
            data, out_path, tag = local_text(int(float(sys.argv[2]) * 1e6)), "/tmp/dry19.cmx", f"dry_{sys.argv[2]}"
            cfg, mode = dict(BASE), sys.argv[3] if len(sys.argv) > 3 else "articles, learning at once"
        else:
            data, out_path, tag = verified(sys.argv[2]), sys.argv[3], "compress"
            f = json.load(open(os.path.join(RES, "results19_sweep.json")))["final"]
            cfg, mode = {k: (tuple(v) if isinstance(v, list) else v) for k, v in f["cfg"].items()}, f["mode"]
        blob, secs, marks, mem = pack(data, cfg, mode, step=1_000_000)
        open(out_path, "wb").write(blob)
        res = {"input_bytes": len(data), "compressed_bytes": len(blob), "bpc": bpc(len(blob), len(data)), "seconds": secs, "tables_mb": mem,
               "peak_memory_mb": rss_mb(), "mode": mode, "cfg": {k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.items()},
               "bytes_after_each_mb": [int(x) + 12 for x in marks], "sha1_compressed": hashlib.sha1(blob).hexdigest()}
        if len(marks) >= 100:
            res["bpc_last_5mb"] = bpc(len(blob) - 12 - int(marks[94]), 5_000_000)       # what the last 5 MB cost, having learned the first 95
            res["bpc_first_mb"], res["bpc_last_mb"] = bpc(int(marks[0]), 1e6), bpc(int(marks[-1] - marks[-2]), 1e6)
        json.dump(res, open(os.path.join(RES, f"results19_{tag}.json"), "w"), indent=1)
        say(f"{len(data):,} -> {len(blob):,} bytes, {res['bpc']:.4f} bits per character, {secs:.0f}s ({1e6*secs/len(data):.1f} microseconds per byte), "
            f"tables {mem:.0f} MB, peak memory {res['peak_memory_mb']:.0f} MB" + (f"; last 5 MB at {res['bpc_last_5mb']:.4f}" if "bpc_last_5mb" in res else ""))
        if what == "dry":                                       # decode at once and compare
            term, delayed = MODES[mode]
            t0 = time.time()
            back = CX.ContextMixer(**cfg).decompress(blob, terminator=term, delayed=delayed)
            same = back.astype(np.uint8).tobytes() == data
            say(f"decoded in {time.time()-t0:.0f}s, identical: {same}; peak memory {rss_mb():.0f} MB")
            res.update(decoded_identical=bool(same), decode_seconds=time.time() - t0)
            json.dump(res, open(os.path.join(RES, f"results19_{tag}.json"), "w"), indent=1)
    elif what == "decompress":
        blob, data = open(sys.argv[2], "rb").read(), verified(sys.argv[3])
        f = json.load(open(os.path.join(RES, "results19_sweep.json")))["final"]
        cfg, (term, delayed) = {k: (tuple(v) if isinstance(v, list) else v) for k, v in f["cfg"].items()}, MODES[f["mode"]]
        t0 = time.time()
        back = CX.ContextMixer(**cfg).decompress(blob, terminator=term, delayed=delayed).astype(np.uint8).tobytes()
        res = {"compressed_bytes": len(blob), "decoded_bytes": len(back), "identical": back == data, "sha1_decoded": hashlib.sha1(back).hexdigest(),
               "sha1_official": SHA1, "seconds": time.time() - t0, "peak_memory_mb": rss_mb()}
        json.dump(res, open(os.path.join(RES, "results19_decompress.json"), "w"), indent=1)
        say(f"decoded {len(back):,} bytes in {res['seconds']:.0f}s; identical to enwik8: {res['identical']}; sha1 {res['sha1_decoded']}")
    elif what == "lm":
        data = verified(sys.argv[2])
        f = json.load(open(os.path.join(RES, "results19_sweep.json")))["final"]
        cfg = {k: (tuple(v) if isinstance(v, list) else v) for k, v in f["cfg"].items()}
        parts = {"train": with_boundaries(data[:90_000_000]), "val": with_boundaries(data[90_000_000:95_000_000]), "test": with_boundaries(data[95_000_000:])}
        del data
        m = CX.ContextMixer(**cfg)
        m._build(n=100_000_000)
        LN2, res, t0 = np.log(2), {"cfg": f["cfg"]}, time.time()

        def learn(S):                                           # every article is predicted first, then added to the tables
            cut, total = np.r_[np.flatnonzero(S < 0), len(S)], 0.0
            for a, b in zip(cut[:-1], cut[1:]):
                total += m._run(S[a:b], None, 2).sum()
                m.lib.cm_rewind(m.h, int(b - a))
                m._run(S[a:b], None, 5)
            return total / LN2 / int((S >= 0).sum())
        res["train_bpc_while_learning"] = learn(parts["train"])
        res["train_seconds"] = time.time() - t0
        say(f"learned 90 MB in {res['train_seconds']:.0f}s ({res['train_bpc_while_learning']:.4f} bits per character while learning)")
        for p in ("val", "test"):                              # frozen
            S = parts[p]
            res[f"{p}_bpc_frozen"] = float(m.score(S).sum() / LN2 / int((S >= 0).sum()))
            say(f"{p}, everything frozen: {res[f'{p}_bpc_frozen']:.4f} bits per character")
        for p in ("val", "test"):                              # the same model goes on learning article by article
            res[f"{p}_bpc_learning"] = learn(parts[p])
            say(f"{p}, still learning: {res[f'{p}_bpc_learning']:.4f} bits per character")
        res.update(seconds=time.time() - t0, peak_memory_mb=rss_mb(), tables_mb=m.memory_mb())
        json.dump(res, open(os.path.join(RES, "results19_lm.json"), "w"), indent=1)
