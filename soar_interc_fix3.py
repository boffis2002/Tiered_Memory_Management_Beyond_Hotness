#!/usr/bin/env python3
"""Third interceptor fix (run in SoarAlto/src/soar, after soar_interc_fix.py and soar_interc_fix2.py).

Diagnosis (soar_crashinfo.sh): segfault inside ld-linux-x86-64.so.2, write at an address just
below the stack pointer = stack overflow from infinite recursion in the loader, before main.
The interceptor uses numa_alloc_onnode, so libnuma is a real dependency and its constructor
(numa_init) runs before ours and calls malloc. malloc sees libc_malloc == NULL and calls m_init,
whose dlsym() allocates again -> malloc -> m_init -> dlsym -> ... The profiler uses nothing from
libnuma (linked --as-needed, so not loaded), which is why it works.
Fix: the usual bootstrap pattern. While m_init runs (in_init), malloc/calloc are served from a
static buffer (or from libc once its pointer is known), without logging or backtrace; free and
realloc recognise pointers in that buffer; m_init is not re-entered.

Undo: git checkout -- prof/ldlib.c interc/ldlib.c run/proc_obj_e.py, then rerun
soar_haswell_patch.py, soar_interc_fix.py, soar_interc_fix2.py
"""
import sys

src = open("interc/ldlib.c").read()
if "boot_alloc" in src:
    sys.exit("Fix 3 already applied. Nothing changed.")
if "check_site" not in src:
    sys.exit("Apply soar_interc_fix2.py first. Nothing changed.")

BOOT = r'''static char empty_data[32];

/* fix 3: bootstrap allocator used while m_init runs (dlsym may allocate) */
static int in_init = 0;
static char boot_buf[1 << 16];
static size_t boot_off = 0;
static void *boot_alloc(size_t sz)
{
    sz = (sz + 15) & ~(size_t) 15;
    if (boot_off + sz > sizeof boot_buf)
        return NULL;
    void *p = boot_buf + boot_off;
    boot_off += sz;
    return p;   /* static storage, never reused: already zero for calloc */
}
static int in_boot(void *p)
{
    return (char *) p >= boot_buf && (char *) p < boot_buf + sizeof boot_buf;
}
'''

subs = [
    ("empty buffer", "static char empty_data[32];\n", BOOT),
    ("malloc entry",
     "    if (!libc_malloc)\n        m_init();\n    void *addr;\n    struct log *log_arr;\n",
     "    if (in_init) /* fix 3 */\n        return libc_malloc ? libc_malloc(sz) : boot_alloc(sz);\n"
     "    if (!libc_malloc)\n        m_init();\n    void *addr;\n    struct log *log_arr;\n"),
    ("calloc entry",
     "    void *addr;\n    if (!libc_calloc) {\n        memset(empty_data, 0, sizeof(*empty_data));\n        addr = empty_data;\n    } else {",
     "    void *addr;\n    if (in_init || !libc_calloc) /* fix 3 */\n"
     "        return libc_calloc ? libc_calloc(nmemb, size) : boot_alloc(nmemb * size);\n    {"),
    ("realloc entry",
     "extern \"C\" void *realloc(void *ptr, size_t size)\n{\n",
     "extern \"C\" void *realloc(void *ptr, size_t size)\n{\n"
     "    if (in_boot(ptr)) { /* fix 3 */\n        void *n = malloc(size);\n"
     "        size_t avail = (size_t) (boot_buf + sizeof boot_buf - (char *) ptr);\n"
     "        if (n)\n            memcpy(n, ptr, size < avail ? size : avail);\n        return n;\n    }\n"),
    ("free entry",
     "extern \"C\" void free(void *p)\n{\n",
     "extern \"C\" void free(void *p)\n{\n    if (in_boot(p) || !libc_free) /* fix 3 */\n        return;\n"),
    ("m_init start",
     "void __attribute__((constructor)) m_init(void)\n{\n",
     "void __attribute__((constructor)) m_init(void)\n{\n    if (in_init || libc_posix_memalign) /* fix 3 */\n        return;\n    in_init = 1;\n"),
    ("m_init end",
     "dlsym(RTLD_NEXT, \"posix_memalign\");\n}",
     "dlsym(RTLD_NEXT, \"posix_memalign\");\n    in_init = 0;\n}"),
]

errors = [f"{name}: found {src.count(old)} times instead of 1" for name, old, _ in subs if src.count(old) != 1]
if errors:
    print("Nothing changed. Problems:")
    for e in errors:
        print("  -", e)
    sys.exit(1)
for _, old, new in subs:
    src = src.replace(old, new)
open("interc/ldlib.c", "w").write(src)
print("Fix 3 applied to interc/ldlib.c")
