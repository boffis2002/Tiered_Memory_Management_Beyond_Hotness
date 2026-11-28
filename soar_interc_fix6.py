#!/usr/bin/env python3
"""Interceptor extension 6: split one object across the tiers (run in SoarAlto/src/soar, after fix 5).

Why: with a DRAM capacity C, Soar places ranked objects in the fast tier and, when the next
object no longer fits, the rest falls back to first-touch, so the fast tier ends up full.
Object-only placement leaves the leftover capacity unused (e.g. a 2 GB object never fits a
70% budget). Real first-touch (NoTier) also fills DRAM page by page and cuts the object that
crosses the limit. New option:
  SOAR_SPLIT=0x<site>:<bytes>   the object allocated at <site> gets its first <bytes> on node 0
                                and the rest on node 1 (rounded down to 2 MB, to keep huge pages)
Implementation: numa_alloc (plain mmap) + numa_tonode_memory on the two ranges; freed like the
other placed objects (record_seg/check_seg -> numa_free = munmap). Without SOAR_SPLIT nothing changes.

Undo: git checkout -- interc/ldlib.c, then rerun the patch and fixes 1, 2, 3, 5 (and the debug patch)
"""
import sys

src = open("interc/ldlib.c").read()
if "split_bytes" in src:
    sys.exit("Fix 6 already applied. Nothing changed.")
if "seg_lock" not in src:
    sys.exit("Apply soar_interc_fix5.py first. Nothing changed.")

HELPER = r'''/* fix 6: SOAR_SPLIT=0x<site>:<bytes>, first <bytes> of that object on node 0, rest on node 1 */
static size_t split_bytes(uintptr_t site)
{
    const char *p = getenv("SOAR_SPLIT");
    if (!p || !*p)
        return 0;
    char *end;
    uintptr_t v = (uintptr_t) strtoull(p, &end, 16);
    if (v != site || *end != ':')
        return 0;
    return (size_t) strtoull(end + 1, NULL, 10);
}

static void *split_alloc(size_t sz, size_t fast)
{
    const size_t huge = 2ul << 20;
    void *p = numa_alloc(sz);
    if (!p)
        return NULL;
    fast -= fast % huge;
    if (fast > sz)
        fast = sz;
    if (fast > 0)
        numa_tonode_memory(p, fast, 0);
    if (sz > fast)
        numa_tonode_memory((char *) p + fast, sz - fast, 1);
    return p;
}

'''
ANCHOR = "void record_seg(unsigned long addr, size_t size)"
OLD = """            int ret = check_site((uintptr_t) log_arr->callchain_strings[3]); /* fix 2 */
            if (ret > -1) {"""
NEW = """            int ret = check_site((uintptr_t) log_arr->callchain_strings[3]); /* fix 2 */
            size_t fastb = split_bytes((uintptr_t) log_arr->callchain_strings[3]); /* fix 6 */
            if (fastb > 0) {
                addr = split_alloc(sz, fastb);
                record_seg((unsigned long)addr, sz);
            } else if (ret > -1) {"""

if src.count(OLD) != 1 or src.count("/* fix 5: the table is shared by all threads */") != 1:
    sys.exit("Nothing changed: patterns not found exactly once.")
src = src.replace(OLD, NEW).replace("/* fix 5: the table is shared by all threads */",
                                    HELPER + "/* fix 5: the table is shared by all threads */")
open("interc/ldlib.c", "w").write(src)
print("Fix 6 applied to interc/ldlib.c")
