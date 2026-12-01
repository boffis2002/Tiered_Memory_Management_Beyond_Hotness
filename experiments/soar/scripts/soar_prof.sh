#!/bin/bash
# SOAR profiling of bc on urand24, all data on node 0 (stock kernel, Haswell port).
# Replaces the authors' run/prof.sh WITHOUT check_cxl_conf (which changes the whole machine).
#   allocations: prof/ldlib.so (LD_PRELOAD) -> raw/data.raw.<tid>, CLOCK_MONOTONIC ns
#   accesses:    perf record PEBS L3-miss loads with data address, same clock
#   counters:    perf stat every 200 ms (P and AOL per interval)
# Run inside tmux. It changes no system setting. Needs the build of prof/ldlib.so.
set -u
sudo -v || exit 1   # cache the password now: the perf commands below run in the background
SOAR=~/hotness/src/SoarAlto/src/soar
cd ~/hotness/src/gapbs || exit 1
G=benchmark/graphs/urand24.sg
CPUS=0,2,4,6,8,10,12,14
EV=cycles,cycle_activity.stalls_l2_pending,offcore_requests.demand_data_rd,offcore_requests_outstanding.cycles_with_demand_data_rd
OUT=~/hotness/results/soar_prof_bc_urand24_$(date +%F_%H%M)
mkdir -p "$OUT/raw"

{
  date; uname -r; uptime; who
  sort /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor | uniq -c
  echo "no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)"
  echo "numa_balancing=$(cat /proc/sys/kernel/numa_balancing)"
  echo "thp=$(cat /sys/kernel/mm/transparent_hugepage/enabled)"
  echo "nmi_watchdog=$(cat /proc/sys/kernel/nmi_watchdog)"
  file ./bc
  git -C "$SOAR" log --oneline -1; git -C "$SOAR" status --short .
} > "$OUT/context.txt"

cat "$G" > /dev/null   # graph in the page cache

# LD_PRELOAD is set by env AFTER numactl: preloading ldlib.so into numactl itself
# crashes it (stack overflow in ld.so, seen on 2026-11-27).
numactl --physcpubind=$CPUS --membind=0 \
  env SOAR_OUT="$OUT/raw" LD_PRELOAD="$SOAR/prof/ldlib.so" OMP_NUM_THREADS=8 \
  ./bc -f "$G" -i 4 -n 1 > "$OUT/log" 2>&1 &
APP=$!   # numactl and env exec into bc: same pid
sleep 1
sudo perf record -d -k CLOCK_MONOTONIC -e mem_load_uops_retired.l3_miss:P -c 3001 \
  -p $APP -o "$OUT/pebs.data" 2> "$OUT/perf_record.err" &
sudo perf stat -e "$EV" -I 200 -p $APP -o "$OUT/perf.data" &
wait $APP; echo "bc exit code $?"
wait
sudo perf script -i "$OUT/pebs.data" -F time,addr --ns > "$OUT/pebs_addr.txt"
sudo chown -R "$USER": "$OUT"

echo "--- check"
cat "$OUT/log"
ls -la "$OUT" "$OUT/raw"
echo "PEBS samples: $(wc -l < "$OUT/pebs_addr.txt")"; head -3 "$OUT/pebs_addr.txt"
echo "intervals: $(grep -c cycles "$OUT/perf.data")"; grep -m4 -E "cycles|stalls|offcore" "$OUT/perf.data"
echo "big allocations (>= 4 KB) by call site:"
cat "$OUT"/raw/data.raw.* | awk '$NF != 2 && $4 >= 4096 {print $2}' | sort | uniq -c | sort -rn | head -15
echo "FINITO: $OUT"
