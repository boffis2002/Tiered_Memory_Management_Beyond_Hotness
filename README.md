# Tiered Memory Management Beyond Hotness — a reproduction

Advanced Multiprocessor Architecture project (EPFL, Fall 2026), Mayeul Besnard and Sergio Boffi.
We reproduce Liu et al., *Tiered Memory Management Beyond Hotness* (OSDI 2025) on a two-socket
Haswell server, with the remote NUMA node as slow tier and the stock Linux kernel.

## Layout

```
report/              final report (FinalReport.tex) and its figures
poster/              poster (poster.tex) and make_figures.py, which draws its figures
docs/
  osdi25-liu.pdf     the paper
  proposal/          project proposal
  presentation/      proposal presentation
  status_report/     status report and its figures
  machine_setup/     characterisation of the server
  CHANGELOG.md       every change made to the server and how it was restored
experiments/
  run_fixed.sh       runs a script with the fixed settings and restores them (used for every run from E2 on)
  e1/                hot/cold benchmark: results (e1.log, 10 runs, fixed settings),
                     e1_default_settings.log (first 3 runs, turbo on), freq.log, figure script
  e2/                slowdown predictors (AOL model)
    scripts/         server scripts: calibration and GAPBS test set
    results/         raw results (4 KB pages, 2 MB pages, GAPBS)
    analyze_e2.py, analyze_gapbs.py, plot_e2.py, figures/
  soar/              SOAR placement and the E3 budget sweep
    soaralto_haswell_port.diff   our changes to the authors' SoarAlto code
    scripts/         profiling, placement, traffic and list scripts (+ .conf placement lists)
    twoarr/          two-array microbenchmark and its scripts
    results/         profiles (soar_prof_*), placement runs (soar_place_*), traffic
    failed_runs/     discarded runs, each with INVALID.txt explaining why
    analysis/        analyze_soar.py -> soar_results.csv, plot_soar.py, figures/
```

Scripts in `experiments/*/scripts` and `experiments/soar/twoarr` run on the server (paths under
`~/hotness`); the analysis and figure scripts run locally from the repository root, e.g.
`python3 experiments/soar/analysis/analyze_soar.py`.

## Reproducing the numbers and figures

| Output | Command (from the repository root) |
|---|---|
| E1 figure | `python3 experiments/e1/plot_e1.py` |
| E2 tables | `python3 experiments/e2/analyze_e2.py`, `python3 experiments/e2/analyze_gapbs.py` |
| E2 figures | `python3 experiments/e2/plot_e2.py` |
| SOAR / E3 table | `python3 experiments/soar/analysis/analyze_soar.py` |
| SOAR / E3 figures | `python3 experiments/soar/analysis/plot_soar.py` |
| Placement lists | `python3 experiments/soar/scripts/soar_lists.py [--fill] <profile dir> [budgets]` |
| Poster figures | `python3 poster/make_figures.py` |

The SOAR rankings in `results/soar_prof_*/ana_paper` and `ana_p` were produced with the authors'
`proc_obj_e.py` (patched, see the diff) in paper mode and with the score from P only.
