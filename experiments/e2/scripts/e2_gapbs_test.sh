#!/bin/bash
# E2 test set: GAPBS workloads, local (node 0) vs remote (node 1), 8 threads on socket 0.
# For each workload it runs -n 1 and -n N (N chosen so the kernel lasts ~9 s locally):
# kernel-only counters = run(-n N) - run(-n 1). Slowdown from GAPBS "Average Time".
# Two perf groups (AOL events, P events), 3 repetitions each.
# Run inside tmux, after setting the fixed machine settings (incl. THP=always).
# It changes no setting itself.
set -u
cd ~/hotness/src/gapbs || exit 1
G=benchmark/graphs
CPUS=0,2,4,6,8,10,12,14
AOL_EV=cycles,instructions,offcore_requests.demand_data_rd,offcore_requests_outstanding.demand_data_rd,offcore_requests_outstanding.cycles_with_demand_data_rd
P_EV=cycles,instructions,cycle_activity.stalls_l2_pending
OUT=~/hotness/results/e2_gapbs_$(date +%F_%H%M)
mkdir -p "$OUT"

{
  date; uname -r; uptime; who
  sort /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor | uniq -c
  echo "no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)"
  echo "numa_balancing=$(cat /proc/sys/kernel/numa_balancing)"
  echo "thp=$(cat /sys/kernel/mm/transparent_hugepage/enabled)"
  git log --oneline -1
} > "$OUT/context.txt"

# THP usage, sampled every 5 s during the whole run
( while sleep 5; do echo "$(date +%T) $(grep AnonHugePages /proc/meminfo)"; done ) > "$OUT/thp_samples.txt" &
SAMPLER=$!

# graph files in the page cache (read phase is subtracted anyway)
for f in $G/urand24.sg $G/urand24.wsg $G/kron24.sg $G/kron24.wsg; do cat "$f" > /dev/null; done

# workload: graph app N
LIST="urand24:bc:3 urand24:bfs:41 urand24:pr:3 urand24:cc:16 urand24:sssp:5 urand24:tc:2
      kron24:bc:5 kron24:bfs:61 kron24:pr:3 kron24:cc:41 kron24:sssp:7"

for w in $LIST; do
  IFS=: read -r g app n <<< "$w"
  f=$G/$g.sg; [ "$app" = sssp ] && f=$G/$g.wsg
  extra=""; [ "$app" = bc ] && extra="-i 1"
  for mem in 0 1; do
    for trials in 1 $n; do
      tag="${g}_${app}_mem${mem}_n${trials}"
      echo "$(date +%T) $tag"
      for grp in aol p; do
        ev=$AOL_EV; [ $grp = p ] && ev=$P_EV
        sudo perf stat -r 3 -e "$ev" -o "$OUT/${tag}_${grp}.txt" -- \
          env OMP_NUM_THREADS=8 numactl --physcpubind=$CPUS --membind=$mem ./$app -f "$f" $extra -n $trials \
          > "$OUT/${tag}_${grp}.out" 2>&1
      done
    done
  done
done

kill $SAMPLER
echo "FINITO: $OUT"
