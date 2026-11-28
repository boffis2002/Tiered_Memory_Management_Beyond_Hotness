#!/bin/bash
# E2 calibration: pointer chasing with N independent chains, local (node 0) and remote (node 1).
# For each (node, N) it runs -i 0 (setup only) and -i 10 (setup + 10 passes):
# loop-only counters = run(-i 10) - run(-i 0).
# Two perf groups per run (AOL events, P events) to avoid multiplexing, 3 repetitions each.
# Run it inside tmux, after setting the fixed machine settings. It changes no setting itself.
set -u
cd ~/hotness/src/SoarAlto/src/microbenchmark/src || exit 1

AOL_EV=cycles,instructions,offcore_requests.demand_data_rd,offcore_requests_outstanding.demand_data_rd,offcore_requests_outstanding.cycles_with_demand_data_rd
P_EV=cycles,instructions,cycle_activity.stalls_l2_pending
OUT=~/hotness/results/e2_calib_$(date +%F_%H%M)
mkdir -p "$OUT"

{
  date; uname -r; uptime; who
  sort /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor | uniq -c
  echo "no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)"
  echo "numa_balancing=$(cat /proc/sys/kernel/numa_balancing)"
  git rev-parse HEAD; git diff --stat
} > "$OUT/context.txt"

for mem in 0 1; do
  for c in 1 2 4 8 16; do
    for it in 0 10; do
      ARGS="-R 0.0 -i $it -A 1024 -r $mem -C $c"
      tag="c${c}_mem${mem}_i${it}"
      echo "$(date +%T) $tag"
      sudo perf stat -r 3 -e "$AOL_EV" -o "$OUT/${tag}_aol.txt" -- numactl --cpunodebind=0 --membind=$mem ./bench $ARGS > "$OUT/${tag}_aol.out"
      sudo perf stat -r 3 -e "$P_EV"   -o "$OUT/${tag}_p.txt"   -- numactl --cpunodebind=0 --membind=$mem ./bench $ARGS > "$OUT/${tag}_p.out"
    done
  done
done

cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq > "$OUT/freq_end.txt"
echo "FINITO: $OUT"
