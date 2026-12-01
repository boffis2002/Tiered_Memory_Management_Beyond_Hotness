"""SOAR placement results (2026-11-27): mean trial time, slowdown and recovered gap per condition.

Usage: python3 experiments/soar/analysis/analyze_soar.py  -> table on stdout and soar_results.csv here
Every condition is compared with the fast/slow runs of the SAME run directory (same session):
  S = t / t_fast - 1,   recovered gap = (t_slow - t) / (t_slow - t_fast)
sd = standard deviation of the per-rep means (3 reps), divided by t_fast for S.
Sources (in experiments/soar/results):
  soar_place_bc_urand24_2026-11-27_1525   urand24 bc: fast slow ic_fast soar10 soar25 notier
  soar_place_multi_2026-11-27_1705        urand24 pr, kron24 pr, kron24 bc (soar25 ft25), urand24 bc (ft10 ft25)
  soar_place_multi_2026-11-27_1726        after interceptor fix 5: kron24 bc (soar10 ft10), urand24 sssp
                                          (kron24 bc ft10 of 1705 lost a rep to the race fixed by fix 5)
  soar_place_twoarr_2026-11-27_1638       twoarr: ff ss afast bfast (rounds 2-5 of each run)
  soar_place_multi_2026-11-28_1429        E3 sweep, bc-urand24, DRAM 10-90% filled to capacity
                                          (split objects, interceptor fixes 6-7)
"""
import csv
import re
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results"


def reps(files, skip_first_round=False):
    """Per-rep mean of the 'Trial Time' values (one file per rep)."""
    out = []
    for f in sorted(files):
        t = [float(x) for x in re.findall(r"Trial Time:\s+([\d.]+)", f.read_text())]
        if skip_first_round:
            t = t[1:]
        if t:
            out.append(st.mean(t))
    return out


GROUPS = [  # (run dir, file prefix, workload label, conditions; first two are fast and slow)
    ("soar_place_bc_urand24_2026-11-27_1525", "", "urand24 bc",
     ["fast", "slow", "ic_fast", "soar10", "soar25", "notier"]),
    ("soar_place_multi_2026-11-27_1705", "urand24_bc_", "urand24 bc", ["fast", "slow", "ft10", "ft25"]),
    ("soar_place_multi_2026-11-27_1705", "urand24_pr_", "urand24 pr",
     ["fast", "slow", "soar10", "hot10", "ft10", "soar25"]),
    ("soar_place_multi_2026-11-27_1705", "kron24_pr_", "kron24 pr", ["fast", "slow", "soar10", "ft10", "soar25"]),
    ("soar_place_multi_2026-11-27_1705", "kron24_bc_", "kron24 bc", ["fast", "slow", "soar25", "ft25"]),
    ("soar_place_multi_2026-11-27_1726", "kron24_bc_", "kron24 bc", ["fast", "slow", "soar10", "ft10"]),
    ("soar_place_multi_2026-11-27_1726", "urand24_sssp_", "urand24 sssp", ["fast", "slow", "soar10"]),
    ("soar_place_twoarr_2026-11-27_1638", "", "twoarr", ["ff", "ss", "afast", "bfast"]),
    ("soar_place_multi_2026-11-28_1429", "urand24_bc_", "E3 bc",
     ["fast", "slow"] + [f"{p}{b}" for b in (10, 30, 50, 70, 90) for p in ("soar", "hot", "ft")
                         if (p, b) != ("hot", 10)]),
]

rows = []
for run, pre, wl, conds in GROUPS:
    d = RESULTS / run
    data = {c: reps(d.glob(f"{pre}{c}_r*.out"), skip_first_round=(wl == "twoarr")) for c in conds}
    tf, ts = st.mean(data[conds[0]]), st.mean(data[conds[1]])
    for c in conds:
        v = data[c]
        t = st.mean(v)
        rows.append(dict(workload=wl, cond=c, run=run[-15:], reps=len(v), t=round(t, 3),
                         S=round(t / tf - 1, 3), S_sd=round(st.stdev(v) / tf, 3) if len(v) > 1 else 0,
                         recovered=round((ts - t) / (ts - tf), 3)))

print(f"{'workload':13s} {'cond':8s} {'run':>15s} reps {'t[s]':>6s} {'S':>7s} {'sd':>6s} {'recov':>6s}")
for r in rows:
    print(f"{r['workload']:13s} {r['cond']:8s} {r['run']:>15s} {r['reps']:4d} {r['t']:6.3f} "
          f"{r['S']:+7.3f} {r['S_sd']:6.3f} {r['recovered']:6.1%}")
with open(HERE / "soar_results.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
