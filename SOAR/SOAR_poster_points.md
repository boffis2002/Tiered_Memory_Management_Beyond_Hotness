# SOAR — poster points

**Question:** Does profile-guided object placement (Soar) beat first-touch and hotness on a stock-kernel NUMA machine?

**Setup:** Haswell 2-socket, slow tier = remote node (~1.5× latency). Authors' Soar pipeline ported (4 bugs fixed in the placement library, plus object splitting to fill the DRAM to capacity). Budgets of 10–90% of the footprint in DRAM, filled in three orders: Soar score, hotness (misses/byte), first-touch (allocation order).

**Results**
- **Soar ≫ NoTier (reproduced):** at 10% DRAM, Soar recovers **68–91%** of the slow-tier gap on bc and pr; first-touch recovers **2–12%**.
- **bc-urand, 90% remote:** Soar runs at **+19.4%** slowdown; the paper reports < 20%.
- **Sweep (bc-urand, DRAM 10→90%, filled to capacity):** Soar +17.9% → +5.3% (30%) → −0.5% (90%); first-touch stays at +64–75% up to 70% DRAM. Figure `figures/soar_e3.pdf`.
- **Soar vs hotness on GAPBS: tie.** Same objects in all 5 workloads; the one difference (pr-urand) gives equal times (2.861 vs 2.869 s).
- **Soar vs hotness on twoarr: Soar wins.** A has 76% of the misses, B (pointer chasing) loses more time per access → Cold-on-DRAM is **18.7% faster** than Hot-on-DRAM (paper: 34%).
- The win comes from **stall attribution per object**, not from K(AOL): the P-only score ranks the same way (consistent with E2, where K is flat).

**Limits:** sssp recovers only 29%: memory-controller counters show 21% of its DRAM reads are remote, but PEBS sees only 11% on the slow objects (prefetched streams are invisible); 4 GB objects don't fit; NoTier approximated per object; no kernel tiering baselines, no Alto (shared machine).

**Figures:** `figures/soar_gapbs.pdf`, `figures/soar_e3.pdf`, `figures/soar_twoarr.pdf`
