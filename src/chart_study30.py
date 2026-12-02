"""Study 30 chart: share of tasks solved (fits the training examples) and right (also gives the test examples'
outputs) by CPU budget, on BUSTLE's 38 tasks and SyGuS's 89, for the plain search and the scorer.
python3 chart_study30.py -> docs/study30.png"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
DOCS = os.path.join(HERE, "..", "docs")
SETS = [("bustle", "BUSTLE's 38 tasks"), ("sygus", "SyGuS's 89 tasks (solved; right is identical)")]
BUDGETS = [0.1, 0.31, 1.0, 3.0, 10.0, 30.0]
ARMS = [("scored", "scorer (mean of 3 runs)", "#1b4f9c", 2.0), ("plain", "plain search", "#7f7f7f", 1.3)]


def make_figure():
    r = json.load(open(os.path.join(RES, "analysis30_test.json")))["sets"]
    plt.rcParams.update({"font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9, "xtick.labelsize": 7, "ytick.labelsize": 7,
                         "legend.fontsize": 7.5, "axes.spines.top": False, "axes.spines.right": False, "xtick.direction": "out",
                         "ytick.direction": "out", "axes.titlelocation": "left", "savefig.dpi": 400, "savefig.bbox": "tight"})
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True, gridspec_kw={"wspace": 0.1})
    for k, (ax, (s, title)) in enumerate(zip(axes, SETS)):
        for arm, label, color, lw in ARMS:
            for what, ls, mk in (("solved", "-", "o"), ("right", "--", "s"))[: 2 if s == "bustle" else 1]:
                ys = [r[s][f"{arm} {what}"][f"{b:g} s"] for b in BUDGETS]
                ax.plot(BUDGETS, ys, color=color, lw=lw, ls=ls, marker=mk, ms=3, label=f"{label}, {what}")
        ax.set_xscale("log")
        ax.set_xticks(BUDGETS)
        ax.set_xticklabels(["0.1", "0.3", "1", "3", "10", "30"])
        ax.set_xlim(0.085, 36)
        ax.set_ylim(-2, 102)
        ax.set_title(title)
        ax.set_xlabel("CPU seconds per task")
        ax.text(-0.17 if k == 0 else -0.06, 1.06, "ab"[k], transform=ax.transAxes, fontweight="bold", fontsize=10, va="bottom")
    axes[0].set_ylabel("tasks (%)")
    axes[0].legend(loc="lower right", frameon=False, handlelength=2.4, borderaxespad=0.2)
    return fig


if __name__ == "__main__":
    fig = make_figure()
    fig.savefig(os.path.join(DOCS, "study30.png"))
    print("saved docs/study30.png")
