#!/bin/bash
# SOAR profiling of more GAPBS workloads (same pipeline as soar_prof.sh for bc/urand24).
# Workloads chosen from the E2 test set: largest slowdowns, two graphs, two apps seen twice:
#   urand24 pr (S 1.14), urand24 sssp (0.75), kron24 bc (0.59), kron24 pr (0.59)
# Trials as in E2 (kernel ~6-10 s on node 0). All data on node 0, 8 threads on socket 0.
# Run with the fixed settings (via run_fixed.sh). It changes no setting itself.
set -u
sudo -v || exit 1
SOAR=~/hotness/src/SoarAlto/src/soar
cd ~/hotness/src/gapbs || exit 1
G=benchmark/graphs
CPUS=0,2,4,6,8,10,12,14
EV=cycles,cycle_activity.stalls_l2_pending,offcore_requests.demand_data_rd,offcore_requests_outstanding.cycles_with_demand_data_rd
LIST="urand24:pr:-n_3 urand24:sssp:-n_5 kron24:bc:-i_1_-n_5 kron24:pr:-n_3"
STAMP=$(date +%F_%H%M)
for f in $G/urand24.sg $G/urand24.wsg $G/kron24.sg; do cat "$f" > /dev/null; done

for w in $LIST; do
  IFS=: read -r g app args <<< "$w"; args=${args//_/ }
  f=$G/$g.sg; [ "$app" = sssp ] && f=$G/$g.wsg
  OUT=~/hotness/results/soar_prof_${g}_${app}_$STAMP
  mkdir -p "$OUT/raw"
  echo "$(date +%T) $g $app $args -> $OUT"
  { date; uname -r; uptime; who; file ./$app; md5sum ./$app; git -C "$SOAR" status --short .
    echo "cmd: ./$app -f $f $args"; } > "$OUT/context.txt"
  sudo -v
  numactl --physcpubind=$CPUS --membind=0 \
    env SOAR_OUT="$OUT/raw" LD_PRELOAD="$SOAR/prof/ldlib.so" OMP_NUM_THREADS=8 \
    ./$app -f "$f" $args > "$OUT/log" 2>&1 &
  APP=$!
  sleep 1
  sudo perf record -d -k CLOCK_MONOTONIC -e mem_load_uops_retired.l3_miss:P -c 3001 \
    -p $APP -o "$OUT/pebs.data" 2> "$OUT/perf_record.err" &
  sudo perf stat -e "$EV" -I 200 -p $APP -o "$OUT/perf.data" &
  wait $APP; echo "  exit $?"
  wait
  sudo perf script -i "$OUT/pebs.data" -F time,addr --ns > "$OUT/pebs_addr.txt"
  sudo chown -R "$USER": "$OUT"
  echo "  $(grep -m1 'Average Time' "$OUT/log")  PEBS $(wc -l < "$OUT/pebs_addr.txt")" \
       " intervals $(grep -c cycles "$OUT/perf.data")" \
       " big allocs $(cat "$OUT"/raw/data.raw.* | awk '$NF != 2 && $4 >= 1048576' | wc -l)"
done
du -sh ~/hotness/results/soar_prof_*_$STAMP
echo "FINITO: $STAMP"
