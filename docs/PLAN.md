# EdgeForge — Working plan to v0.1 (15 Apr 2027)

- **Authority:** ADR-011 (frozen plan v1.0.2 + amendments A1–A8). This file is the working schedule.
- **Baseline:** Batch C closed at R3-009 (public 4d97de8, CI SUCCESS).

### 7. REMAINING WORK — full path to v0.1

Weights are a rough share of total v0.1 effort. **Done ≈ 23%.**

| # | Step | What | Due | Weight | Status |
|---|---|---|---|---|---|
| 1 | Step 276 / R3-009 | Push 4d97de8, verify CI and SVGs, record | now | 1% | Approved |
| 2 | Plan commit | ADR-011 + `docs/PLAN.md` (frozen v1.0.2 + amendments §5) + `docs/BACKLOG.md` (incl. v0.2 section) | this week | 1% | Next |
| 3 | Phase 0 freeze | Phase 0 report final, tag | 29 Dec | 1% | — |
| 4 | **Batch D** | N3 noise floor; puzzle tests 1–3 + R1–R3; N1 answer forcing (99 capped H09 traces, 3 forcing texts, McNemar on holdout part); N10 log check | 5 Jan | 9% | — |
| 5 | **Batch E** | N2 gate: KLD (mean, p99.9) + top-1 flip vs 9B@11 reference; candidates 12/13/14 layers, KV q8_0/q4_0, FA on/off; paired accuracy on 3 most divergent; thresholds from D | 14 Jan | 6% | — |
| 6 | **Batch F** | Conditional Turing rebuild (only if N10 warning present); adopt if pp ≥ +10% and no KLD increase | 19 Jan | 3% | — |
| 7 | **Batch G** | H11 deadline-derived budget; rungs R0–R3; deadlines 30/90 s; 100 BATCH-C GSM8K; kill unless ≥ max(3 pts, noise floor) on ≥2/3 slower rungs | 7 Feb | 9% | — |
| 8 | **P1/P2** | EdgeForge Pad: Xbox (XInput ctypes) then Wii Remote (HID; BLOCKED if pairing fails in 1 evening) | 21 Feb | 6% | — |
| 9 | **W1** | Lovable dashboard skeleton with Batch C/D aggregates pinned to a tag | 28 Feb | 5% | — |
| 10 | **Batch H** | H12 single-model cascade on FINAL HOLDOUT 400: always-no-think, always-think, random, logprob, DART (GSM8K only, stdlib reimplementation), combined; kill if DEV AUROC < 0.65 | 7 Mar | 11% | — |
| 11 | **Batch I** | H14 equal-time frontier: 16 cells on FINAL HOLDOUT GSM8K 200; deadlines 15/30/60/120 s | 21 Mar | 11% | — |
| 12 | **Batch J** | H13a probe/rewind cost (re-prefill, slot save/restore; in-memory only if F installed toolchain) | 28 Mar | 4% | — |
| 13 | **Batch K** | N4 performance model (≤5% median error, one retry); `tune`; 100-pair human blind rating with the Pad | 8 Apr | 10% | — |
| 14 | **Batch L** | v0.1 release: package, REPORT.md, README, video, blog, W2 dashboard refresh, independent quickstart test | **15 Apr 2027** | 5% | — |

**Dependency rules (unchanged):**
- G NOT SUPPORTED → H and I use the best fixed DEV budget.
- F BLOCKED or not adopted → stock binary.
- P2 BLOCKED → Xbox takes its roles.
- H NOT SUPPORTED → `tune` ships without escalation.
- N4 fails → `tune` uses measured cells only.

**Calendar constraints:**
- Runs are scheduled around the owner's availability, with no runs on planned exam days.
- Long runs go overnight with the watchdog.

### 6. Insights from the offline review (to apply)

#### 6.1 The bandwidth puzzle in milliseconds (use ms, not %)

| | ms/token at 14 layers | Saved vs 11 (120.3 ms) | Per block |
|---|---|---|---|
| Simple model (+5.7%) | 113.8 | 6.5 ms | 2.2 ms |
| Refined accounting (+6.57%) | 112.9 | 7.4 ms | 2.5 ms |
| Measured (replication +10.7%) | 108.7 | 11.6 ms | 3.9 ms |

- Per-step savings: 4.06, 3.92 and 3.66 ms.
- The refined model explains **about 64%** of the measured saving. About 4.2 ms/token (≈1.4 ms per block) is unexplained.
- Assumption to check: `-ngl N` offloads the *last* N blocks, so 11→14 moves blocks 18–20. Confirm in the load log, along with whether the output head is on the GPU.
- Honest chronology: the bandwidth model was built **after** the first measurement. The replication came after the model. From Batch D on, **commit predictions before the run** that tests them.

**Candidate explanations, mapped to Batch D tests:**

| ID | Explanation | Where tested |
|---|---|---|
| E1 | CPU kernels reach less effective bandwidth than assumed (dequant + AVX2) | D test 2 (`-ngl 0` CPU-only) |
| E3 | GPU effective bandwidth / memory type / memory clock behaviour | D test 2 (4B full-GPU; nvidia-smi memory type) |
| E4 | The moved blocks are not average (Q6_K tensors, layer type) | D test 1 (GGUF inventory for `blk.18–20`; CUDA buffer-size difference) |
| E6 | mmap paging from the USB HDD | D test 3 (`--mlock`, hard faults/s) |
| E7 | Different tokens and contexts per config (greedy flips change lengths) | D refinement R1 |
| E8 | Drift, run order, background load | D N3 + ABAB interleaving + R2 logging |
| E2 | Non-weight CPU work in hybrid DeltaNet layers (small ops, barriers) | **Backlog** (needs profiling tools) |
| E5 | Shared CPU/GPU power and thermal budget changing boost clocks | Partly via R2 logging; full test in **backlog** |

**Expected public line after D:** a decomposition of the ≈11.6 ms saving into bytes, CPU efficiency, artifacts and the unexplained remainder.

#### 6.2 Batch D measurement refinements (allowed: they don't change what is measured)

- **R1 — fixed-length generation for speed comparisons.** In addition to the planned runs, measure 11 vs 14 with `llama-bench -n 128 -r 5` (same prompt, fixed tokens). This removes the different-length confound.
- **R2 — hardware-state logging during speed runs.** `nvidia-smi --query-gpu=clocks.gr,clocks.mem,pstate,power.draw,temperature.gpu --format=csv -lms 500` running alongside, plus RAM and page-fault counters already planned. Stdlib + nvidia-smi only; no new install.
- **R3 — CUDA buffer-size difference.** Read "CUDA0 model buffer size" from the load log at 11 and at 14 layers; that is the exact bytes moved. Cross-check against the GGUF inventory.
- **R4 — report per-model parse-failure and cap-hit rates** in every future accuracy table (already true for Batch C; make it a protocol rule).
- **R5 — multiplicity note.** Two dataset-level tests mean a Bonferroni check at 97.5%. Report whether GSM8K's −14 pp still excludes 0 at 97.5% (descriptive, in the report).

#### 6.3 Red-team items and their status

| Risk | Status / answer |
|---|---|
| Strict scoring may hide format errors in 4B vs 9B | Answered: 9B had more format failures and cap hits; gap is if anything understated |
| Generation settings parity | Same caps, thinking off, same template; cap hits 9 vs 0 disclosed |
| Thesis outruns evidence (tuner not built) | Say: "harness + three findings; joint tuner is Batches H–K" |
| Correct answers/hour rewards brevity | Publish the decomposition (§4) |
| 9.20 vs 9.4 tok/s | Different workloads (sweep vs evaluation); quote each with its conditions |
| No noise floor | Batch D N3 |
| Small n, multiplicity | Claim only large effects; ARC inconclusive; R5 |
| Quantised comparison (4B-Q4 vs 9B-Q4) | Batch E Q8_0/KLD reference partially addresses; state scope |
| CI ignores timing noise | Note in report; two-level bootstrap = backlog |
| Contamination | Relative claims only; state "on these benchmarks" |
| Licensing | Re-check Qwen, GSM8K (MIT), ARC (CC BY-SA 4.0) before publishing outputs |
