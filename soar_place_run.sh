#!/bin/bash
# Run soar_place.sh with the fixed settings, then restore the defaults (also on Ctrl-C).
# Start inside tmux after `sudo -v`:  tmux new -s soar 'bash ~/hotness/soar_place_run.sh'
# set:     governor performance, no_turbo=1, numa_balancing=0, THP always
# restore: governor schedutil,   no_turbo=0, numa_balancing=1, THP madvise
set -u
restore() {
  echo schedutil | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor > /dev/null
  echo 0 | sudo tee /sys/devices/system/cpu/intel_pstate/no_turbo > /dev/null
  echo 1 | sudo tee /proc/sys/kernel/numa_balancing > /dev/null
  echo madvise | sudo tee /sys/kernel/mm/transparent_hugepage/enabled > /dev/null
  echo "RIPRISTINO: $(sort /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor | uniq -c | xargs)" \
       "no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)" \
       "numa_balancing=$(cat /proc/sys/kernel/numa_balancing)" \
       "thp=$(cat /sys/kernel/mm/transparent_hugepage/enabled)"
}
trap restore EXIT
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor > /dev/null
echo 1 | sudo tee /sys/devices/system/cpu/intel_pstate/no_turbo > /dev/null
echo 0 | sudo tee /proc/sys/kernel/numa_balancing > /dev/null
echo always | sudo tee /sys/kernel/mm/transparent_hugepage/enabled > /dev/null
bash ~/hotness/soar_place.sh 2>&1 | tee ~/hotness/soar_place.log
