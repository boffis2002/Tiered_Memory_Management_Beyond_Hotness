"""SOAR figures from SOAR/soar_results.csv (written by analyze_soar.py).

Usage: python3 experiments/soar/analysis/plot_soar.py  -> figures/soar_gapbs.pdf, SOAR/figures/soar_twoarr.pdf
Palette: SOAR blue, first-touch orange, hotness magenta with hatching; no red/green pair
(validate_palette.js, all pairs: CVD Delta E >= 9.2, normal >= 20.5), references in gray.
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
OUT = HERE / "figures"
OUT.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "hatch.linewidth": 0.6})
BLUE, ORANGE, MAGENTA, GREY, INK = "#2b6cb0", "#dd6b20", "#b83280", "#718096", "#2d3748"

R = {}
for r in csv.DictReader(open(HERE / "soar_results.csv")):
    R[(r["workload"], r["cond"], r["run"])] = r


def get(wl, cond):
    hits = [v for (w, c, _), v in R.items() if w == wl and c == cond]
    return hits[-1] if hits else None   # kron24 bc soar10/ft10: the run after fix 5 (last)


# ---- GAPBS: recovered gap at 10% and 25% DRAM budget ----
WL = ["urand24 bc", "kron24 bc", "urand24 pr", "kron24 pr", "urand24 sssp"]
SER = [("soar", "SOAR", BLUE, None), ("hot", "hotness", MAGENTA, "////"), ("ft", "first-touch", ORANGE, None)]
fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.5), sharey=True, gridspec_kw={"width_ratios": [5, 2]})
for ax, budget, wls in ((axes[0], "10", WL), (axes[1], "25", ["urand24 bc", "kron24 bc"])):
    w = 0.26
    for i, (key, label, col, hatch) in enumerate(SER):
        for j, wl in enumerate(wls):
            r = get(wl, key + budget)
            if r is None:
                continue
            y = 100 * float(r["recovered"])
            x = j + (i - 1) * w
            ax.bar(x, max(y, 0.8), w - 0.03, color=col if hatch is None else "white", edgecolor=col,
                   hatch=hatch, lw=1 if hatch else 0, label=label if j == 0 or wl == "urand24 pr" else None)
            ax.text(x, max(y, 0) + 2, f"{y:.0f}", ha="center", va="bottom", fontsize=7, color=INK)
    ax.set_xticks(range(len(wls)), [x.replace(" ", "\n") for x in wls])
    ax.set_title(f"DRAM budget {budget}% of footprint", fontsize=9)
    ax.set_ylim(0, 108)
    ax.axhline(100, color=GREY, lw=0.6, ls=":")
axes[0].set_ylabel("recovered gap (%)\n0 = all slow, 100 = all fast")
h, l = axes[0].get_legend_handles_labels()
seen = dict(zip(l, h))
fig.legend(seen.values(), seen.keys(), frameon=False, fontsize=7.5, ncol=3, loc="lower center")
fig.tight_layout(rect=(0, 0.07, 1, 1))
fig.savefig(OUT / "soar_gapbs.pdf")

# ---- twoarr: time per round for the four placements ----
conds = [("ff", "both fast", GREY), ("afast", "A fast\n(hotness)", MAGENTA),
         ("bfast", "B fast\n(SOAR)", BLUE), ("ss", "both slow", GREY)]
fig, ax = plt.subplots(figsize=(3.4, 2.4))
for i, (c, label, col) in enumerate(conds):
    t = float(get("twoarr", c)["t"])
    hatch = "////" if c == "afast" else None
    ax.bar(i, t, 0.6, color=col if hatch is None else "white", edgecolor=col, hatch=hatch, lw=1 if hatch else 0)
    ax.text(i, t + 0.06, f"{t:.2f}", ha="center", va="bottom", fontsize=7.5, color=INK)
ax.set_xticks(range(4), [c[1] for c in conds], fontsize=7.5)
ax.set_ylabel("time per round (s)")
ax.set_ylim(0, 4.6)
fig.tight_layout()
fig.savefig(OUT / "soar_twoarr.pdf")
print("written:", *sorted(p.name for p in OUT.glob("*.pdf")))

# ---- E3: bc-urand24, slowdown vs DRAM budget (filled to capacity) ----
budgets = [10, 30, 50, 70, 90]
fig, ax = plt.subplots(figsize=(3.6, 2.5))
ts = float(get("E3 bc", "slow")["S"]) * 100
ax.axhline(ts, color=GREY, lw=0.8, ls=":")
ax.text(91, ts - 4, f"all slow +{ts:.0f}%", ha="right", va="top", fontsize=7, color=INK)
ax.axhline(0, color=GREY, lw=0.6)
for key, label, col, style, mk in (("ft", "first-touch", ORANGE, "-", "o"), ("hot", "hotness", MAGENTA, "--", "s"),
                                   ("soar", "SOAR", BLUE, "-", "o")):
    xs = [b for b in budgets if get("E3 bc", f"{key}{b}")]
    ys = [100 * float(get("E3 bc", f"{key}{b}")["S"]) for b in xs]
    ax.plot(xs, ys, style, color=col, lw=2, marker=mk, ms=4.5 if mk == "o" else 4, mfc=col if mk == "o" else "white",
            label=label)
ax.annotate("SOAR +18%", (10, 17.9), xytext=(16, 30), fontsize=7, color=INK,
            arrowprops=dict(arrowstyle="-", color=GREY, lw=0.6))
ax.set_xticks(budgets, [f"{b}%" for b in budgets])
ax.set_xlabel("DRAM budget (% of footprint)")
ax.set_ylabel("slowdown vs all fast (%)")
ax.set_ylim(-5, 85)
ax.legend(frameon=False, fontsize=7.5, loc="center left", bbox_to_anchor=(0.3, 0.45))
fig.tight_layout()
fig.savefig(OUT / "soar_e3.pdf")
print("written: soar_e3.pdf")
