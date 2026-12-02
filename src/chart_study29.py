"""Study 29 chart: share right by CPU budget on the three hard cells, for the plain search, the two learned
baselines, the scorer and alternation. python3 chart_study29.py -> docs/study29.png"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
DOCS = os.path.join(HERE, "..", "docs")
CELLS = [("il 6", "6-line integer lists"), ("st 6", "6-line strings"), ("bv 5", "5-line bit-vectors")]
BUDGETS = [0.1, 0.31, 1.0, 3.0]
# the scorer is focal; comparators muted, one hue each, no red-green pair
ARMS = [("gen", "scorer", "#1b4f9c", 2.2), ("t0", "per-task prior", "#c98a3a", 1.2), ("static", "fixed prior", "#8c6bb1", 1.2),
        ("alt", "alternation", "#6aa6a0", 1.2), ("plain", "plain", "#7f7f7f", 1.2)]


def make_figure():
    r = json.load(open(os.path.join(RES, "analysis29_test29.json")))["cells"]
    plt.rcParams.update({"font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9, "xtick.labelsize": 7, "ytick.labelsize": 7,
                         "legend.fontsize": 8, "axes.spines.top": False, "axes.spines.right": False, "xtick.direction": "out",
                         "ytick.direction": "out", "axes.titlelocation": "left", "savefig.dpi": 400, "savefig.bbox": "tight"})
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.6), sharey=True, gridspec_kw={"wspace": 0.12})
    for k, (ax, (cell, title)) in enumerate(zip(axes, CELLS)):
        for arm, label, color, lw in reversed(ARMS):
            ys = [r[cell][arm][f"{b:g} s"] for b in BUDGETS]
            ax.plot(BUDGETS, ys, color=color, lw=lw, marker="o", ms=3.2 if arm == "gen" else 2.6, zorder=3 if arm == "gen" else 2, label=label)
        ax.set_xscale("log")
        ax.set_xticks(BUDGETS)
        ax.set_xticklabels(["0.1", "0.3", "1", "3"])
        ax.set_xlim(0.085, 3.5)
        ax.set_ylim(-2, 50)
        ax.set_title(title)
        ax.set_xlabel("CPU seconds")
        ax.text(-0.12 if k else -0.22, 1.08, "abc"[k], transform=ax.transAxes, fontweight="bold", fontsize=10, va="bottom")
    axes[0].set_ylabel("tasks right (%)")
    h, lab = axes[0].get_legend_handles_labels()
    axes[0].legend(h[::-1], lab[::-1], loc="upper left", frameon=False, handlelength=1.6, borderaxespad=0.2)
    return fig


if __name__ == "__main__":
    fig = make_figure()
    fig.savefig(os.path.join(DOCS, "study29.png"))
    print("saved docs/study29.png")
