"""Study 18: collect the results of run18.py into results/summary_study18.json and print the tables of the write-up."""
import json, os

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
L = lambda f: json.load(open(os.path.join(RES, f)))
A, B, F = L("results18_test_A.json"), L("results18_test_B.json"), L("results18_fraud.json")
out = {"A": A, "B": B, "fraud": F}
print("STREAM A  characters of program text (Python standard library of this machine), unseen files")
print(f"  {A['n_chars']:,} test characters in {A['n_files']} files; bits per character (lower is better), next character right")
rows = [("gzip -9 on the test files alone", A["compressors_bits"]["gzip -9 (no memory of the training text)"], None),
        ("bzip2 -9 on the test files alone", A["compressors_bits"]["bzip2 -9 (no memory of the training text)"], None),
        ("xz -9e after the training text", A["compressors_bits"]["xz -9e"], None),
        (f"Kneser-Ney n-gram (order {A['info']['kneser_ney']['order']}, discount {A['info']['kneser_ney']['discount']})", A["bits"]["kn"], None),
        ("recurrent net, 256 units, 40 min on one core", A["bits"]["gru"], A["top1"]["gru"]),
        ("context mixer limited to the last 3 characters", A["bits"]["cm_last3"], A["top1"]["cm_last3"]),
        ("context mixer (frozen)", A["bits"]["cm"], A["top1"]["cm"]),
        ("context mixer that keeps learning (separate report)", A["bits"]["cm_adaptive"], None)]
if os.path.exists(os.path.join(RES, "results18_explore_node_A.json")):
    E = L("results18_explore_node_A.json")
    out["A_explore_node"] = E
    rows.append(("exploratory, after the test: + weights per tree node", E["test_bits"], E["top1"]))
for name, b, t in rows:
    print(f"    {name:54s} {b:.3f}" + (f"   {100*t:.1f}%" if t is not None else ""))
for k, v in A["tests"].items():
    print(f"  {k}: {v['gain_bits']:+.3f} bits ({v['lo']:+.3f} to {v['hi']:+.3f}) -> {v['verdict']}")
bp = A["by_position"]
print("  by position in the file: " + " | ".join(bp["labels"]))
for k in ("kn", "gru", "cm"):
    print(f"    {k:4s} " + "  ".join(f"{x:.3f}" for x in bp[k]))
print(f"  right character given at least 90% probability: n-gram {100*A['confident']['kn']:.1f}%, recurrent net {100*A['confident']['gru']:.1f}%, mixer {100*A['confident']['cm']:.1f}%")
dev = {s: L(f"results18_dev_A_{s}.json") for s in ("lr", "s2", "s3")}
out["A_dev"] = dev
print("  what each part adds (validation, bits per character):")
for r in dev["s3"]["rows"]:
    print(f"    {r['name']:54s} {r['val_bits']:.3f}")
print()
print("STREAM B  payment tokens (BankSim), test period (steps 140-179)")
print(f"  {B['n_tokens']:,} tokens of {B['n_customers']:,} customers; bits per token")
names = {"kn": f"Kneser-Ney n-gram (order {B['info']['kneser_ney']['order']})", "gru64": "recurrent net, 64 units, 10 min on one core", "gru64_repeat": "  the same, second run",
         "cm_last3": "context mixer limited to the last 3 tokens", "cm": "context mixer (registered setting)", "cm_plus": "context mixer + side contexts (added arm)"}
for k in ("kn", "cm_last3", "cm", "cm_plus", "gru64", "gru64_repeat"):
    if k in B["bits"]:
        print(f"    {names[k]:54s} {B['bits'][k]:.4f}")
for k, v in B["tests"].items():
    print(f"  {k}: {v['gain_bits']:+.4f} bits ({v['lo']:+.4f} to {v['hi']:+.4f}) -> {v['verdict']}")
out["B_dev"] = {s: L(f"results18_dev_B_{s}.json") for s in ("s1", "s2", "s3", "x1", "x2", "x3", "x4", "x5")}
print()
print("FRAUD  protocol of study 17 (models learn from one half of the customers and score the other half)")
for k in ("kn3", "hmm32", "kraus8c4", "cm", "cm_plus"):
    print(f"    {k:10s} test {F['bits_test'][k]:.3f} bits/token   fraud score AP {F['ap_test'][k]:.3f}")
for k, v in F["tests"].items():
    g = v.get("gain_bits", v.get("gain_ap"))
    print(f"  {k}: {g:+.4f} ({v['lo']:+.4f} to {v['hi']:+.4f}) -> {v['verdict']}")
for key in ("cm_plus", "cm"):
    H = L(f"results18_hybrid_{key}.json")
    out[f"hybrid_{key}"] = H
    m = H["metrics"]
    f1 = lambda k: m[k]["f1"] if isinstance(m[k], dict) and "f1" in m[k] else m[k]
    print(f"  F2 with the surprise of {key}: boosted trees + surprise - boosted trees F1 {H['Hb'][0]:+.3f} ({H['Hb'][1]:+.3f} to {H['Hb'][2]:+.3f}) -> {H['Hb_verdict']}; AP {H['boosted_ap'][1]:.3f} against {H['boosted_ap'][0]:.3f}")
json.dump(out, open(os.path.join(RES, "summary_study18.json"), "w"), indent=1)
