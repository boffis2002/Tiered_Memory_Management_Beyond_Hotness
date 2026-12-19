# CHANGELOG — iccluster113, account cs471-hotness

Changes made to the machine during the CS-471 project, as the Roadmap asks.
Written on 2026-11-28 from the result directories (`~/hotness/results/*/context.txt`) and the
project's Commands_Log.md. Times are UTC, as printed by the server.

## System settings `[SYS]` (temporary, always restored)

Original values (Commands_Log.md, entries 12, 14, 20), restored after every run:

| Setting | Original | During the runs |
|---|---|---|
| CPU governor (`scaling_governor`, all 48 CPUs) | `schedutil` | `performance` |
| Turbo (`intel_pstate/no_turbo`) | `0` (turbo on) | `1` (turbo off) |
| Automatic NUMA balancing (`kernel/numa_balancing`) | `1` | `0` |
| Transparent huge pages (`transparent_hugepage/enabled`) | `madvise` | `always` |

Except for E1, the settings were changed only by a wrapper (`run_fixed.sh`, before it `soar_place_run.sh` and the
E2 wrapper) that sets them, runs one script and restores them on exit, also after Ctrl-C.
Runs with these settings (start time = directory name):

| Date | Runs |
|---|---|
| 2026-11-11 | E1: `e1_fixed_1737` (set and restored by hand, before the wrapper; transparent huge pages left at `madvise`) |
| 2026-11-26 | E2: `e2_calib_0945`, `e2_calib_thp_1045`, `e2_gapbs_1422`, `e2_gapbs_1511` |
| 2026-11-27 | SOAR: `soar_prof_bc_urand24_1402`, `_1425`; `soar_place_bc_urand24_1431`, `_1509`, `_1525`; `soar_prof_twoarr_1637`, `soar_place_twoarr_1638`; `soar_prof_*_1651` (4 workloads); `soar_place_multi_1705`, `_1726` |
| 2026-11-28 | SOAR: `soar_place_multi_1355`, `soar_traffic_1409`, `soar_place_multi_1429` |

The provisional runs of 2026-11-09 and 2026-11-10 used the original settings, and so did the TLB
counters of 2026-11-26 (`e2_tlb_2026-11-26`). The E1 files are in `experiments/e1`.

**Final check, 2026-11-28:** `48 schedutil`, `no_turbo=0`, `numa_balancing=1`,
THP `always [madvise] never`, no tmux sessions left. Same as the original values.

Never changed: kernel, GRUB, no reboots. (Other settings, e.g. the NMI watchdog, are not
listed here: add them if they were changed before 2026-11-26.)

## Files `[HOME]` (only inside /home/cs471-hotness)

- `~/hotness/src/SoarAlto`: clone of the authors' repository (branch `haswell-port`), with
  uncommitted changes to `src/soar/{prof,interc}/ldlib.c`, `interc/Makefile`,
  `run/proc_obj_e.py` and `src/microbenchmark`. All changes saved in
  `~/hotness/soaralto_haswell_port.diff` (`git diff`); `git checkout -- .` restores the original.
- `~/hotness/src/gapbs`: GAPBS build and graphs (`benchmark/graphs/{urand24,kron24}.{sg,wsg}`).
- `~/hotness/src/twoarr`: two-array microbenchmark.
- `~/hotness/results`: all measurements (copied to the Mac, `server_results_backup/`).
- `~/hotness/*.sh`, `*.py`, `*.conf`, `*.log`: scripts and logs of the runs.
- `~/hotness/results/pebs_test.data`: owned by root (written by `sudo perf` during the setup).
