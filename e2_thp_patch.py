#!/usr/bin/env python3
"""E2: optional transparent huge pages for the microbenchmark buffers.

Run it in ~/hotness/src/SoarAlto/src/microbenchmark/src (branch haswell-port),
after e2_chains_patch.py. New option: -H (default off = same behaviour as before).
With -H, init_buf calls madvise(MADV_HUGEPAGE) right after numa_alloc_onnode and
before the pages are first touched, then prints the AnonHugePages line of
/proc/self/smaps_rollup to stderr, so each run shows whether it got huge pages.
The system THP mode stays as it is (madvise): only this process asks for them.

It changes nothing unless every pattern matches exactly once.
Undo: git checkout -- main.c utils.c utils.h   (this also removes the -C patch)
"""
import re
import sys

MADVISE = r'''    if (use_thp && madvise(ptr, size, MADV_HUGEPAGE) != 0)
        perror("madvise(MADV_HUGEPAGE)");
'''

REPORT = r'''    if (use_thp) {
        FILE *f = fopen("/proc/self/smaps_rollup", "r");
        char line[256];
        while (f && fgets(line, sizeof line, f))
            if (strncmp(line, "AnonHugePages:", 14) == 0)
                fprintf(stderr, "thp %s", line);
        if (f)
            fclose(f);
    }
'''

errors = []


def sub_once(text, pattern, repl, name, flags=0):
    new, n = re.subn(pattern, repl, text, flags=flags)
    if n != 1:
        errors.append(f"{name}: pattern matched {n} times instead of 1")
        return text
    return new


utils_c = open("utils.c").read()
utils_h = open("utils.h").read()

if "use_thp" in utils_c + utils_h:
    sys.exit("use_thp already present: the patch was already applied. Nothing changed.")
if "num_chains" not in utils_c:
    sys.exit("Apply e2_chains_patch.py first. Nothing changed.")

# utils.h: declaration
utils_h = sub_once(utils_h, r"(\nint parse_arg\(int argc, char \*argv\[\], header_t \*header\);)",
                   lambda m: "\nextern int use_thp;" + m.group(1), "utils.h extern")

# utils.c: include, global, option
utils_c = sub_once(utils_c, r"(#include <sys/ioctl.h>\n)",
                   lambda m: m.group(1) + "#include <sys/mman.h>\n", "utils.c include")
utils_c = sub_once(utils_c, r"(\nint parse_arg\(int argc, char \*argv\[\], header_t \*header\)\n)",
                   lambda m: "\nint use_thp = 0; /* E2: -H */\n" + m.group(1), "utils.c global")
utils_c = sub_once(utils_c, r'"t:i:r:b:I:R:A:B:C:"',
                   lambda m: '"t:i:r:b:I:R:A:B:C:H"', "utils.c getopt string")
utils_c = sub_once(utils_c, r"(\n([ \t]*)case 'R':)",
                   lambda m: "\n" + m.group(2) + "case 'H': /* E2: transparent huge pages on buffers */"
                   + "\n" + m.group(2) + "    use_thp = 1;"
                   + "\n" + m.group(2) + "    break;" + m.group(1),
                   "utils.c case H")

# utils.c: edit only inside init_buf
start = utils_c.find("int init_buf(uint64_t size, int node, char **alloc_ptr)")
end = utils_c.find("int init_buf_reg_alloc(", start)
if start < 0 or end < 0:
    errors.append("utils.c: init_buf not found")
else:
    body = utils_c[start:end]
    body = sub_once(body, r'(fprintf\(stderr,\s*"ERROR: numa_alloc_onnode\\n"\);\s*return -1;\s*\}\n)',
                    lambda m: m.group(1) + MADVISE, "init_buf madvise")
    body = sub_once(body, r"(\n[ \t]*\*alloc_ptr = ptr;\n)",
                    lambda m: "\n" + REPORT + m.group(1)[1:], "init_buf report")
    utils_c = utils_c[:start] + body + utils_c[end:]

if errors:
    print("Nothing changed. Problems:")
    for e in errors:
        print("  -", e)
    sys.exit(1)

open("utils.c", "w").write(utils_c)
open("utils.h", "w").write(utils_h)
print("Patch applied to utils.c, utils.h")
