#!/bin/bash
# E2 calibration with huge pages (-H): pointer chasing with N chains, plus sequential.
# For each config it runs -i 0 (setup only) and -i K (setup + K passes):
# loop-only counters = run(-i K) - run(-i 0). K grows with N so the loop lasts ~8 s.
# Two perf groups per run (AOL events, P events), 3 repetitions each.
# Run it inside tmux, after setting the fixed machine settings. It changes no setting itself.
set -u
cd ~/hotness/src/SoarAlto/src/microbenchmark/src || exit 1

AOL_EV=cycles,instructions,offcore_requests.demand_data_rd,offcore_requests_outstanding.demand_data_rd,offcore_requests_outstanding.cycles_with_demand_data_rd
P_EV=cycles,instructions,cycle_activity.stalls_l2_pending
OUT=~/hotness/results/e2_calib_thp_$(date +%F_%H%M)
mkdir -p "$OUT"

{
  date; uname -r; uptime; who
  sort /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor | uniq -c
  echo "no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)"
  echo "numa_balancing=$(cat /proc/sys/kernel/numa_balancing)"
  echo "thp=$(cat /sys/kernel/mm/transparent_hugepage/enabled)"
  git log --oneline -1; git diff --stat
} > "$OUT/context.txt"

run() {  # $1 = tag, $2 = node, rest = bench args
  local tag=$1 mem=$2; shift 2
  echo "$(date +%T) $tag"
  sudo perf stat -r 3 -e "$AOL_EV" -o "$OUT/${tag}_aol.txt" -- numactl --cpunodebind=0 --membind=$mem ./bench "$@" > "$OUT/${tag}_aol.out" 2>&1
  sudo perf stat -r 3 -e "$P_EV"   -o "$OUT/${tag}_p.txt"   -- numactl --cpunodebind=0 --membind=$mem ./bench "$@" > "$OUT/${tag}_p.out" 2>&1
}

for mem in 0 1; do
  for c in 1 2 4 8 16; do
    k=$((5 * c))
    run "c${c}_mem${mem}_i0"    $mem -H -R 0.0 -i 0    -A 1024 -r $mem -C $c
    run "c${c}_mem${mem}_iK"    $mem -H -R 0.0 -i $k   -A 1024 -r $mem -C $c
  done
  run "seq_mem${mem}_i0"        $mem -H -R 1.0 -i 0    -B 1024 -b $mem
  run "seq_mem${mem}_iK"        $mem -H -R 1.0 -i 4    -B 1024 -b $mem
done

echo "FINITO: $OUT"
