#!/usr/bin/env python3
"""Second interceptor fix (run in SoarAlto/src/soar, after soar_interc_fix.py).

The interceptor still crashes with empty placement lists, so the crash is in the path every
large malloc takes: backtrace_symbols() called from inside malloc(). It calls malloc and
dladdr (loader lock); the first large allocations come from ld.so itself during start-up
(e.g. the 73728-byte one seen in the profile), where this is not safe.
Fix: no symbolisation. The call site is the raw return address callchain_strings[3], which
for the non-PIE bc binary is exactly the [0x...] value of the profile, so compare it
numerically with the hex addresses in SOAR_FAST / SOAR_SLOW (exact match now, no substrings).

Undo: git checkout -- prof/ldlib.c interc/ldlib.c run/proc_obj_e.py, then rerun
soar_haswell_patch.py and soar_interc_fix.py
"""
import sys

interc = open("interc/ldlib.c").read()
if "check_site" in interc:
    sys.exit("Fix 2 already applied. Nothing changed.")
if "fix: no logging from the malloc inside backtrace_symbols" not in interc:
    sys.exit("Apply soar_interc_fix.py first. Nothing changed.")

OLD_CALL = """            _in_trace = 1; /* fix: no logging from the malloc inside backtrace_symbols */
            char **strings = backtrace_symbols (log_arr->callchain_strings, log_arr->callchain_size);
            int ret = check_trace(strings[3], sz);
            libc_free(strings);
            _in_trace = 0;"""
NEW_CALL = """            int ret = check_site((uintptr_t) log_arr->callchain_strings[3]); /* fix 2 */"""

SITE = r'''/* fix 2: numeric match of the call site (return address), no backtrace_symbols:
 * SOAR_FAST / SOAR_SLOW = comma-separated hex addresses, e.g. 0x40649e,0x407312 */
static int in_list_num(uintptr_t site, const char *env)
{
    const char *p = getenv(env);
    while (p && *p) {
        char *end;
        uintptr_t v = (uintptr_t) strtoull(p, &end, 16);
        if (end == p)
            break;
        if (v == site)
            return 1;
        p = (*end == ',') ? end + 1 : end;
    }
    return 0;
}

static int check_site(uintptr_t site)
{
    if (in_list_num(site, "SOAR_FAST"))
        return 0;
    if (in_list_num(site, "SOAR_SLOW"))
        return 1;
    return -1;
}

'''
ANCHOR = "void record_seg(unsigned long addr, size_t size)"

if interc.count(OLD_CALL) != 1 or interc.count(ANCHOR) != 1:
    sys.exit("Nothing changed: patterns not found exactly once.")
interc = interc.replace(OLD_CALL, NEW_CALL).replace(ANCHOR, SITE + ANCHOR)
open("interc/ldlib.c", "w").write(interc)
print("Fix 2 applied to interc/ldlib.c")
