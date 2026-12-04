"""Study 31 chart: share of PROSE tasks right (every held-out example) and solved (fits the 3 training examples) by
CPU budget, for study 30's plain search and the new engine (etl), on all tasks and the two feature subsets; the
language model (amendment 1) as a line, its time being wall time without a limit.
python3 chart_study31.py -> docs/study31.png"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
B = [0.1, 0.3, 1.0, 3.0, 10.0]
SUBS = [("all", "all 327 tasks"), ("string only", "text only (128)"), ("date, time or number", "dates, times, numbers (199)")]
ARMS = [("etl", "new engine", "#1b4f9c", 2.0), ("plain", "study 30's search", "#7f7f7f", 1.3)]

if __name__ == "__main__":
    a = json.load(open(os.path.join(HERE, "..", "results", "analysis31.json")))
    plt.rcParams.update({"font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9, "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7.5,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.titlelocation": "left", "savefig.dpi": 400, "savefig.bbox": "tight"})
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.5), sharey=True, gridspec_kw={"wspace": 0.12})
    for k, (ax, (sub, title)) in enumerate(zip(axes, SUBS)):
        for arm, label, color, lw in ARMS:
            lv = a["levels"][sub][arm]
            ax.plot(B, [lv[f"right {b:g} s"] for b in B], color=color, lw=lw, marker="o", ms=3, label=f"{label}, right")
            ax.plot(B, [lv[f"solved {b:g} s"] for b in B], color=color, lw=lw, ls="--", marker="s", ms=3, label=f"{label}, fits training")
        if "llm" in a["levels"][sub]:
            ax.axhline(a["levels"][sub]["llm"]["right"], color="#b2182b", lw=1.6, ls=(0, (6, 3)),
                       label="language model, right (no time limit)")
        ax.set_xscale("log"); ax.set_xticks(B); ax.set_xticklabels(["0.1", "0.3", "1", "3", "10"]); ax.set_ylim(0, 100)
        ax.set_title(title); ax.set_xlabel("CPU seconds per task")
        ax.text(-0.2 if k == 0 else -0.06, 1.07, "abc"[k], transform=ax.transAxes, fontweight="bold", fontsize=10)
    axes[0].set_ylabel("tasks (%)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, handlelength=2.4, bbox_to_anchor=(0.5, -0.27))
    fig.savefig(os.path.join(HERE, "..", "docs", "study31.png"))
    print("saved")
