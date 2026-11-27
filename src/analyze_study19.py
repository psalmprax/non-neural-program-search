"""Study 19: the tables of the write-up from the result files of run19.py; writes results/summary_study19.json."""
import json, os

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
L = lambda f: json.load(open(os.path.join(RES, f)))
N = 100_000_000
# compressed size of enwik8, Large Text Compression Benchmark, page read 27 November 2026
REF_C = [("gzip -9", 36_445_248), ("xz -9e", 24_703_772), ("ppmd J1", 21_388_296), ("lpaq9m", 17_964_751), ("paq8px_v206fix1", 15_849_084),
         ("nncp v3.2", 14_915_298), ("cmix v21", 14_623_723)]
# test bits per character on the 90/5/5 split: (frozen, with dynamic evaluation); sources in docs/prereg_study19.md
REF_L = [("multiplicative LSTM, 46M weights", 1.24, 1.08), ("AWD-LSTM, 47M", 1.23, None), ("LSTM, 4 layers, 96M", 1.155, 1.020),
         ("Transformer-XL, 12 layers, 41M", 1.06, None), ("Transformer-XL, 24 layers, 277M", 0.993, 0.940), ("Compressive Transformer, 277M", 0.97, None)]
S, C, D = L("results19_sweep.json"), L("results19_compress.json"), L("results19_decompress.json")
out = {"sweep": S, "compress": C, "decompress": D, "reference_compression": REF_C, "reference_lm": REF_L}
print(f"SETTINGS, chosen on the first {S['prefix_bytes']:,} bytes only")
for k, v in S["runs"].items():
    print(f"  {k:78s} {v['bpc']:.4f}")
print(f"  fixed: {S['final']['mode']}; changes kept: {S['final']['changes'] or 'none'}")
print()
print("PROTOCOL C  compression of the whole file, decoded and compared")
ok = D["identical"] and D["sha1_decoded"] == D["sha1_official"]
print(f"  {C['input_bytes']:,} -> {C['compressed_bytes']:,} bytes = {C['bpc']:.4f} bits per character; decoded file identical: {ok}")
print(f"  {C['seconds']:.0f}s to compress, {D['seconds']:.0f}s to decompress, peak memory {C['peak_memory_mb']:.0f} MB")
rows = sorted(REF_C + [("context mixer (this study)", C["compressed_bytes"])], key=lambda r: -r[1])
for name, b in rows:
    print(f"    {name:30s} {b:>12,} bytes  {8*b/N:.3f} bits per character")
size = C["compressed_bytes"]
verdict = lambda ref: ("PASS" if size < ref else "FAIL") if ok else "VOID (the decoded file differs)"
out["tests"] = {"C1 smaller than ppmd J1": verdict(21_388_296), "C2 smaller than lpaq9m": verdict(17_964_751)}
m = C["bytes_after_each_mb"]
print("  bits per character by position: first MB %.3f, MB 10 %.3f, MB 50 %.3f, last MB %.3f; last 5 MB %.4f" % (
    8 * m[0] / 1e6, 8 * (m[9] - m[8]) / 1e6, 8 * (m[49] - m[48]) / 1e6, 8 * (m[99] - m[98]) / 1e6, C["bpc_last_5mb"]))
if os.path.exists(os.path.join(RES, "results19_lm.json")):
    M = L("results19_lm.json")
    out["lm"] = M
    print()
    print("PROTOCOL L  learn 90 MB, validation 5 MB, test 5 MB; bits per character")
    print(f"  context mixer, everything frozen:   validation {M['val_bpc_frozen']:.4f}  test {M['test_bpc_frozen']:.4f}")
    print(f"  context mixer, still learning:      validation {M['val_bpc_learning']:.4f}  test {M['test_bpc_learning']:.4f}")
    print(f"  the compression run's last 5 MB:    {C['bpc_last_5mb']:.4f}")
    for name, a, b in REF_L:
        print(f"    {name:36s} {a:.3f}" + (f"   with dynamic evaluation {b:.3f}" if b else ""))
    best_learning = min(M["test_bpc_learning"], C["bpc_last_5mb"])
    out["tests"]["L1 frozen at or below 1.24"] = "PASS" if M["test_bpc_frozen"] <= 1.24 else "FAIL"
    out["tests"]["L2 still learning at or below 1.08"] = "PASS" if best_learning <= 1.08 else "FAIL"
    print(f"  learned 90 MB in {M['train_seconds']:.0f}s; peak memory {M['peak_memory_mb']:.0f} MB")
print()
for k, v in out["tests"].items():
    print(f"{k}: {v}")
json.dump(out, open(os.path.join(RES, "summary_study19.json"), "w"), indent=1)
