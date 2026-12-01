"""E2 test set analysis (GAPBS, local node 0 vs remote node 1).

Usage: python3 analyze_gapbs.py [gapbs_dir] [calib_dir]
  defaults: newest results/e2_gapbs_* and newest results/e2_calib_thp_*.

Per workload: kernel-only counters = run(-n N) - run(-n 1) (perf means of 3 reps);
AOL = C/N_req, P = stalls_l2_pending / cycles, from the local run.
Measured slowdown S = mean Trial Time(node 1) / mean Trial Time(node 0) - 1.
Predictors of S: P, K_paper(AOL)*P (a=0.87, b=24.67), K_ours(AOL)*P (fit on the
calibration), K_const*P (mean S/P of the calibration). Reports Pearson r and MAE.
"""
import re
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GD = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted((HERE / "results").glob("e2_gapbs_*"))[-1]
CD = Path(sys.argv[2]) if len(sys.argv) > 2 else sorted((HERE / "results").glob("e2_calib_thp_*"))[-1]
A_PAPER, B_PAPER = 0.87, 24.67


def counters(path):
    vals = {}
    for line in path.read_text().splitlines():
        m = re.match(r"\s*([\d,]+)\s+(\S+)", line)
        if m:
            vals[m.group(2)] = float(m.group(1).replace(",", ""))
    return vals


def metrics(hi, lo):
    """hi/lo: {grp: counters}. Returns AOL, P, IPC on hi - lo."""
    d = {g: {k: hi[g][k] - lo[g][k] for k in hi[g]} for g in hi}
    a, p = d["aol"], d["p"]
    return dict(
        aol=a["offcore_requests_outstanding.cycles_with_demand_data_rd"] / a["offcore_requests.demand_data_rd"],
        p=p["cycle_activity.stalls_l2_pending"] / p["cycles"],
        ipc=p["instructions"] / p["cycles"],
        mpki=1000 * a["offcore_requests.demand_data_rd"] / a["instructions"],
        # H2': stalls per offcore demand read (stalls from the P group, reads from the AOL group;
        # both are kernel-only differences over the same trials)
        spm=p["cycle_activity.stalls_l2_pending"] / a["offcore_requests.demand_data_rd"],
    )


def linfit(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b


def pearson(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return num / (sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys)) ** 0.5


# ---- calibration (huge pages): K_ours fit and K_const ----
def calib_time(path):
    return [float(l.split()[1]) for l in path.read_text().splitlines()
            if l.startswith(("pc_time_s", "bw_time_s"))]


cal = []
for cfg in [f"c{n}" for n in (1, 2, 4, 8, 16)] + ["seq"]:
    r = {}
    for mem in (0, 1):
        hi = {g: counters(CD / f"{cfg}_mem{mem}_iK_{g}.txt") for g in ("aol", "p")}
        lo = {g: counters(CD / f"{cfg}_mem{mem}_i0_{g}.txt") for g in ("aol", "p")}
        t = calib_time(CD / f"{cfg}_mem{mem}_iK_aol.out") + calib_time(CD / f"{cfg}_mem{mem}_iK_p.out")
        r[mem] = dict(metrics(hi, lo), t=st.mean(t))
    s = r[1]["t"] / r[0]["t"] - 1
    cal.append((s, r[0]["p"], r[0]["aol"]))
A_OURS, B_OURS = linfit([1 / aol for _, _, aol in cal], [p / s for s, p, _ in cal])
K_CONST = st.mean(s / p for s, p, _ in cal)


# ---- test set ----
def trial_times(path):
    return [float(l.split()[-1]) for l in path.read_text().splitlines() if l.startswith("Trial Time")]


tags = sorted({p.name.split("_mem")[0] for p in GD.glob("*_mem0_n1_aol.txt")})
rows = []
for tag in tags:
    n = max(int(p.name.split("_n")[1].split("_")[0]) for p in GD.glob(f"{tag}_mem0_n*_aol.txt"))
    r = {}
    for mem in (0, 1):
        hi = {g: counters(GD / f"{tag}_mem{mem}_n{n}_{g}.txt") for g in ("aol", "p")}
        lo = {g: counters(GD / f"{tag}_mem{mem}_n1_{g}.txt") for g in ("aol", "p")}
        t = trial_times(GD / f"{tag}_mem{mem}_n{n}_aol.out") + trial_times(GD / f"{tag}_mem{mem}_n{n}_p.out")
        r[mem] = dict(metrics(hi, lo), t=st.mean(t), t_sd=st.stdev(t))
    l = r[0]
    s = r[1]["t"] / l["t"] - 1
    rows.append(dict(tag=tag, n=n, s=s, p=l["p"], aol=l["aol"], ipc=l["ipc"], mpki=l["mpki"], spm=l["spm"],
                     t0=l["t"], t1=r[1]["t"], sd0=l["t_sd"],
                     k_paper=l["p"] / (A_PAPER + B_PAPER / l["aol"]),
                     k_ours=l["p"] / (A_OURS + B_OURS / l["aol"]),
                     k_const=K_CONST * l["p"]))

print(f"data: {GD.name}   calibration: {CD.name}")
print(f"K_ours: a = {A_OURS:.3f}, b = {B_OURS:.2f}   K_const = {K_CONST:.3f}\n")
print(f"{'workload':>13} {'N':>3} {'t0[s]':>7} {'sd':>6} {'t1[s]':>7} {'S':>6} {'P':>5} {'AOL':>6} "
      f"{'MPKI':>5} {'IPC':>5} {'Kpap*P':>7} {'Kour*P':>7} {'Kc*P':>6}")
for x in rows:
    print(f"{x['tag']:>13} {x['n']:>3} {x['t0']:>7.3f} {x['sd0']:>6.3f} {x['t1']:>7.3f} {x['s']:>6.3f} "
          f"{x['p']:>5.2f} {x['aol']:>6.1f} {x['mpki']:>5.1f} {x['ipc']:>5.2f} "
          f"{x['k_paper']:>7.3f} {x['k_ours']:>7.3f} {x['k_const']:>6.3f}")

S = [x["s"] for x in rows]
print(f"\n{'predictor':>10} {'Pearson r':>10} {'MAE':>7}")
for key, name in (("p", "P"), ("k_paper", "Kpaper*P"), ("k_ours", "Kours*P"), ("k_const", "Kconst*P")):
    pred = [x[key] for x in rows]
    mae = st.mean(abs(a - b) for a, b in zip(pred, S))
    print(f"{name:>10} {pearson(pred, S):>10.3f} {mae if key != 'p' else float('nan'):>7.3f}")

print("\nother single metrics (Pearson r with S only, no scale):")
for key, name in (("mpki", "MPKI (access rate)"), ("spm", "stalls per miss (H2')"), ("aol", "AOL")):
    print(f"  {name:>22} {pearson([x[key] for x in rows], S):>7.3f}")
print(f"  {'1/AOL':>22} {pearson([1 / x['aol'] for x in rows], S):>7.3f}")
