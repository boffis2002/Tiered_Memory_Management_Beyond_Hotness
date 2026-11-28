# E2 — poster panel (draft)

**Title:** Does K(AOL) predict the slowdown on a NUMA slow tier?

**Figure:** `figures/e2_test.pdf` (S vs P, S vs K_paper·P). Optional second figure: `figures/e2_calib.pdf`.

- Model under test: S = K(AOL) · P, with K = 1/(a + b/AOL) (paper: a = 0.87, b = 24.67).
- Calibration (pointer chasing, 1–16 chains, 2 MB pages): S ≈ +50% for every MLP → K(AOL) is flat (fit R² = 0.04).
- Test set (11 GAPBS workloads): P alone r = 0.79; K_paper·P r = 0.17; our K·P r = 0.78.
- Anomaly: with 4 KB pages, page walks (82% of cycles) hid the slow tier at high MLP → huge pages required.
- Open point: urand pr (+114%) exceeds the latency ratio → likely bandwidth contention on the inter-socket link, not modelled by P or AOL.
- Takeaway: on remote NUMA, P is enough to rank workloads; the AOL correction does not transfer from the paper's platform.
