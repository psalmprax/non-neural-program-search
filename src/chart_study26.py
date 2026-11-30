"""The chart of study 26 (docs/study26.svg): share right against CPU seconds, for the four arms, on the 6-line and the
5-line tasks. Reads results/summary_study26.json."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(HERE, "..", "results", "summary_study26.json")))["cells"]
ARMS = [("val", "value scorer", "#257de0"), ("guide+val", "guide + value scorer", "#00b894"), ("guide", "guide", "#f2a600"), ("plain", "plain (no learning)", "#f47230")]
XS, KEYS = [0.05, 0.1, 0.31, 1.0, 3.0], ["cpu 0.05", "cpu 0.1", "cpu 0.31", "cpu 1", "cpu 3"]
fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2))
for ax, (cell, title, top) in zip(axes, [("bench 6", "150 tasks that need six lines", 40), ("bench 5", "150 tasks that need five lines", 80)]):
    for arm, name, col in ARMS:
        ys = [S[cell][arm][k]["right"] for k in KEYS]
        ax.plot(XS, ys, color=col, lw=2, marker="o", ms=8, mec="white", mew=2, label=name, zorder=3)
        if cell == "bench 6":                         # on 5-line tasks the four end within 4 points of each other
            ax.annotate(f"{ys[-1]:.0f}%", (XS[-1], ys[-1]), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9, color="#191919")
    ax.set_xscale("log"); ax.set_xticks(XS); ax.set_xticklabels(["0.05", "0.1", "0.31", "1", "3"]); ax.minorticks_off()
    ax.set_xlim(0.035, 6.5); ax.set_ylim(0, top)
    ax.set_title(title, fontsize=11, color="#191919", loc="left")
    if cell == "bench 5":
        ax.text(0.98, 0.04, "at 3 s all four lie between 64% and 68%", transform=ax.transAxes, ha="right", fontsize=8, color="#666666")
    ax.set_xlabel("CPU seconds per task (guide included)", color="#666666", fontsize=9)
    ax.grid(axis="y", color="#e5e5e5", lw=0.8); ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color("#999999")
    ax.tick_params(colors="#666666", labelsize=9)
axes[0].set_ylabel("share right on 20 fresh inputs (%)", color="#666666", fontsize=10)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=4, frameon=False, fontsize=9)
fig.suptitle("Study 26: the same search in C, with learned guidance and without (5 examples per task)", x=0.01, ha="left", fontsize=12, color="#191919")
fig.tight_layout(rect=(0, 0.08, 1, 0.95))
out = os.path.join(HERE, "..", "docs", "study26")
fig.savefig(out + ".svg"); fig.savefig(out + ".png", dpi=130)
