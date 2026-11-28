#!/usr/bin/env python3
"""E2: add N independent pointer-chasing chains to the microbenchmark.

Run it in ~/hotness/src/SoarAlto/src/microbenchmark/src (branch haswell-port).
New option: -C <N> (default 1 = same behaviour as before).
N cursors start at equal distances along the same shuffled circular list and
advance together, so each step issues N independent loads (MLP ~ N).
Total work is unchanged: each cursor walks num_chase_block / N nodes.
The start nodes are found before t0, so the timed loop does not include them.

It changes nothing unless every pattern matches exactly once.
Undo: git checkout -- main.c utils.c utils.h
"""
import re
import sys

MAIN_NEW_PTR_CHASE = r'''#define MAX_CHAINS 64

static void ptr_chase(chase_t **starts, uint64_t nchains, uint64_t steps)
{
    chase_t *cur[MAX_CHAINS];
    uint64_t j;
    int val = 0;

    for (j = 0; j < nchains; j++)
        cur[j] = starts[j];
    for (uint64_t i = 0; i < steps; i++) {
        for (j = 0; j < nchains; j++) {
            val += (int)cur[j]->ptr_arr[3];
            cur[j] = cur[j]->ptr_arr[0];
        }
    }
    assert(val != 0xdeadbeef);
}

'''

MAIN_SETUP = r'''
    /* E2: find the start node of each chain (outside the timed region) */
    uint64_t nchains = header->num_chains;
    assert(nchains >= 1 && nchains <= MAX_CHAINS);
    assert(header->num_chase_block % nchains == 0);
    uint64_t steps = header->num_chase_block / nchains;
    chase_t *starts[MAX_CHAINS];
    chase_t *p = (chase_t *)header->start_addr_a;
    for (uint64_t k = 0; k < header->num_chase_block; k++) {
        if (k % steps == 0)
            starts[k / steps] = p;
        p = p->ptr_arr[0];
    }
'''

errors = []


def sub_once(text, pattern, repl, name, flags=0):
    new, n = re.subn(pattern, repl, text, flags=flags)
    if n != 1:
        errors.append(f"{name}: pattern matched {n} times instead of 1")
        return text
    return new


main = open("main.c").read()
utils_c = open("utils.c").read()
utils_h = open("utils.h").read()

if "num_chains" in main + utils_c + utils_h:
    sys.exit("num_chains already present: the patch was already applied. Nothing changed.")

# main.c: replace the whole ptr_chase function
main = sub_once(main, r"static void ptr_chase\(.*?\n}\n\s*(?=void pointer_chasing\()",
                lambda m: MAIN_NEW_PTR_CHASE, "main.c ptr_chase", flags=re.S)
# main.c: compute the chain starts right after the list is built
main = sub_once(main, r"(\n[ \t]*init_ptr_buf\(header\);[ \t]*\n)",
                lambda m: m.group(1) + MAIN_SETUP, "main.c init_ptr_buf call")
# main.c: the timed call
main = sub_once(main, r"ptr_chase\(header->start_addr_a,\s*header->num_chase_block\);",
                lambda m: "ptr_chase(starts, nchains, steps);", "main.c ptr_chase call")

# utils.h: new field
utils_h = sub_once(utils_h, r"(\n([ \t]*)uint64_t chase_interval;)",
                   lambda m: m.group(1) + "\n" + m.group(2) + "uint64_t num_chains;", "utils.h field")

# utils.c: default, option string, case
utils_c = sub_once(utils_c, r"(\n([ \t]*)set_default\(header\);)",
                   lambda m: m.group(1) + "\n" + m.group(2) + "header->num_chains = 1;", "utils.c default")
utils_c = sub_once(utils_c, r'"t:i:r:b:I:R:A:B:"',
                   lambda m: '"t:i:r:b:I:R:A:B:C:"', "utils.c getopt string")
utils_c = sub_once(utils_c, r"(\n([ \t]*)case 'R':)",
                   lambda m: "\n" + m.group(2) + "case 'C': /* E2: number of independent chains */"
                   + "\n" + m.group(2) + "    header->num_chains = atoi(optarg);"
                   + "\n" + m.group(2) + "    break;" + m.group(1),
                   "utils.c case C")

if errors:
    print("Nothing changed. Problems:")
    for e in errors:
        print("  -", e)
    sys.exit(1)

open("main.c", "w").write(main)
open("utils.c", "w").write(utils_c)
open("utils.h", "w").write(utils_h)
print("Patch applied to main.c, utils.c, utils.h")
