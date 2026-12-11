"""Poster figures: same data as the report figures, drawn at poster scale (larger text).

Usage: python3 poster/make_figures.py  -> poster/figures/p_*.pdf
Data: experiments/e1/e1.log (E1), the rows of experiments/e2/plot_e2.py (E2, read with ast),
experiments/soar/analysis/soar_results.csv (SOAR).
Colors: SOAR blue, first-touch orange, hotness magenta + hatching, references gray.
No red/green pair (validate_palette.js, all pairs pass for CVD and normal vision).
Sizes: each figure is about half its printed width, so 12-13 pt text prints at about 25 pt.
"""
import ast
import csv
import statistics as st
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "poster/figures"
EXP = ROOT / "experiments"
OUT.mkdir(exist_ok=True)
BLUE, ORANGE, MAGENTA, GREY, INK = "#2b6cb0", "#dd6b20", "#b83280", "#718096", "#2d3748"
plt.rcParams.update({"font.size": 13, "axes.titlesize": 13, "axes.labelsize": 13, "xtick.labelsize": 12,
                     "ytick.labelsize": 12, "legend.fontsize": 12, "axes.spines.top": False,
                     "axes.spines.right": False, "hatch.linewidth": 1.0, "axes.edgecolor": GREY,
                     "xtick.color": INK, "ytick.color": INK, "axes.labelcolor": INK})


def bar_labels(ax, xs, ys, fmt, dy):
    for x, y in zip(xs, ys):
        ax.text(x, max(y, 0) + dy, fmt(y), ha="center", va="bottom", color=INK, fontsize=12)


# ---- E1: total time of the paper's benchmark (mean of 10 runs) ----
data = defaultdict(list)
for line in (EXP / "e1/e1.log").read_text().splitlines():
    cfg, _rep, metric, value = line.split()
    data[(cfg, metric)].append(float(value))
base = st.mean(data[("all_dram", "total_time_s")])
cfgs = [("all_slow", "both\nslow", GREY, None), ("hot_on_dram", "hot in\nDRAM", MAGENTA, "//"),
        ("cold_on_dram", "cold in\nDRAM", BLUE, None)]
fig, ax = plt.subplots(figsize=(4.6, 2.7))
ys = [100 * (st.mean(data[(c, "total_time_s")]) / base - 1) for c, *_ in cfgs]
for i, ((c, lab, col, h), y) in enumerate(zip(cfgs, ys)):
    ax.bar(i, y, 0.6, color="white" if h else col, edgecolor=col, hatch=h, lw=1.5 if h else 0)
bar_labels(ax, range(3), ys, lambda v: f"+{v:.1f}%", 1)
ax.set_xticks(range(3), [c[1] for c in cfgs])
ax.set_ylabel("slowdown vs all in DRAM")
ax.set_ylim(0, 58)
fig.tight_layout()
fig.savefig(OUT / "p_e1.pdf")

# ---- twoarr: time per round ----
R = {}
for r in csv.DictReader(open(EXP / "soar/analysis/soar_results.csv")):
    R[(r["workload"], r["cond"])] = r          # later runs overwrite earlier ones (kron24 bc: after fix 5)
conds = [("ff", "both\nfast", GREY, None), ("afast", "A fast\n(hotness)", MAGENTA, "//"),
         ("bfast", "B fast\n(SOAR)", BLUE, None), ("ss", "both\nslow", GREY, None)]
fig, ax = plt.subplots(figsize=(4.6, 2.7))
ys = [float(R[("twoarr", c)]["t"]) for c, *_ in conds]
for i, ((c, lab, col, h), y) in enumerate(zip(conds, ys)):
    ax.bar(i, y, 0.6, color="white" if h else col, edgecolor=col, hatch=h, lw=1.5 if h else 0)
bar_labels(ax, range(4), ys, lambda v: f"{v:.2f}", 0.05)
ax.set_xticks(range(4), [c[1] for c in conds], fontsize=11)
ax.set_ylabel("time per round (s)")
ax.set_ylim(0, 4.7)
fig.tight_layout()
fig.savefig(OUT / "p_twoarr.pdf")

# ---- E2: measured slowdown vs P and vs the paper's K(AOL)*P ----
tree = ast.parse((EXP / "e2/plot_e2.py").read_text())
rows = next(ast.literal_eval(n.value) for n in tree.body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "rows")
fig, axes = plt.subplots(1, 2, figsize=(4.4, 3.6), sharey=True)
for ax, col, name, r in ((axes[0], 2, "$P$ (stall fraction)", 0.79),
                         (axes[1], 3, r"paper: $K(\mathrm{AOL})\cdot P$", 0.17)):
    for w in rows:
        kron = w[0].startswith("kron")
        ax.scatter(w[col], w[1], s=45, color=BLUE if kron else ORANGE, marker="o" if kron else "s",
                   edgecolor="white", lw=0.8)
    xs, ys = [w[col] for w in rows], [w[1] for w in rows]
    slope, icpt = st.linear_regression(xs, ys)  # least-squares line
    ylim = ax.get_ylim()  # keep the axis of the points alone
    ax.plot([min(xs), max(xs)], [slope * min(xs) + icpt, slope * max(xs) + icpt],
            color=GREY, lw=1.5, ls="--", zorder=0)
    ax.set_ylim(ylim)
    ax.set_xlabel(name)
    ax.set_title(f"r = {r:.2f}", color=INK)
axes[0].set_ylabel("measured slowdown")
axes[0].scatter([], [], s=45, color=BLUE, marker="o", label="kron24")
axes[0].scatter([], [], s=45, color=ORANGE, marker="s", label="urand24")
axes[0].legend(frameon=False, loc="upper left", handletextpad=0.1)
fig.tight_layout()
fig.savefig(OUT / "p_e2.pdf")
fig.savefig(OUT / "p_e2.png", dpi=2000 / 4.4)  # same pixels as the image in the pptx

# ---- SOAR vs first-touch at 10% DRAM: recovered gap ----
wls = [("urand24 bc", "bc\nurand"), ("kron24 bc", "bc\nkron"), ("urand24 pr", "pr\nurand"),
       ("kron24 pr", "pr\nkron")]
fig, ax = plt.subplots(figsize=(5.0, 3.1))
w = 0.38
for j, (wl, _) in enumerate(wls):
    for k, (pol, col) in enumerate((("soar10", BLUE), ("ft10", ORANGE))):
        y = 100 * float(R[(wl, pol)]["recovered"])
        x = j + (k - 0.5) * w
        ax.bar(x, max(y, 1), w - 0.04, color=col)
        ax.text(x, max(y, 0) + 2, f"{y:.0f}", ha="center", va="bottom", color=INK, fontsize=12)
ax.set_xticks(range(len(wls)), [b for _, b in wls])
ax.set_ylabel("gap recovered (%)")
ax.set_ylim(0, 112)
ax.legend(handles=[Patch(color=BLUE, label="SOAR"), Patch(color=ORANGE, label="first-touch (NoTier)")],
          frameon=False, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.12))
fig.tight_layout()
fig.savefig(OUT / "p_soar10.pdf")

# ---- E3 sweep: bc-urand slowdown vs DRAM budget ----
budgets = [10, 30, 50, 70, 90]
fig, ax = plt.subplots(figsize=(5.0, 3.3))
s_slow = 100 * float(R[("E3 bc", "slow")]["S"])
ax.axhline(s_slow, color=GREY, lw=1, ls=":")
ax.text(90, s_slow + 2, f"all slow +{s_slow:.0f}%", ha="right", va="bottom", fontsize=12, color=INK)
for key, label, col, ls, mk in (("ft", "first-touch", ORANGE, "-", "o"), ("hot", "hotness", MAGENTA, "--", "s"),
                                ("soar", "SOAR", BLUE, "-", "o")):
    xs = [b for b in budgets if (("E3 bc", f"{key}{b}") in R)]
    ys = [100 * float(R[("E3 bc", f"{key}{b}")]["S"]) for b in xs]
    ax.plot(xs, ys, ls, color=col, lw=2.5, marker=mk, ms=7, mfc=col if mk == "o" else "white", label=label)
ax.annotate("SOAR +18%\nat 10% DRAM", (10, 17.9), xytext=(13, 42), fontsize=12, color=INK,
            arrowprops=dict(arrowstyle="-", color=GREY, lw=1))
ax.set_xticks(budgets, [f"{b}%" for b in budgets])
ax.set_xlabel("DRAM budget (% of the data)")
ax.set_ylabel("slowdown vs all in DRAM (%)")
ax.set_ylim(-5, 92)
ax.legend(frameon=False, loc="center left", bbox_to_anchor=(0.37, 0.42))
fig.tight_layout()
fig.savefig(OUT / "p_e3.pdf")
# ---- E2 calibration: slowdown vs MLP (number of pointer-chasing chains) ----
vals = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("chains", "s_thp", "s_4k")}
fig, ax = plt.subplots(figsize=(4.6, 2.7))
ax.plot(vals["chains"], [100 * v for v in vals["s_thp"]], "-o", color=BLUE, lw=2.5, ms=7, label="2 MB pages")
ax.plot(vals["chains"], [100 * v for v in vals["s_4k"]], "--s", color=GREY, lw=2, ms=6, mfc="white",
        label="4 KB pages (page walks)")
ax.set_xscale("log", base=2)
ax.set_xticks(vals["chains"], [str(c) for c in vals["chains"]])
ax.set_xlabel("independent pointer-chasing chains (MLP)")
ax.set_ylabel("slowdown (%)")
ax.set_ylim(0, 65)
ax.legend(frameon=False, loc="lower left")
fig.tight_layout()
fig.savefig(OUT / "p_e2calib.pdf")
print("written:", *sorted(p.name for p in OUT.glob("p_*.pdf")))
