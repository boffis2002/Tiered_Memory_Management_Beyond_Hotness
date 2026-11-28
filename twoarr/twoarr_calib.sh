#!/bin/bash
# Build twoarr and time both phases with all data on node 0 (fast) and on node 1 (slow).
# Goal: choose LA/LB so that A has more misses than B (hotness picks A) while phase B takes
# longer and gains more from fast memory (SOAR should pick B). One thread, pinned to CPU 0.
# Run with the fixed settings (via run_fixed.sh). It changes no setting itself.
set -u
D=~/hotness/src/twoarr
mkdir -p $D && cp ~/hotness/twoarr.cc $D/ && cd $D || exit 1
g++ -O2 -g -no-pie -fno-omit-frame-pointer -o twoarr twoarr.cc || exit 1
file ./twoarr | cut -c1-60
for node in 0 1; do
  echo "--- node $node"
  numactl --physcpubind=0 --membind=$node ./twoarr 3 80 20
done
echo "FINITO"
