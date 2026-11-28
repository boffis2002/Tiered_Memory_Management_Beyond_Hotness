#!/usr/bin/env python3
"""Fifth interceptor fix (run in SoarAlto/src/soar, after the previous fixes).

Symptom (soar_place_multi, 2026-11-27): sssp with placed per-thread buffers aborts with
"free(): invalid pointer"; one kron24 bc run segfaulted. Cause: record_seg()/check_seg() share
the global addr_segs[] table without a lock. With 8 threads allocating at the same call site,
two threads can take the same empty slot: one numa_alloc_onnode() block is lost from the table,
so its free() goes to libc free() -> invalid pointer (or heap corruption -> segfault).
Fix: one mutex around both functions (no malloc inside, safe in free); scan only up to the
highest slot ever used, so free() stays cheap.

Undo: git checkout -- interc/ldlib.c, then rerun the patch and fixes 1, 2, 3 (and the debug patch)
"""
import sys

src = open("interc/ldlib.c").read()
if "seg_lock" in src:
    sys.exit("Fix 5 already applied. Nothing changed.")

OLD_REC = """void record_seg(unsigned long addr, size_t size)
{
    int i;
    for (i = 0; i < MAX_OBJECTS; i += 1) {
        struct addr_seg *seg = &addr_segs[i];
        if (seg->start == 0 && seg->end == 0) {
            seg->start = addr;
            seg->end = addr + size;
            return;
        }
    }
}"""
NEW_REC = """/* fix 5: the table is shared by all threads */
static pthread_mutex_t seg_lock = PTHREAD_MUTEX_INITIALIZER;
static int seg_hi = 0;   /* slots [seg_hi, MAX_OBJECTS) were never used */

void record_seg(unsigned long addr, size_t size)
{
    int i;
    pthread_mutex_lock(&seg_lock);
    for (i = 0; i < MAX_OBJECTS; i += 1) {
        struct addr_seg *seg = &addr_segs[i];
        if (seg->start == 0 && seg->end == 0) {
            seg->start = addr;
            seg->end = addr + size;
            if (i >= seg_hi)
                seg_hi = i + 1;
            pthread_mutex_unlock(&seg_lock);
            return;
        }
    }
    pthread_mutex_unlock(&seg_lock);
    fprintf(stderr, "SOAR interc: segment table full\\n");
}"""

OLD_CHK = """    size_to_free = 0;
    for (i = 0; i < MAX_OBJECTS; i += 1) {"""
NEW_CHK = """    size_to_free = 0;
    pthread_mutex_lock(&seg_lock);
    for (i = 0; i < seg_hi; i += 1) {"""
OLD_CHK_END = """            break;
        }
    }
    return size_to_free;
}"""
NEW_CHK_END = """            break;
        }
    }
    pthread_mutex_unlock(&seg_lock);
    return size_to_free;
}"""

errors = [n for n, o in (("record_seg", OLD_REC), ("check_seg loop", OLD_CHK), ("check_seg end", OLD_CHK_END))
          if src.count(o) != 1]
if errors:
    sys.exit(f"Nothing changed: not found exactly once: {errors}")
src = src.replace(OLD_REC, NEW_REC).replace(OLD_CHK, NEW_CHK).replace(OLD_CHK_END, NEW_CHK_END)
open("interc/ldlib.c", "w").write(src)
print("Fix 5 applied to interc/ldlib.c")
