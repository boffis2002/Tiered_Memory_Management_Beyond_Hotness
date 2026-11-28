#!/usr/bin/env python3
"""SOAR port to Haswell on the stock kernel.

Run it in SoarAlto/src/soar (server: ~/hotness/src/SoarAlto/src/soar, branch haswell-port).
It changes nothing unless every pattern matches exactly once.

prof/ldlib.c   - output directory from $SOAR_OUT (default "."), instead of /mnt/sda4
               - timestamps from CLOCK_MONOTONIC in ns instead of rdtsc, so they share the
                 clock of `perf record -k CLOCK_MONOTONIC` (PEBS format 2 has no TSC field)
               - drop throw(std::bad_alloc), removed in C++17
interc/ldlib.c - placement list from the environment instead of hard-coded call sites:
                 SOAR_FAST / SOAR_SLOW = comma-separated call-site addresses (e.g. 0x4052ab)
               - drop throw(std::bad_alloc)
run/proc_obj_e.py
               - Haswell event names (stalls_l2_pending replaces STALLS_L3_MISS)
               - SOAR_MODE=paper (default): the paper's K = 1/(0.87 + 24.67/AOL) and AOL
                 thresholds; SOAR_MODE=p: score = share of samples x P, no AOL (E2 result)
               - matplotlib.cm.get_cmap -> matplotlib.colormaps (removed in matplotlib 3.9)

Undo (server): git checkout -- prof/ldlib.c interc/ldlib.c run/proc_obj_e.py
"""
import re
import sys

errors = []


def sub_once(text, pattern, repl, name, count=1):
    new, n = re.subn(pattern, repl, text, flags=re.DOTALL)
    if n != count:
        errors.append(f"{name}: pattern matched {n} times instead of {count}")
        return text
    return new


prof = open("prof/ldlib.c").read()
interc = open("interc/ldlib.c").read()
proc = open("run/proc_obj_e.py").read()

if "SOAR_OUT" in prof or "SOAR_FAST" in interc or "SOAR_MODE" in proc:
    sys.exit("Patch already applied. Nothing changed.")

CLOCK = r'''#include <time.h>
/* Haswell port: CLOCK_MONOTONIC in ns, same clock as perf record -k CLOCK_MONOTONIC */
#define rdtscll(val) { \
    struct timespec __ts;                                        \
    clock_gettime(CLOCK_MONOTONIC, &__ts);                       \
    (val) = (uint64_t)__ts.tv_sec * 1000000000ull + __ts.tv_nsec; \
}
'''

# ---- prof/ldlib.c ----
prof = sub_once(prof, r'#ifdef __x86_64__\n#define rdtscll\(val\).*?\n#endif\n',
                lambda m: CLOCK, "prof: rdtscll", )
prof = sub_once(prof, r'sprintf\(buff, "/mnt/sda4/data\.raw\.%d", tid\);',
                lambda m: 'const char *dir = getenv("SOAR_OUT");\n'
                          '    snprintf(buff, sizeof buff, "%s/data.raw.%d", dir ? dir : ".", tid);',
                "prof: output path")
prof = sub_once(prof, r' throw\(std::bad_alloc\)', "", "prof: throw", count=2)

# ---- interc/ldlib.c ----
CHECK = r'''/* Haswell port: call sites from the environment, e.g. SOAR_FAST=0x4052ab,0x405f10 */
static int in_list(const char *site, const char *env)
{
    const char *list = getenv(env);
    char item[64];
    while (list && *list) {
        size_t n = strcspn(list, ",");
        if (n > 0 && n < sizeof item) {
            memcpy(item, list, n);
            item[n] = '\0';
            if (strstr(site, item) != NULL)
                return 1;
        }
        list += n + (list[n] == ',');
    }
    return 0;
}

int check_trace(void *string, size_t sz)
{
    char *ptr = (char *) string;
    if (in_list(ptr, "SOAR_FAST"))
        return 0;
    if (in_list(ptr, "SOAR_SLOW"))
        return 1;
    return -1;
}
'''
interc = sub_once(interc, r'int check_trace\(void \*string, size_t sz\)\n\{.*?\n\}\n',
                  lambda m: CHECK, "interc: check_trace")
interc = sub_once(interc, r' throw\(std::bad_alloc\)', "", "interc: throw", count=2)

# ---- run/proc_obj_e.py ----
proc = sub_once(proc, r"cmap = matplotlib\.cm\.get_cmap\('Blues'\)",
                lambda m: "cmap = matplotlib.colormaps['Blues']", "py: cmap")
proc = sub_once(proc, r'events = \["cycles", "CYCLE_ACTIVITY\.STALLS_L3_MISS", \\\n'
                      r'  "OFFCORE_REQUESTS\.DEMAND_DATA_RD", \\\n'
                      r'  "OFFCORE_REQUESTS_OUTSTANDING\.CYCLES_WITH_DEMAND_DATA_RD"\]',
                lambda m: '# Haswell port: stalls_l2_pending replaces STALLS_L3_MISS (absent on Haswell)\n'
                          'events = ["cycles", "cycle_activity.stalls_l2_pending", \\\n'
                          '  "offcore_requests.demand_data_rd", \\\n'
                          '  "offcore_requests_outstanding.cycles_with_demand_data_rd"]\n'
                          '# SOAR_MODE=paper: K(AOL) and AOL thresholds of the paper; p: score from P only\n'
                          'SOAR_MODE = os.environ.get("SOAR_MODE", "paper")\n'
                          'assert SOAR_MODE in ("paper", "p"), SOAR_MODE',
                "py: events")
proc = sub_once(proc, r'if all_acc > 0 and a_lat\[i\] <= 80:',
                lambda m: 'if all_acc > 0 and a_lat[i] <= 80 and SOAR_MODE == "paper":',
                "py: has_mlp")
proc = sub_once(proc, r'events\.index\("OFFCORE_REQUESTS\.DEMAND_DATA_RD"\)',
                lambda m: 'events.index("offcore_requests.demand_data_rd")', "py: idx N")
proc = sub_once(proc, r'events\.index\("OFFCORE_REQUESTS_OUTSTANDING\.CYCLES_WITH_DEMAND_DATA_RD"\)',
                lambda m: 'events.index("offcore_requests_outstanding.cycles_with_demand_data_rd")', "py: idx C")
proc = sub_once(proc, r'events\.index\("CYCLE_ACTIVITY\.STALLS_L3_MISS"\)',
                lambda m: 'events.index("cycle_activity.stalls_l2_pending")', "py: idx P")
proc = sub_once(proc, r'est_dram_sd_2 = \[l3_stall_per_cyc\[i\]/\(24\.67/a_lat\[i\]\+0\.87\) for i in range\(len\(a_lat\)\)\]',
                lambda m: 'if SOAR_MODE == "paper":\n'
                          '    est_dram_sd_2 = [l3_stall_per_cyc[i]/(24.67/a_lat[i]+0.87) for i in range(len(a_lat))]\n'
                          '  else:  # E2: K is constant on this platform, so it does not change the ranking\n'
                          '    est_dram_sd_2 = list(l3_stall_per_cyc)\n'
                          '  print("SOAR_MODE", SOAR_MODE)',
                "py: est_dram_sd")

if errors:
    print("Nothing changed. Problems:")
    for e in errors:
        print("  -", e)
    sys.exit(1)

open("prof/ldlib.c", "w").write(prof)
open("interc/ldlib.c", "w").write(interc)
open("run/proc_obj_e.py", "w").write(proc)
print("Patch applied to prof/ldlib.c, interc/ldlib.c, run/proc_obj_e.py")
