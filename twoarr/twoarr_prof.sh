#!/bin/bash
# SOAR profiling of twoarr (same pipeline as soar_prof.sh for bc), all data on node 0.
#   allocations: prof/ldlib.so -> raw/data.raw.<tid>;  accesses: PEBS L3-miss loads with address;
#   counters: perf stat every 200 ms (stall fraction and AOL per interval)
# Also prints the two call sites of new[] in main (A first, B second) from the binary.
# Run with the fixed settings (via run_fixed.sh). It changes no setting itself.
set -u
sudo -v || exit 1
SOAR=~/hotness/src/SoarAlto/src/soar
cd ~/hotness/src/twoarr || exit 1
EV=cycles,cycle_activity.stalls_l2_pending,offcore_requests.demand_data_rd,offcore_requests_outstanding.cycles_with_demand_data_rd
OUT=~/hotness/results/soar_prof_twoarr_$(date +%F_%H%M)
mkdir -p "$OUT/raw"
{ date; uname -r; uptime; who; md5sum ./twoarr; git -C "$SOAR" status --short .; } > "$OUT/context.txt"

numactl --physcpubind=0 --membind=0 env SOAR_OUT="$OUT/raw" LD_PRELOAD="$SOAR/prof/ldlib.so" \
  ./twoarr 5 80 20 > "$OUT/log" 2>&1 &
APP=$!
sleep 1   # during the initialisation, before the first phase
sudo perf record -d -k CLOCK_MONOTONIC -e mem_load_uops_retired.l3_miss:P -c 3001 \
  -p $APP -o "$OUT/pebs.data" 2> "$OUT/perf_record.err" &
sudo perf stat -e "$EV" -I 200 -p $APP -o "$OUT/perf.data" &
wait $APP; echo "twoarr exit code $?"
wait
sudo perf script -i "$OUT/pebs.data" -F time,addr --ns > "$OUT/pebs_addr.txt"
sudo chown -R "$USER": "$OUT"

echo "--- check"
cat "$OUT/log"
echo "PEBS samples: $(wc -l < "$OUT/pebs_addr.txt")"
echo "intervals: $(grep -c cycles "$OUT/perf.data")"
echo "big allocations by call site (profiler):"
cat "$OUT"/raw/data.raw.* | awk '$NF != 2 && $4 >= 4096 {print $2, $4}' | sort | uniq -c
echo "return addresses after new[] in main (binary): A, B"
objdump -d --no-show-raw-insn ./twoarr | awk '/<main>:/{m=1} m && /^$/{m=0} m' \
  | grep -A1 "call.*<_Znam" | grep -v "call\|--" | awk '{print "0x" $1}' | tr -d ':' | tee "$OUT/sites.txt"
echo "FINITO: $OUT"
