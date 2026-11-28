#!/bin/bash
# Last two measurements, one after the other (run with the fixed settings, via run_fixed.sh):
#   1. E3 sweep: bc-urand24, DRAM budget 10-90%, Soar / hotness / first-touch (soar_place_e3.conf)
#   2. remote DRAM traffic with the Soar placements of bc and sssp (soar_traffic.sh)
set -u
CONF=~/hotness/soar_place_e3.conf bash ~/hotness/soar_place_multi.sh
bash ~/hotness/soar_traffic.sh
