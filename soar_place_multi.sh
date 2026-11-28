#!/bin/bash
# SOAR placement on more GAPBS workloads: SOAR vs hotness vs first-touch at 10%/25% DRAM budgets.
# Conditions per workload come from ~/hotness/soar_place_multi.conf (generated on the Mac by
# soar_lists.py from the profiles of 2026-11-27): only lists that differ are run.
#   fast / slow   all data on node 0 / node 1 (numactl --membind, no interceptor)
#   <pol><budget> interceptor: FAST list on node 0, SLOW list on node 1 ("-" = empty),
#                 optional 5th column SPLIT=0x<site>:<bytes> (needs interceptor fix 6)
# Reps are the outer loop so slow drifts of the machine hit every condition alike.
# Run with the fixed settings (via run_fixed.sh). It changes no setting itself.
set -u
SOAR=~/hotness/src/SoarAlto/src/soar
CONF=${CONF:-~/hotness/soar_place_multi.conf}   # CONF=<file> to run a subset
cd ~/hotness/src/gapbs || exit 1
G=benchmark/graphs
CPUS=0,2,4,6,8,10,12,14
REPS=3
OUT=~/hotness/results/soar_place_multi_$(date +%F_%H%M)
mkdir -p "$OUT"
{ date; uname -r; uptime; who; md5sum ./bc ./pr ./sssp; git -C "$SOAR" status --short .; cat "$CONF"; } > "$OUT/context.txt"
for f in $G/urand24.sg $G/urand24.wsg $G/kron24.sg; do cat "$f" > /dev/null; done

for r in $(seq 1 $REPS); do
  while read -r w c fast slow split <&3; do   # fd 3: the benchmarks must not read the config from stdin
    IFS=: read -r g app args <<< "$w"; args=${args//_/ }
    f=$G/$g.sg; [ "$app" = sssp ] && f=$G/$g.wsg
    [ "$fast" = - ] && fast=""; [ "$slow" = - ] && slow=""; split=${split:-}; [ "$split" = - ] && split=""
    tag=${g}_${app}_${c}_r$r
    echo "$(date +%T) rep $r $g $app $c"
    case $c in
      fast) numactl --physcpubind=$CPUS --membind=0 env OMP_NUM_THREADS=8 ./$app -f "$f" $args > "$OUT/$tag.out" 2>&1 & ;;
      slow) numactl --physcpubind=$CPUS --membind=1 env OMP_NUM_THREADS=8 ./$app -f "$f" $args > "$OUT/$tag.out" 2>&1 & ;;
      *)    numactl --physcpubind=$CPUS env OMP_NUM_THREADS=8 LD_PRELOAD="$SOAR/interc/ldlib.so" \
              SOAR_FAST="$fast" SOAR_SLOW="$slow" SOAR_SPLIT="$split" ./$app -f "$f" $args > "$OUT/$tag.out" 2>&1 & ;;
    esac
    pid=$!
    sleep 8   # during the trials: where the process memory is, per node (MB)
    numastat -p $pid > "$OUT/$tag.numastat" 2>&1
    wait $pid; echo "  exit $?"
  done 3< <(grep -v '^#' "$CONF")
done

echo "--- summary (mean trial time over all reps, s; node0/node1 MB at 8 s, rep 1)"
grep -v '^#' "$CONF" | while read -r w c rest; do
  IFS=: read -r g app args <<< "$w"
  t=$(cat "$OUT"/${g}_${app}_${c}_r*.out | awk '/Trial Time/ {s += $3; n++} END {printf "%.3f (%d)", s/n, n}')
  m=$(grep -h "^Total" "$OUT"/${g}_${app}_${c}_r1.numastat | awk '{printf "%.0f/%.0f", $2, $3}')
  printf "%-8s %-5s %-7s %s  %s\n" $g $app $c "$t" "$m"
done
echo "FINITO: $OUT"
