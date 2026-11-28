#!/bin/bash
# twoarr placement with interc/ldlib.so: which 1 GB array gets the fast tier (node 0)?
#   ff     both fast                 ss     both slow
#   afast  A fast, B slow  = hotness choice (A has ~4x the L3 misses)
#   bfast  B fast, A slow  = choice expected from SOAR (B has the larger stall time)
# Call sites from the profile of 2026-11-27 (soar_prof_twoarr_2026-11-27_1637): A 0x401111, B 0x40111e
# One thread on CPU 0. Run with the fixed settings (via run_fixed.sh). It changes no setting itself.
set -u
SOAR=~/hotness/src/SoarAlto/src/soar
cd ~/hotness/src/twoarr || exit 1
SA=0x401111; SB=0x40111e
REPS=3
OUT=~/hotness/results/soar_place_twoarr_$(date +%F_%H%M)
mkdir -p "$OUT"
declare -A FAST SLOW
FAST[ff]="$SA,$SB"; SLOW[ff]=""
FAST[ss]="";        SLOW[ss]="$SA,$SB"
FAST[afast]="$SA";  SLOW[afast]="$SB"
FAST[bfast]="$SB";  SLOW[bfast]="$SA"
{ date; uname -r; uptime; who; md5sum ./twoarr; git -C "$SOAR" status --short .
  for c in ff ss afast bfast; do echo "$c FAST=${FAST[$c]} SLOW=${SLOW[$c]}"; done; } > "$OUT/context.txt"

for r in $(seq 1 $REPS); do
  for c in ff ss afast bfast; do
    echo "$(date +%T) rep $r $c"
    numactl --physcpubind=0 env LD_PRELOAD="$SOAR/interc/ldlib.so" \
      SOAR_FAST="${FAST[$c]}" SOAR_SLOW="${SLOW[$c]}" ./twoarr 5 80 20 > "$OUT/${c}_r$r.out" 2>&1 &
    pid=$!
    sleep 6   # after the initialisation: where each array is, per node (MB)
    numastat -p $pid > "$OUT/${c}_r$r.numastat" 2>&1
    wait $pid; echo "  exit $?"
  done
done

echo "--- summary: mean over rounds 2-5 of all reps (round 1 includes warm-up), s"
for c in ff ss afast bfast; do
  cat "$OUT"/${c}_r*.out | awk -v c=$c '
    /^phaseA/ {n++; if (n % 5 != 1) {a += $2; b += $4; k++}}
    END {printf "%-6s round %.3f  phaseA %.3f  phaseB %.3f  (%d rounds)\n", c, (a+b)/k, a/k, b/k, k}'
  grep -h "^Total" "$OUT"/${c}_r1.numastat | head -1
done
echo "FINITO: $OUT"
