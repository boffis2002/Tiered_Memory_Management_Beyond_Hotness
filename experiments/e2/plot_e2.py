"""E2 figures (values from analyze_e2.py and analyze_gapbs.py outputs of 2026-11-26).

Usage: python3 plot_e2.py   -> figures/e2_calib.pdf, figures/e2_test.pdf
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parent / "figures"
OUT.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
BLUE, ORANGE, GREY = "#2b6cb0", "#dd6b20", "#718096"

# ---- calibration: slowdown vs number of chains, 4 KB vs 2 MB pages ----
chains = [1, 2, 4, 8, 16]
s_4k = [0.466, 0.433, 0.235, 0.174, 0.018]
s_thp = [0.529, 0.516, 0.483, 0.517, 0.505]
s_seq = 0.358

fig, ax = plt.subplots(figsize=(3.4, 2.4))
ax.plot(chains, s_4k, "o--", color=GREY, label="4 KB pages")
ax.plot(chains, s_thp, "o-", color=BLUE, label="2 MB pages (THP)")
ax.axhline(s_seq, color=ORANGE, lw=1, ls=":", label="sequential, 2 MB")
ax.set_xscale("log", base=2)
ax.set_xticks(chains, [str(c) for c in chains])
ax.set_xlabel("pointer-chasing chains (MLP)")
ax.set_ylabel("slowdown S (node 1 vs node 0)")
ax.set_ylim(0, 0.65)
ax.legend(frameon=False, fontsize=7.5, loc="lower left")
fig.tight_layout()
fig.savefig(OUT / "e2_calib.pdf")

# ---- test set: measured slowdown vs predictors ----
rows = [  # workload, S, P, K_paper*P
    ("kron bc", 0.588, 0.61, 0.392), ("kron bfs", 0.313, 0.40, 0.282),
    ("kron cc", 0.316, 0.38, 0.327), ("kron pr", 0.593, 0.76, 0.303),
    ("kron sssp", 0.545, 0.70, 0.397), ("urand bc", 0.762, 0.70, 0.498),
    ("urand bfs", 0.480, 0.58, 0.311), ("urand cc", 0.342, 0.68, 0.524),
    ("urand pr", 1.140, 0.85, 0.427), ("urand sssp", 0.750, 0.73, 0.483),
    ("urand tc", 0.293, 0.55, 0.528),
]
fig, axes = plt.subplots(1, 2, figsize=(6.8, 2.6), sharey=True)
for ax, col, name, r in ((axes[0], 2, "$P$ (local run)", 0.79),
                         (axes[1], 3, r"$K_{paper}(\mathrm{AOL})\cdot P$", 0.17)):
    for w in rows:
        c = ORANGE if w[0].startswith("urand") else BLUE
        ax.scatter(w[col], w[1], color=c, s=18)
        if w[0] in ("urand pr", "urand tc", "urand cc", "kron pr"):
            ax.annotate(w[0], (w[col], w[1]), fontsize=6.5, xytext=(3, 2), textcoords="offset points")
    xs, ys = [w[col] for w in rows], [w[1] for w in rows]
    m, q = np.polyfit(xs, ys, 1)
    xl = np.array([min(xs), max(xs)])
    ax.plot(xl, m * xl + q, color=GREY, lw=1, ls="--")
    ax.set_xlabel(name)
    ax.set_title(f"Pearson r = {r:.2f}", fontsize=9)
axes[0].set_ylabel("measured slowdown S")
axes[0].scatter([], [], color=BLUE, s=18, label="kron24")
axes[0].scatter([], [], color=ORANGE, s=18, label="urand24")
axes[0].plot([], [], color=GREY, lw=1, ls="--", label="linear fit")
axes[0].legend(frameon=False, fontsize=7.5, loc="upper left")
fig.tight_layout()
fig.savefig(OUT / "e2_test.pdf")
print("written:", *sorted(p.name for p in OUT.glob("e2_*.pdf")))
