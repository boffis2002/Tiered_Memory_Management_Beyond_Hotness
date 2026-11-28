#!/usr/bin/env python3
"""Fix the SOAR interceptor crash (run in SoarAlto/src/soar, after soar_haswell_patch.py).

Bug in the authors' code: get_trace() calls backtrace(strings, 10) but callchain_strings has
CALLCHAIN_SIZE = 5 slots, so frames 5-9 overwrite the next log entry. In interc/ldlib.c,
malloc() then calls backtrace_symbols(), whose own malloc() re-enters the interceptor and
writes that next entry, so backtrace_symbols() sees different addresses while measuring and
while writing its strings -> heap overflow -> segfault.
Fixes: backtrace bounded by CALLCHAIN_SIZE (both files); logging off (_in_trace = 1) around
backtrace_symbols() in the interceptor, as the profiler already does in bye().

Undo: git checkout -- prof/ldlib.c interc/ldlib.c run/proc_obj_e.py, then rerun soar_haswell_patch.py
"""
import sys

errors = []


def sub_once(text, old, new, name):
    n = text.count(old)
    if n != 1:
        errors.append(f"{name}: found {n} times instead of 1")
        return text
    return text.replace(old, new)


prof = open("prof/ldlib.c").read()
interc = open("interc/ldlib.c").read()
if "SOAR_FAST" not in interc:
    sys.exit("Apply soar_haswell_patch.py first. Nothing changed.")
if "backtrace(strings, CALLCHAIN_SIZE)" in interc:
    sys.exit("Fix already applied. Nothing changed.")

OLD_BT = "*size = backtrace(strings, 10);"
NEW_BT = "*size = backtrace(strings, CALLCHAIN_SIZE); /* fix: was 10, array has CALLCHAIN_SIZE slots */"
prof = sub_once(prof, OLD_BT, NEW_BT, "prof: backtrace bound")
interc = sub_once(interc, OLD_BT, NEW_BT, "interc: backtrace bound")

OLD_SYM = """            char **strings = backtrace_symbols (log_arr->callchain_strings, log_arr->callchain_size);
            int ret = check_trace(strings[3], sz);
            libc_free(strings);"""
NEW_SYM = """            _in_trace = 1; /* fix: no logging from the malloc inside backtrace_symbols */
            char **strings = backtrace_symbols (log_arr->callchain_strings, log_arr->callchain_size);
            int ret = check_trace(strings[3], sz);
            libc_free(strings);
            _in_trace = 0;"""
interc = sub_once(interc, OLD_SYM, NEW_SYM, "interc: backtrace_symbols guard")

if errors:
    print("Nothing changed. Problems:")
    for e in errors:
        print("  -", e)
    sys.exit(1)
open("prof/ldlib.c", "w").write(prof)
open("interc/ldlib.c", "w").write(interc)
print("Fix applied to prof/ldlib.c, interc/ldlib.c")
