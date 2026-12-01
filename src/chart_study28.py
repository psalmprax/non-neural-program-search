"""The chart of study 28 (docs/study28.svg/.png): share right against CPU seconds on the hard cell of each vocabulary,
for the plain search (grey, dashed: the baseline), the scorer on generated relations, and the vocabulary-free
scorer trained on all three vocabularies and on the two others only. Reads results/summary_study28.json.
Colors: the first three categorical slots (validated all-pairs on a light surface); end values are labelled."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(HERE, "..", "results", "summary_study28.json")))["vocabularies"]
ARMS = [("gen", "scorer on generated relations", "#257de0", "-"), ("uni_pool", "one scorer for all three vocabularies", "#f47230", "-"),
        ("uni_loo", "the same, trained without this vocabulary", "#00b894", "-"), ("plain", "plain search (no learning)", "#8c8c8c", "--")]
XS, KEYS = [0.1, 0.31, 1.0, 3.0], ["cpu 0.1", "cpu 0.31", "cpu 1", "cpu 3"]
PANELS = [("st", "6 lines", "Strings, 6-line tasks"), ("il", "6 lines", "Integer lists, 6-line tasks"), ("bv", "5 lines", "Bit-vectors, 5-line tasks")]
fig, axes = plt.subplots(1, 3, figsize=(13, 4.4))
for ax, (voc, cell, title) in zip(axes, PANELS):
    C = S[voc][cell]
    top = max(C[a][k]["right"] for a, *_ in ARMS for k in KEYS)
    for arm, name, col, ls in ARMS:
        ys = [C[arm][k]["right"] for k in KEYS]
        ax.plot(XS, ys, color=col, lw=2, ls=ls, marker="o", ms=7, mec="white", mew=1.5, label=name, zorder=3 if arm != "plain" else 2)
    ends = sorted((C[a][KEYS[-1]]["right"], a) for a, *_ in ARMS)
    placed = []
    for y, a in ends:
        yy = y if not placed or y - placed[-1] > (top + 1) * 0.07 else placed[-1] + (top + 1) * 0.07
        placed.append(yy)
        ax.annotate(f"{y:.0f}%", (XS[-1], y), xytext=(XS[-1] * 1.17, yy), textcoords="data", va="center", fontsize=9, color="#191919")
    ax.set_xscale("log"); ax.set_xticks(XS); ax.set_xticklabels(["0.1", "0.31", "1", "3"]); ax.minorticks_off()
    ax.set_xlim(0.075, 6.0); ax.set_ylim(0, top * 1.2 + 1)
    ax.set_title(f"{title} ({C['tasks']})", fontsize=11, color="#191919", loc="left")
    ax.set_xlabel("CPU seconds per task", color="#666666", fontsize=9)
    ax.grid(axis="y", color="#e5e5e5", lw=0.8); ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color("#999999")
    ax.tick_params(colors="#666666", labelsize=9)
axes[0].set_ylabel("share right on 20 fresh inputs (%)", color="#666666", fontsize=10)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=9)
fig.suptitle("Study 28: the same method in three new vocabularies (hardest cell of each, mean of three runs)", x=0.01, ha="left", fontsize=12, color="#191919")
fig.tight_layout(rect=(0, 0.08, 1, 0.95))
out = os.path.join(HERE, "..", "docs", "study28")
fig.savefig(out + ".svg"); fig.savefig(out + ".png", dpi=130)
