"""The chart of study 27 (docs/study27.svg/.png): share right against CPU seconds for the plain search and the two value
scorers (hand-written relations, generated relations), on the three cells. Reads results/summary_study27.json.
Colors: the first three categorical slots (validated all-pairs, light surface); end values are labelled because two
of the three are below 3:1 against white."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(HERE, "..", "results", "summary_study27.json")))["cells"]
ARMS = [("val_hand", "scorer on hand-written relations", "#257de0"), ("plain", "plain (no learning)", "#f47230"),
        ("val_gen", "scorer on generated relations", "#00b894")]
XS, KEYS = [0.05, 0.1, 0.31, 1.0, 3.0], ["cpu 0.05", "cpu 0.1", "cpu 0.31", "cpu 1", "cpu 3"]
PANELS = [("bench 6", "6-line tasks"), ("habits 6", "6-line tasks, habits split"), ("bench 5", "5-line tasks")]
fig, axes = plt.subplots(1, 3, figsize=(13, 4.3))
for ax, (cell, title) in zip(axes, PANELS):
    top = max(S[cell][a][k]["right"] for a, _, _ in ARMS for k in KEYS)
    for arm, name, col in ARMS:
        ys = [S[cell][arm][k]["right"] for k in KEYS]
        ax.plot(XS, ys, color=col, lw=2, marker="o", ms=8, mec="white", mew=2, label=name, zorder=3)
    ends = sorted(((S[cell][a][KEYS[-1]]["right"], a) for a, _, _ in ARMS))
    placed = []
    for y, a in ends:                              # end labels, nudged apart when close
        yy = y if not placed or y - placed[-1] > top * 0.06 else placed[-1] + top * 0.06
        placed.append(yy)
        ax.annotate(f"{y:.0f}%", (XS[-1], y), xytext=(XS[-1] * 1.18, yy), textcoords="data", va="center", fontsize=9, color="#191919")
    ax.set_xscale("log"); ax.set_xticks(XS); ax.set_xticklabels(["0.05", "0.1", "0.31", "1", "3"]); ax.minorticks_off()
    ax.set_xlim(0.035, 6.5); ax.set_ylim(0, top * 1.15 + 1)
    ax.set_title(f"{title} ({S[cell]['tasks']})", fontsize=11, color="#191919", loc="left")
    ax.set_xlabel("CPU seconds per task", color="#666666", fontsize=9)
    ax.grid(axis="y", color="#e5e5e5", lw=0.8); ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color("#999999")
    ax.tick_params(colors="#666666", labelsize=9)
axes[0].set_ylabel("share right on 20 fresh inputs (%)", color="#666666", fontsize=10)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=9)
fig.suptitle("Study 27: the same C search with no scorer, a scorer on hand-written relations, and one on relations made from the language",
             x=0.01, ha="left", fontsize=12, color="#191919")
fig.tight_layout(rect=(0, 0.08, 1, 0.95))
out = os.path.join(HERE, "..", "docs", "study27")
fig.savefig(out + ".svg"); fig.savefig(out + ".png", dpi=130)
