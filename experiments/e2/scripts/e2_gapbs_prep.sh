#!/bin/bash
# E2 test set, preparation: generate the missing graphs and time one trial of each app.
# Writes only in ~/hotness. Changes no system setting (default THP, governor, turbo).
# Output: one line per (graph, app) with GAPBS "Read Time" and "Average Time" (1 trial, node 0).
set -u
cd ~/hotness/src/gapbs || exit 1
G=benchmark/graphs
CPUS=0,2,4,6,8,10,12,14

df -h ~ | tail -1
[ -f $G/kron24.sg ]   || ./converter -g24 -k16 -b  $G/kron24.sg
[ -f $G/urand24.wsg ] || ./converter -u24 -k16 -wb $G/urand24.wsg
[ -f $G/kron24.wsg ]  || ./converter -g24 -k16 -wb $G/kron24.wsg
ls -lh $G

for g in urand24 kron24; do
  for app in bc bfs pr cc sssp tc; do
    f=$G/$g.sg; [ $app = sssp ] && f=$G/$g.wsg
    args="-n 1"; [ $app = bc ] && args="-i 1 -n 1"
    echo -n "$g $app: "
    env OMP_NUM_THREADS=8 timeout 600 numactl --physcpubind=$CPUS --membind=0 ./$app -f $f $args \
      | grep -E "Read Time|Average Time" | tr -s ' \n' ' '
    echo " (exit ${PIPESTATUS[0]})"
  done
done
echo "FINITO"
