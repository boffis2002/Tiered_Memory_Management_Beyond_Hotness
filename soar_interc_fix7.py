#!/usr/bin/env python3
"""Fix 7 for the split placement of fix 6 (run in SoarAlto/src/soar, after soar_interc_fix6.py).

Bug (found 2026-11-28 with twoarr + /proc/<pid>/numa_maps): the slow part of a split object had
policy bind:1 but all its pages on node 0. libnuma's numa_alloc() pre-faults every page
(numa_police_memory) under the current policy, i.e. on the local node 0, BEFORE our
numa_tonode_memory(); mbind without MPOL_MF_MOVE does not move pages that already exist.
Fix: plain anonymous mmap (no page touched), then bind the two ranges; first touch by the
application then follows the policy. numa_alloc_onnode (used for whole objects) does not
pre-fault, which is why the FAST/SLOW placements were correct.

Undo: git checkout -- interc/ldlib.c, then rerun the patch and fixes 1, 2, 3, 5, 6 (and the debug patch)
"""
import sys

src = open("interc/ldlib.c").read()
if "fix 7" in src:
    sys.exit("Fix 7 already applied. Nothing changed.")
OLD = """    void *p = numa_alloc(sz);
    if (!p)
        return NULL;"""
NEW = """    void *p = mmap(NULL, sz, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); /* fix 7 */
    if (p == MAP_FAILED)
        return NULL;"""
INC_OLD = "#include <numa.h>\n"
INC_NEW = "#include <numa.h>\n#include <sys/mman.h> /* fix 7 */\n"
if src.count(OLD) != 1 or src.count(INC_OLD) != 1:
    sys.exit("Nothing changed: patterns not found exactly once (apply fix 6 first).")
src = src.replace(OLD, NEW).replace(INC_OLD, INC_NEW)
open("interc/ldlib.c", "w").write(src)
print("Fix 7 applied to interc/ldlib.c")
