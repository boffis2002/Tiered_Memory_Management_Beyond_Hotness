#!/bin/bash
# Remote DRAM traffic with Soar placements (tests the sssp explanation in the SOAR section).
# Threads run on socket 0, so every DRAM read served by socket 1's memory controllers is a
# remote access over QPI, demand or prefetch. PEBS sees only demand loads that miss L3.
# If the share of socket-1 reads is much larger than the share of PEBS samples on the
# slow-tier objects, prefetched streams are the hidden cost.
# Counters: uncore IMC CAS reads/writes per socket, system-wide, during the trials only
# (started when the graph is loaded). Read-only: perf stat changes no setting.
# Run with the fixed settings (via run_fixed.sh), with nobody else on the machine.
set -u
sudo -v || exit 1
SOAR=~/hotness/src/SoarAlto/src/soar
cd ~/hotness/src/gapbs || exit 1
G=benchmark/graphs
CPUS=0,2,4,6,8,10,12,14
EV=uncore_imc/cas_count_read/,uncore_imc/cas_count_write/
OUT=~/hotness/results/soar_traffic_$(date +%F_%H%M)
mkdir -p "$OUT"
{ date; uname -r; uptime; who; } > "$OUT/context.txt"
if ! sudo perf stat -a --per-socket -e "$EV" -- sleep 0.2 > "$OUT/evcheck.txt" 2>&1; then
  echo "IMC events not available:"; cat "$OUT/evcheck.txt"
  perf list 2>/dev/null | grep -iE "cas_count|uncore_imc" | head
  exit 1
fi
for f in $G/urand24.sg $G/urand24.wsg; do cat "$f" > /dev/null; done

BC_FAST=0x40649e,0x407312,0x407721,0x4060ec
BC_SLOW=0x407350,0x40dfcb,0x40df60,0x40df2a,0x40739e,0x4072b3
SS_FAST=0x4093fb,0x405ef9,0x40de04,0x409687,0x40dd69
SS_SLOW=0x40dd99,0x405f63
# name  app  graph  args  FAST  SLOW  ("fast" = numactl --membind=0, no interceptor)
LIST="bc_fast:bc:urand24.sg:-i_1_-n_5:-:-
bc_soar10:bc:urand24.sg:-i_1_-n_5:$BC_FAST:$BC_SLOW
sssp_fast:sssp:urand24.wsg:-n_5:-:-
sssp_soar10:sssp:urand24.wsg:-n_5:$SS_FAST:$SS_SLOW"

for r in 1 2; do
  while IFS=: read -r name app g args fast slow <&3; do
    args=${args//_/ }; log="$OUT/${name}_r$r.out"
    echo "$(date +%T) rep $r $name"
    if [ "$fast" = - ]; then
      numactl --physcpubind=$CPUS --membind=0 env OMP_NUM_THREADS=8 ./$app -f $G/$g $args > "$log" 2>&1 &
    else
      numactl --physcpubind=$CPUS env OMP_NUM_THREADS=8 LD_PRELOAD="$SOAR/interc/ldlib.so" \
        SOAR_FAST="$fast" SOAR_SLOW="$slow" ./$app -f $G/$g $args > "$log" 2>&1 &
    fi
    APP=$!
    until grep -q "Graph has" "$log" 2> /dev/null || ! kill -0 $APP 2> /dev/null; do sleep 0.1; done
    sudo perf stat -a --per-socket -e "$EV" -o "$OUT/${name}_r$r.imc" &
    PERF=$!
    wait $APP; echo "  exit $?"
    sudo kill -INT $PERF   # sudo forwards SIGINT to perf, which then writes its totals
    wait $PERF 2> /dev/null
  done 3<<< "$LIST"
done
sudo chown -R "$USER": "$OUT"

echo "--- summary: DRAM reads per socket during the trials (GB), share of socket 1"
for f in "$OUT"/*.imc; do
  # perf prints S<socket> <cpus> <value> [unit]; the IMC events are scaled to MiB, else raw CAS (64 B)
  awk -v n="$(basename "$f" .imc)" '/cas_count_read/ {gsub(",", "", $3); r[$1] = ($4 == "MiB") ? $3 * 1048576 / 64 : $3}
    END {s0 = r["S0"] * 64 / 1e9; s1 = r["S1"] * 64 / 1e9
         printf "%-16s S0 %7.1f  S1 %7.1f  remote share %5.1f%%\n", n, s0, s1, 100 * s1 / (s0 + s1)}' "$f"
done
echo "FINITO: $OUT"
