#!/bin/bash
# SOAR placement on bc/urand24, static object placement with interc/ldlib.so (no DRAM cap needed).
# Objects (call sites in this bc binary, from the profiling of 2026-11-27 and addr2line):
#   0x40649e depths 64M   0x407312 path_counts 128M   0x407721 deltas 64M   0x407350 succ 64M
#   0x40dfcb CSR index 128M   0x40df60 CSR neighbors 2.1G   0x40df2a offsets (temporary) 128M
#   0x40739e queue 64M   0x4072b3 scores 64M   0x4060ec QueueBuffer 64K/thread
# Conditions (fast tier = node 0, slow tier = node 1; threads always on socket 0):
#   fast       all data on node 0 (numactl --membind=0), no interceptor
#   slow       all data on node 1 (numactl --membind=1), no interceptor
#   ic_fast    interceptor, every object on node 0           -> interceptor overhead vs fast
#   soar10     SOAR ranking, DRAM budget 10% of the footprint (~260 MB)
#   soar25     SOAR ranking, DRAM budget 25% (~650 MB): everything except neighbors and offsets
#   notier     first-touch order approximated per object: only the first allocation (offsets) fits
# Hotness per byte picks the same objects as SOAR at both budgets, so it is not run separately.
# Run inside tmux with the fixed settings. It changes no setting itself.
set -u
SOAR=~/hotness/src/SoarAlto/src/soar
cd ~/hotness/src/gapbs || exit 1
G=benchmark/graphs/urand24.sg
CPUS=0,2,4,6,8,10,12,14
REPS=3
OUT=~/hotness/results/soar_place_bc_urand24_$(date +%F_%H%M)
mkdir -p "$OUT"

ALL="0x40649e,0x407312,0x407721,0x407350,0x40dfcb,0x40df60,0x40df2a,0x40739e,0x4072b3,0x4060ec"
declare -A FAST SLOW
FAST[ic_fast]=$ALL;                                                     SLOW[ic_fast]=""
FAST[soar10]="0x40649e,0x407312,0x407721,0x4060ec"
SLOW[soar10]="0x407350,0x40dfcb,0x40df60,0x40df2a,0x40739e,0x4072b3"
FAST[soar25]="0x40649e,0x407312,0x407721,0x407350,0x40dfcb,0x4060ec,0x40739e,0x4072b3"
SLOW[soar25]="0x40df60,0x40df2a"
FAST[notier]="0x40df2a"
SLOW[notier]="0x40649e,0x407312,0x407721,0x407350,0x40dfcb,0x40df60,0x40739e,0x4072b3,0x4060ec"

{
  date; uname -r; uptime; who
  sort /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor | uniq -c
  echo "no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)"
  echo "numa_balancing=$(cat /proc/sys/kernel/numa_balancing)"
  echo "thp=$(cat /sys/kernel/mm/transparent_hugepage/enabled)"
  file ./bc; md5sum ./bc
  git -C "$SOAR" log --oneline -1; git -C "$SOAR" status --short .
  for c in "${!FAST[@]}"; do echo "$c FAST=${FAST[$c]} SLOW=${SLOW[$c]}"; done
} > "$OUT/context.txt"

cat "$G" > /dev/null

run() {  # $1 condition, $2 rep
  local c=$1 r=$2 log="$OUT/${1}_r${2}.out"
  case $c in
    fast) numactl --physcpubind=$CPUS --membind=0 env OMP_NUM_THREADS=8 ./bc -f "$G" -i 1 -n 5 > "$log" 2>&1 & ;;
    slow) numactl --physcpubind=$CPUS --membind=1 env OMP_NUM_THREADS=8 ./bc -f "$G" -i 1 -n 5 > "$log" 2>&1 & ;;
    *)    numactl --physcpubind=$CPUS env OMP_NUM_THREADS=8 LD_PRELOAD="$SOAR/interc/ldlib.so" \
            SOAR_FAST="${FAST[$c]}" SOAR_SLOW="${SLOW[$c]}" ./bc -f "$G" -i 1 -n 5 > "$log" 2>&1 & ;;
  esac
  local pid=$!
  sleep 8   # during the trials: where the process memory is, per node (MB)
  numastat -p $pid > "$OUT/${c}_r${r}.numastat" 2>&1
  wait $pid; echo "  exit $?"
}

for r in $(seq 1 $REPS); do
  for c in fast slow ic_fast soar10 soar25 notier; do
    echo "$(date +%T) rep $r $c"
    run $c $r
  done
done

echo "--- summary (mean trial time, s)"
for c in fast slow ic_fast soar10 soar25 notier; do
  printf "%-8s " $c
  cat "$OUT"/${c}_r*.out | awk '/Trial Time/ {s += $3; n++} END {printf "%.3f  (%d trials)\n", s/n, n}'
  grep -h "^Total" "$OUT"/${c}_r1.numastat | head -1
done
echo "FINITO: $OUT"
