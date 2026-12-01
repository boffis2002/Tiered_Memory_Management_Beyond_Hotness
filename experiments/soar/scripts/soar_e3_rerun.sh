#!/bin/bash
# E3 sweep again, after interceptor fix 7 (the split objects of 2026-11-28_1355 were all on node 0).
# 1. check: twoarr with A split 512 MB fast / 512 MB slow and B fast; the sweep starts only if
#    node 1 really holds the slow half (>= 400 MB), otherwise it stops.
# 2. the sweep (soar_place_e3.conf), unchanged.
# Run with the fixed settings (via run_fixed.sh).
set -u
I=~/hotness/src/SoarAlto/src/soar/interc/ldlib.so
cd ~/hotness/src/twoarr || exit 1
numactl --physcpubind=0 env LD_PRELOAD=$I SOAR_SPLIT=0x401111:536870912 SOAR_FAST=0x40111e \
  ./twoarr 3 80 20 > /tmp/split_check.out 2>&1 &
P=$!
sleep 6
numastat -p $P | grep -E "Node|Total"
awk '/^[0-9a-f]+-/ {r=$1} /AnonHugePages/ && $2 > 0 {print "  huge pages:", r, $2, "kB"}' /proc/$P/smaps
N1=$(numastat -p $P | awk '/^Total/ {printf "%d", $3}')
wait $P
head -3 /tmp/split_check.out
if [ "${N1:-0}" -lt 400 ]; then
  echo "SPLIT CHECK FAILED: node 1 has ${N1:-0} MB, expected ~512. Sweep not started."
  exit 1
fi
echo "SPLIT CHECK OK: node 1 has $N1 MB"
CONF=~/hotness/soar_place_e3.conf bash ~/hotness/soar_place_multi.sh
