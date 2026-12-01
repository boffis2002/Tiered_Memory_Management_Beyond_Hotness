"""Convert `perf script -F time,addr --ns` output into the addr.csv read by proc_obj_e.py.

Usage: python3 soar_pebs2csv.py <prof_dir>   (reads pebs_addr.txt, writes addr.csv there)
time: CLOCK_MONOTONIC in ns (same clock as data.raw.*); addr: data address as an integer.
Samples with a zero or kernel address are dropped.
"""
import sys
from pathlib import Path

d = Path(sys.argv[1])
rows, dropped = [], 0
for line in (d / "pebs_addr.txt").read_text().splitlines():
    parts = line.split()
    if len(parts) != 2:
        dropped += 1
        continue
    sec, ns = parts[0].rstrip(":").split(".")
    addr = int(parts[1], 16)
    if addr == 0 or addr >= 0xffff800000000000:
        dropped += 1
        continue
    rows.append((int(sec) * 1_000_000_000 + int(ns.ljust(9, "0")), addr))
rows.sort()
with open(d / "addr.csv", "w") as f:
    f.write("time,addr\n")
    f.writelines(f"{t},{a}\n" for t, a in rows)
print(f"addr.csv: {len(rows)} samples kept, {dropped} dropped")
