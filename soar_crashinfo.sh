#!/bin/bash
# Where does interc/ldlib.so crash? (no gdb on the server). Read-only apart from two short bc runs
# on a tiny graph (-g 12) and a temporary output dir in /tmp for the profiler control.
# 1) control: prof/ldlib.so on the same small run (should exit 0)
# 2) interc/ldlib.so with empty lists (crashes), then the kernel's segfault line: faulting ip and
#    the mapping it falls in; if it is ldlib.so, addr2line gives function and source line (-g -O0).
set -u
SOAR=~/hotness/src/SoarAlto/src/soar
cd ~/hotness/src/gapbs || exit 1
sudo -v || exit 1

T=$(mktemp -d)
timeout 60 env SOAR_OUT=$T LD_PRELOAD=$SOAR/prof/ldlib.so ./bc -g 12 -n 1 > /dev/null 2>&1
echo "prof   exit $?"
rm -rf "$T"

timeout 60 env LD_PRELOAD=$SOAR/interc/ldlib.so ./bc -g 12 -n 1 > /dev/null 2>&1
echo "interc exit $?"
sleep 1

line=$(sudo dmesg | grep -E "bc\[[0-9]+\]: segfault" | tail -1)
echo "dmesg: $line"
ip=$(grep -oE " ip [0-9a-f]+" <<< "$line" | awk '{print $2}')
map=$(grep -oE " in [^ ]+\[[0-9a-f]+\+[0-9a-f]+\]" <<< "$line")
lib=$(sed -E 's/ in ([^[]+)\[.*/\1/' <<< "$map")
base=$(sed -E 's/.*\[([0-9a-f]+)\+.*/\1/' <<< "$map")
if [ -n "$ip" ] && [ -n "$base" ]; then
  off=$(printf "0x%x" $((0x$ip - 0x$base)))
  echo "lib=$lib offset=$off"
  # the base printed by the kernel is the start of the executable mapping: add its file offset
  # by trying both the raw offset and offset + the first PT_LOAD with X flag
  if [[ $lib == ldlib.so ]]; then
    xoff=$(readelf -lW $SOAR/interc/ldlib.so | awk '$1=="LOAD" && $7 ~ /E/ {print $2; exit}')
    echo "exec segment file offset=$xoff"
    addr2line -f -C -i -e $SOAR/interc/ldlib.so $off $(printf "0x%x" $(($off + $xoff)))
  fi
else
  echo "could not parse the segfault line"
fi
