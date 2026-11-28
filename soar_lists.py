"""Placement lists for one SOAR profile: which objects go to the fast tier for a DRAM budget.

Usage: python3 soar_lists.py [--fill] <prof_dir> [budget fractions, default 0.10 0.25]
Reads <prof_dir>/ana_paper/{obj_stat,obj_acc}.csv and <prof_dir>/raw/data.raw.*.
Objects = the call sites SOAR tracked (max_range = size of one live instance).
Footprint = sum of their sizes. For each budget and policy, objects are taken greedily in the
policy's order and kept if they still fit (object granularity, as SOAR's own placement):
  soar     score_per_range of SOAR (paper mode)
  hot      L3-miss samples per byte (hotness)
  ft       allocation order (first touch: whatever is allocated first gets the fast tier)
With --fill, the fast tier is filled to capacity instead: objects are taken in order while they
fit, and the first one that does not fit is split (SPLIT=site:bytes on node 0, rest on node 1),
as Soar's first-touch fallback and real first-touch do; everything after it goes to SLOW.
Prints a table and, per budget/policy, the FAST list (everything else goes to SLOW).
"""
import csv
import glob
import sys
from collections import Counter
from pathlib import Path

args = sys.argv[1:]
fill = "--fill" in args
args = [a for a in args if a != "--fill"]
d = Path(args[0])
budgets = [float(x) for x in args[1:]] or [0.10, 0.25]

stat = {r["obj_name"]: r for r in csv.DictReader(open(d / "ana_paper/obj_stat.csv"))}
size = {o: float(r["max_range"]) for o, r in stat.items()}
soar = {o: float(r["score_per_range"]) for o, r in stat.items()}
acc = Counter()
for r in csv.DictReader(open(d / "ana_paper/obj_acc.csv")):
    acc[r["obj"]] += float(r["acc"])
first = {}
for f in glob.glob(str(d / "raw/data.raw.*")):
    for line in open(f):
        p = line.split()
        if len(p) >= 6 and p[-1] == "1":
            site, t = p[-5].strip("[]"), int(p[-4])
            if site in stat:
                first[site] = min(t, first.get(site, t))

objs = list(stat)
order = {
    "soar": sorted(objs, key=lambda o: -soar[o]),
    "hot": sorted(objs, key=lambda o: -acc[o] / size[o]),
    "ft": sorted(objs, key=lambda o: first.get(o, float("inf"))),
}
foot = sum(size.values())
tot = sum(acc.values()) or 1
print(f"{d.name}: {len(objs)} objects, footprint {foot / 2**20:.0f} MB")
print(f"{'site':10s} {'MB':>6s} {'miss%':>6s} {'soar#':>5s} {'hot#':>4s} {'ft#':>3s}")
for o in order["soar"]:
    print(f"{o:10s} {size[o] / 2**20:6.0f} {100 * acc[o] / tot:6.1f} "
          f"{order['soar'].index(o) + 1:5d} {order['hot'].index(o) + 1:4d} {order['ft'].index(o) + 1:3d}")
for b in budgets:
    for pol, seq in order.items():
        fast, used, split = [], 0.0, ""
        for o in seq:
            if used + size[o] <= b * foot:
                fast.append(o)
                used += size[o]
            elif fill:
                rest = int(b * foot - used) // (2 << 20) * (2 << 20)   # 2 MB granularity
                if rest > 0:
                    split = f"{o}:{rest}"
                    used += rest
                break
        print(f"LIST {round(b * 100)} {pol} {used / 2**20:.0f}MB FAST={','.join(fast)} SPLIT={split}")
