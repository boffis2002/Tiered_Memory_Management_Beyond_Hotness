#!/usr/bin/env python3
"""Debug aid for the interceptor crash (run in SoarAlto/src/soar, after soar_interc_fix3.py).

No gdb or coredumpctl on the server, so the library prints its own stack trace: with
SOAR_SEGV=1 in the environment, m_init installs a SIGSEGV handler on an alternate stack
(a stack overflow leaves no room on the normal one) that writes the last 64 frames to stderr
with backtrace_symbols_fd (no malloc) and exits with 139. Without SOAR_SEGV nothing changes.

Undo: python3 soar_interc_debug.py --undo  (removes exactly what it added)
"""
import sys

MARK_A = "/* debug: SIGSEGV stack trace */\n"
HELPER = MARK_A + r'''#include <signal.h>
static char segv_stack[1 << 16];
static void segv_handler(int sig)
{
    void *bt[64];
    int n = backtrace(bt, 64);
    write(2, "SOAR_SEGV stack:\n", 17);
    backtrace_symbols_fd(bt, n, 2);
    _exit(139);
}
static void install_segv(void)
{
    if (!getenv("SOAR_SEGV"))
        return;
    stack_t ss;
    memset(&ss, 0, sizeof ss);
    ss.ss_sp = segv_stack;
    ss.ss_size = sizeof segv_stack;
    sigaltstack(&ss, NULL);
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = segv_handler;
    sa.sa_flags = SA_ONSTACK;
    sigaction(SIGSEGV, &sa, NULL);
    void *tmp[2];
    backtrace(tmp, 2); /* loads libgcc_s now, not inside the handler */
}
/* end debug */
'''
ANCHOR = "/* fix 2: numeric match"
CALL_OLD = "    in_init = 1;\n"
CALL_NEW = "    in_init = 1;\n    install_segv(); /* debug */\n"

src = open("interc/ldlib.c").read()
if "--undo" in sys.argv:
    if MARK_A not in src:
        sys.exit("Debug code not present. Nothing changed.")
    start = src.index(MARK_A)
    end = src.index("/* end debug */\n") + len("/* end debug */\n") + 1  # + the blank line
    src = (src[:start] + src[end:]).replace(CALL_NEW, CALL_OLD)
    open("interc/ldlib.c", "w").write(src)
    print("Debug code removed from interc/ldlib.c")
    sys.exit(0)

if MARK_A in src:
    sys.exit("Debug code already applied. Nothing changed.")
if "boot_alloc" not in src:
    sys.exit("Apply soar_interc_fix3.py first. Nothing changed.")
if src.count(ANCHOR) != 1 or src.count(CALL_OLD) != 1:
    sys.exit("Nothing changed: patterns not found exactly once.")
src = src.replace(ANCHOR, HELPER + "\n" + ANCHOR).replace(CALL_OLD, CALL_NEW)
open("interc/ldlib.c", "w").write(src)
print("Debug code applied to interc/ldlib.c (active only with SOAR_SEGV=1)")
