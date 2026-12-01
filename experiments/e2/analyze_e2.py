"""E2 calibration analysis.

Usage: python3 analyze_e2.py [results_dir]   (default: newest e2_calib_* here)

Works on both runs:
  e2_calib_<date>      4 KB pages, files c<N>_mem<m>_i0 / _i10
  e2_calib_thp_<date>  huge pages,  files c<N>_mem<m>_i0 / _iK, plus seq_mem<m>_i0 / _iK
For each config: loop-only counters = run(long) - run(-i 0); AOL = C/N_req;
P = stalls_l2_pending / cycles; slowdown S = time(node 1) / time(node 0) - 1.
Then fits 1/K = P/S = a + b/AOL with P and AOL from the local (node 0) run.
"""
import re
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted((HERE / "results").glob("e2_calib_*"))[-1]
LONG = "iK" if any(D.glob("*_iK_aol.txt")) else "i10"
CONFIGS = [f"c{n}" for n in (1, 2, 4, 8, 16)] + (["seq"] if any(D.glob("seq_*")) else [])


def counters(path):
    vals = {}
    for line in path.read_text().splitlines():
        m = re.match(r"\s*([\d,]+)\s+(\S+)", line)
        if m:
            vals[m.group(2)] = float(m.group(1).replace(",", ""))
    return vals


def times(path):
    return [float(l.split()[1]) for l in path.read_text().splitlines()
            if l.startswith(("pc_time_s", "bw_time_s"))]


rows = {}
for mem in (0, 1):
    for cfg in CONFIGS:
        loop = {}
        for grp in ("aol", "p"):
            hi = counters(D / f"{cfg}_mem{mem}_{LONG}_{grp}.txt")
            lo = counters(D / f"{cfg}_mem{mem}_i0_{grp}.txt")
            for k in hi:
                loop[(grp, k)] = hi[k] - lo[k]
        t = times(D / f"{cfg}_mem{mem}_{LONG}_aol.out") + times(D / f"{cfg}_mem{mem}_{LONG}_p.out")
        n_req = loop[("aol", "offcore_requests.demand_data_rd")]
        c_busy = loop[("aol", "offcore_requests_outstanding.cycles_with_demand_data_rd")]
        rows[(cfg, mem)] = dict(
            t=st.mean(t), t_sd=st.stdev(t),
            aol=c_busy / n_req,
            o_c=loop[("aol", "offcore_requests_outstanding.demand_data_rd")] / c_busy,  # O unreliable
            p=loop[("p", "cycle_activity.stalls_l2_pending")] / loop[("p", "cycles")],
            ipc=loop[("p", "instructions")] / loop[("p", "cycles")],
            n_req=n_req,
            ghz=loop[("aol", "cycles")] / (st.mean(t) * 1e9),
        )

print(f"data: {D.name}   (long run = {LONG})")
print(f"{'cfg':>4} {'mem':>3} {'t_loop[s]':>10} {'sd':>6} {'GHz':>5} {'reqs[M]':>8} {'AOL[cyc]':>9} {'O/C':>5} {'P':>5} {'IPC':>5}")
for mem in (0, 1):
    for cfg in CONFIGS:
        r = rows[(cfg, mem)]
        print(f"{cfg:>4} {mem:>3} {r['t']:>10.3f} {r['t_sd']:>6.3f} {r['ghz']:>5.2f} {r['n_req']/1e6:>8.0f} "
              f"{r['aol']:>9.1f} {r['o_c']:>5.2f} {r['p']:>5.2f} {r['ipc']:>5.2f}")

print("\nSlowdown (node 1 vs node 0) and local-run predictors")
print(f"{'cfg':>4} {'S':>6} {'P':>5} {'AOL':>6} {'P/S':>6}")
pts = []
for cfg in CONFIGS:
    l, r = rows[(cfg, 0)], rows[(cfg, 1)]
    s = r["t"] / l["t"] - 1
    pts.append((cfg, s, l["p"], l["aol"]))
    print(f"{cfg:>4} {s:>6.3f} {l['p']:>5.2f} {l['aol']:>6.1f} {l['p']/s:>6.2f}")


def linfit(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    a = my - b * mx
    ss_res = sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys))
    ss_tot = sum((y - my) ** 2 for y in ys)
    return a, b, (1 - ss_res / ss_tot) if ss_tot else float("nan")


def fit_and_report(sel, label):
    xs = [1 / aol for _, _, _, aol in sel]
    ys = [p / s for _, s, p, _ in sel]
    a, b, r2 = linfit(xs, ys)
    print(f"\nFit {label}: P/S = a + b/AOL  ->  a = {a:.3f}, b = {b:.2f}, R^2 = {r2:.3f}")
    for cfg, s, p, aol in sel:
        k = 1 / (a + b / aol)
        print(f"  {cfg:>4}: S measured {s:+.3f}, predicted K*P {k*p:+.3f}")


fit_and_report(pts, "on all configs")
if len(pts) > 5:
    fit_and_report([q for q in pts if q[0] != "seq"], "pointer chasing only")
