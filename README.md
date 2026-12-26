# EdgeForge

Research tooling for running local LLMs well on weak consumer hardware. EdgeForge measures the hardware's limits, then chooses model size, GPU placement and thinking budget from those measurements, with a quality gate.

Testbed: Ryzen 5 5600H, 16 GiB DDR4-3200, GTX 1650 (4 GiB), Windows 11, llama.cpp b13171, Qwen3.5 Q4_K_M models.

## Key findings

- **The smaller model that fits in VRAM wins on throughput.** A 4B model fully on the GPU produced **6.24× more correct answers per hour** than a 9B model partly offloaded to the CPU (95% CI 5.57–7.12×). The cost is accuracy: **90% → 81%**. The drop is significant on GSM8K (−14 pp) and inconclusive on ARC-Challenge (−4 pp, CI −10 to +2).
- **GPU layer placement matters, but much less.** Moving the 9B from 11 to 14 GPU layers raised decode speed by **+10.7%** (replicated; the original measurement was +9.73%), and by **+11.4%** with the model locked in RAM. Independently measured memory bandwidths predict **8.0 of the 11.4 ms per token** saved; about 3.3 ms per token is unexplained. Locking the model in RAM did not shrink the gain, so paging from the USB drive is not a supported explanation.
- **Reruns are byte-identical, and a placement change rarely changes correctness.** Rerunning the 9B at 14 layers on the same 200 questions reproduced all 200 answers byte for byte. Running it at 11 layers instead changed the wording of 53% of answers but the correctness of 1 in 160 (0.6%), which sets the noise floor for later accuracy claims.
- **Forcing an answer when thinking runs out recovers some failures, unevenly.** Replaying 99 thinking traces cut off at a 1,024-token cap with a forced final answer recovered 36 of them, including 23 of 62 held-out traces (37%, 95% CI 26–50%). Twenty of those 23 came from one of four task families, and three different forcing texts produced identical answer text on 91 of 99 traces and identical correctness outcomes on 98 of 99 traces.
- **Token-probability shifts and accuracy gave different signals.** Quantizing part of the attention cache, or turning flash attention off, measurably shifted the 9B's token probabilities. A paired test on 200 questions found no statistically significant accuracy change, but it was too small to rule out losses of up to 3.6 points.
- **A rebuilt GPU library read prompts 2.25× as fast, and was not adopted.** On this GTX 1650, compiling llama.cpp to use its older Pascal GPU code raised prompt speed from 67.4 to 151.7 tokens/s and left generation speed unchanged. It also moved the model's token probabilities past the limits fixed before the run, so EdgeForge keeps the official build. Its accuracy has not been tested.
- **A thinking budget worked out from speed beat a fixed one on slower setups, but not thinking at all scored at least as high.** With limits of 30 s and 90 s, the derived budget gave 6.5 to 11 points more correct answers in time than a fixed budget on three slower setups. Most of that gain came from switching thinking off at 30 s. Averaged over both limits, no thinking scored 1 to 4 points above the derived budget on all four setups.
- **Thinking again after a doubtful answer cost more time than it was worth.** On 200 development questions, the 9B gave 1.79 correct answers per minute when it never thought. Even a perfect check, which sends only the wrong answers back for thinking, gave 1.47. It raised the number of correct answers from 174 to 180 but took 25% longer.
- **Measurement traps were caught and corrected.**
  - A 128-token generation cap made ARC accuracy look like 22% instead of 90%.
  - Strict JSON parsing marked 36 correct 4B answers wrong on one workload. That is an output-format compliance issue, not a capability gap.

![4B vs 9B: correct answers per hour and accuracy, with confidence intervals](docs/assets/headline.svg)

### Where the 6.24× comes from

| Factor | 4B vs 9B |
|---|---|
| Decode speed (median tok/s) | 42.03 vs 9.41 = **4.47×** |
| Answer length (GSM8K median tokens) | 178 vs 273 = **~1.5× shorter** |
| Accuracy | 81% vs 90% = **0.9×** |

The 4B wins mostly on speed, and partly by writing shorter answers. Choose the 9B when errors are costly, especially for multi-step arithmetic.

## Full results

### Placement baseline and replication

![Median decode throughput by GPU placement, with Q1–Q3 whiskers](docs/assets/placement.svg)

On a Ryzen 5 5600H, GTX 1650 (4 GiB) and 16 GiB DDR4-3200 laptop, moving from 11 to 14 GPU layers raised median decode throughput from 8.345 to 9.157 tokens/s (+9.73%) using a modified Huihui Qwen3.5-9B Q4_K_M model and llama.cpp b13171. That was 9.28% faster than automatic placement (8.380 tokens/s), with no additional hardware expenditure. This is a historical, hardware-specific result, not a quality certification or a universal speedup.

### Batch C — protocol v1.3

GSM8K and ARC-Challenge use the same 512-token generation cap, original prompts, strict final-line scoring and frozen items. A/C interleaved; B is a cross-session composite control (100 earlier GSM8K items plus new ARC items). Historical B-ARC at 128 is preserved separately. No final holdout was scored.

| Config | Dataset | Attempted / scheduled | Correct | Accuracy | Correct / resident hour | Cap-hit rate | Median TPS |
|---|---|---:|---:|---:|---:|---:|---:|
| A | gsm8k | 100/100 | 88 | 88.0% | 97.37 | 6.0% | 9.37 |
| A | arc | 100/100 | 92 | 92.0% | 135.60 | 3.0% | 9.46 |
| A | combined | 200/200 | 180 | 90.0% | 113.77 | 4.5% | 9.41 |
| B | gsm8k | 100/100 | 89 | 89.0% | 87.81 | 5.0% | 8.48 |
| B | arc | 60/100 | 54 | 90.0% | 120.23 | 3.3% | 8.56 |
| B | combined | 160/200 | 143 | 89.4% | 97.76 | 4.4% | 8.50 |
| C | gsm8k | 100/100 | 74 | 74.0% | 503.29 | 0.0% | 42.05 |
| C | arc | 100/100 | 88 | 88.0% | 1085.87 | 0.0% | 42.01 |
| C | combined | 200/200 | 162 | 81.0% | 710.29 | 0.0% | 42.03 |

| Primary comparison | Status | C/A rate ratio | Rate ratio 95% CI | C−A accuracy difference | Paired 95% CI |
|---|---|---:|---|---:|---|
| combined | PASS | 6.2435 | [5.5737, 7.1159] | -9.0% | [-0.1550, -0.0300] |
| gsm8k | PASS | 5.1685 | [4.3364, 6.1793] | -14.0% | [-0.2500, -0.0300] |
| arc | PASS | 8.0080 | [7.0980, 8.9132] | -4.0% | [-0.1000, 0.0200] |

Combined is the principal comparison. Incomplete workloads are descriptive, not confirmatory. Per-dataset intervals are not adjusted for multiple comparisons. All intervals are conditional on this single host and workload.

Historical B-ARC at 128: 22/100 strict correct (22.0%), 78 generation cap hits, 76 format failures. This is constrained-policy accuracy, not intrinsic model capability. It was not rescored.

H11 (reasoning-budget enforcement check) retained capability observation: 5/5 reasoning-budget exhaustion traces and nonempty post-reasoning outputs; only 2/5 complete `FINAL:` lines. No accuracy claim.

Zero observations are unavailable for efficiency, not a measured rate of zero. B mixed-session end-to-end efficiency is unavailable because the retained GSM8K observations shared startup overhead with historical ARC-128. All historical and new active expenditure remains charged to the original budgets.

See `examples/batch_c_aggregate.json` for coverage, resource measurements, cumulative budgets, Wilson intervals and paired bootstrap results. H09 remains a separate historical noncoding workload; coding excluded. No H14 or universal quality certification.


### Notes and limitations

Four manual placement conditions reproduced the historical ordering; 14 vs 11 layers improved median decode throughput by 10.69% (8.307 to 9.195 tokens/s), with 4/5 identical responses. Automatic placement remains uncertified (original overall replication status BLOCKED); its final logged 11/33 offload followed multiple fit probes, but is not a certified count. No output-identity or quality-preservation claim.

B is incomplete: 100 retained GSM8K + 60 new ARC = 160/200; 40 ARC items unattempted. Cumulative active accounting ended at 7200.158 s against the 7200 s ceiling (0.158 s overrun); no budget reset. B remains descriptive, not a full matched control.

4B shows lower strict output-format compliance on H09 (a separate 80-task historical workload). H09 is a separate, cross-session, strict-scored workload; coding excluded. Strict outcomes unchanged. The post-hoc wrapped-value diagnostic is separate from confirmatory scoring and does not enter the primary decision. See [the exploratory H09 diagnostic](docs/H09_EXPLORATORY.md).

Workload-aware selection is motivated by GSM8K (C−A accuracy −14 percentage points, paired 95% CI −25 to −3) versus ARC (−4 points, CI −10 to +2). These are conditional, unadjusted per-dataset intervals; ARC is not an equivalence test, and differing intervals do not establish a formal interaction.

Tuner safety input: C's minimum observed free VRAM was 353 MiB versus the 256 MiB stop threshold (97 MiB margin); not a guarantee of future safe placement. No H14 result or final holdout evaluation.

![Batch C accuracy, efficiency and decode throughput](docs/assets/batch_c.svg)

### Batch D: noise floor, placement decomposition and answer forcing

Pre-registered predictions (D-001) were committed and hashed before any run. Outcomes use SUPPORTED / NOT SUPPORTED / INCONCLUSIVE / BLOCKED; negative results are reported in full.

| Test | Result | Outcome |
|---|---|---|
| Noise floor: 9B@14 rerun, 200 Batch C items | 0/200 correctness changes (95% CI 0–1.9%); 0/200 wording changes | Descriptive |
| Noise floor: 9B@14 vs 9B@11, 160 matched items | 1/160 correctness changes (0.6%, CI 0.1–3.5%); 85/160 wording changes | Descriptive; floor 0.625% |
| Bytes moved, 11 → 14 layers | Layers 19–21, 385,355,264 B (367.5 MiB), matching the change in GPU model buffer; output head on the GPU at 11 layers | Confirmed |
| P1: effective bandwidth within the predicted range | CPU 33.8 GB/s (predicted 28–31); GPU 114.5 GB/s (predicted ≥110) | NOT SUPPORTED |
| P2: bandwidth model predicts the time saved | Predicted 8.02 ms/token; measured 11.36 ms/token (95% CI 9.90–12.52), 10 matched pairs | NOT SUPPORTED |
| P3: locking the model in RAM shrinks the gain below +9.7% | +11.4% (8.99 → 10.01 tokens/s) | NOT SUPPORTED |
| Fixed-length benchmark, 128 tokens | +9.5% from 11 to 14 layers | Descriptive |
| Answer forcing, held-out capped traces | 23/62 recovered (37%, CI 26–50%), 0 lost; exact McNemar, Holm-adjusted p = 7.2 × 10⁻⁷ | SUPPORTED |
| Turing no-tensor-core warning | Present in 4 Batch D logs (corrected 23 December 2026) | Descriptive; led to the rebuild test in Batch F |

![Batch D: measured time saved by moving three layers to the GPU vs the bandwidth prediction](docs/assets/batch_d.svg)

Hardware card: Ryzen 5 5600H, 16 GiB DDR4-3200 dual channel (51.2 GB/s theoretical peak), GTX 1650 laptop 4 GiB (Turing, no tensor cores; memory type not measured, 128 or 192 GB/s by specification), Windows 11, llama.cpp b13171, models on a USB hard drive.

Notes and limitations:

- Effective bandwidth is weight bytes read per token times tokens per second, not a hardware counter. CPU bandwidth came from the 9B fully on the CPU; GPU bandwidth came from the 4B fully on the GPU.
- The bandwidth and latency measurements come from separate sessions, which started 2.2 °C apart at idle.
- "Locked in RAM" means memory locking was requested, the runtime confirmed the lock mode in its log and reported no lock warnings in any of the 20 runs. It does not certify that every page stayed resident, and paging was measured only through system-wide counters. The result does not establish what causes the remaining ~3.3 ms; untested candidates include per-layer CPU work in the DeltaNet layers and transfer or synchronisation overhead.
- The 11.36 ms figure uses the runtime's reported decode rate, which this llama.cpp build computes over 63 of the 64 generated tokens; using all 64 tokens gives 11.19 ms (CI 9.75–12.33), with the same outcome.
- Answer forcing used a separate 80-task synthetic workload (H09), not GSM8K or ARC. Every held-out trace in the test had originally been wrong, so no losses were possible and the significance test only shows that recoveries occurred. Recovery was concentrated: 20/20 in one family on the held-out split but 2/10 in the same family on the development split, a difference not yet explained. Recovery exceeded the pre-registered 10–30% prior.
- Answer forcing ran on this one laptop, at 14 GPU layers, which is a different configuration from the one that originally produced the traces.
- Correction, 23 December 2026: this section first said the no-tensor-core warning was not found, and gave that as the reason for not running Batch F. That scan was fixed before the Batch D runs and covered three older archives, so it could not include the logs those runs produced. The warning is in four of them, and a direct check of the same llama.cpp build on this laptop printed it again. No other Batch D result changes. The warning alone does not show that a rebuild would be faster; Batch F tested that.

### Batch E: do probability shifts predict wrong answers?

KL divergence (KLD) measures how far a setting moves the model's token probabilities from a reference. Batch E asked whether it agrees with a direct accuracy test. The reference is the 9B with 11 layers on the GPU. The limits were set before any candidate was measured, from the difference between repeated reference runs.

**Step 1: KLD on 4,092 token positions**

| Change from the reference | Mean KLD (nats) | p99.9 KLD | Top token changed | Same as reference? |
|---|---:|---:|---:|---|
| 12 or 13 GPU layers | 0.000000 | 0.000052 | 0.024% | Yes |
| 14 GPU layers | 0.000096 | 0.002930 | 0.415% | No |
| Flash attention off | 0.004541 | 0.670462 | 0.733% | No |
| V cache at 8 bits (q8_0) | 0.006290 | 0.840897 | 0.831% | No |
| V cache at 4 bits (q4_0) | 0.016728 | 5.146478 | 1.515% | No |

**Step 2: accuracy of the three most different settings, on the same 200 questions**

The reference answered 173 of 200 correctly (86.5%).

| Setting | Correct | Lost / gained | Change (95% CI), points | Holm-adjusted p | Largest loss not ruled out | No loss above 0.625 points? |
|---|---:|---:|---|---:|---:|---|
| V cache at 4 bits | 176/200 | 2 / 5 | +1.5 (−3.3 to +6.2) | 0.91 | 3.6 points | INCONCLUSIVE |
| V cache at 8 bits | 177/200 | 1 / 5 | +2.0 (−2.5 to +6.3) | 0.66 | 2.8 points | INCONCLUSIVE |
| Flash attention off | 174/200 | 1 / 2 | +0.5 (−3.1 to +4.0) | 1.00 | 3.3 points | INCONCLUSIVE |

![Batch E: paired accuracy change for three settings, with 95% intervals that all include zero](docs/assets/batch_e.svg)

KLD flagged all three settings and the accuracy test found no significant change in any of them. With 200 questions this cannot show whether KLD is stricter than accuracy needs or the accuracy test missed a small loss.

**How EdgeForge will use this:** a setting inside the KLD limits is treated as the same as the reference for batched scoring. A setting outside them needs an accuracy test. It is not rejected on KLD alone.

Notes and limitations:

- The gains are not evidence of improvement. In 9 of the 12, the reference hit the 512-token limit before answering. Leaving out questions where either run hit the limit, lost / gained becomes 1 / 2, 0 / 1 and 1 / 0. This breakdown was made after seeing the results.
- All three comparisons share one reference run, so they are not independent.
- The 0.625-point test was expected to be inconclusive at this sample size. A significant result needed at least 7 changes in one direction and none in the other.
- KLD was measured in batches of 128 tokens, where llama.cpp moves CPU-layer work to the GPU. The match at 12 and 13 layers does not cover normal token-by-token generation, and 12, 13 and 14 layers were not tested for accuracy.
- Quantizing the V cache also forces flash attention on and turns on a rotation step in llama.cpp, so the effect is not due to bit width alone. Only 8 of the model's 32 layers have this cache. It shrank from 64 MiB to 41 MiB at 4 bits and 49 MiB at 8 bits.
- An NVIDIA just-in-time compiler library loaded partway through the 4-bit and flash-attention-off runs but was not seen in the others. Its effect is unknown.
- Several earlier attempts were stopped by safety checks or software faults before the accuracy run completed. No accuracy scores came from those attempts.
- One laptop, one modified 9B model, one seed and development questions only. The final holdout was not used.

### Batch F: is a build that uses older GPU code faster?

llama.cpp warns that the GTX 1650 has no tensor cores and suggests a build that uses its Pascal GPU code instead. Batch F built that version, replacing one file (`ggml-cuda.dll`) in the official b13171 release, and compared the two.

The rule was fixed before the run: adopt the rebuild only if it reads prompts at least 1.10× as fast **and** its token probabilities stay within Batch E's limits.

| Measure | Official build | Rebuild | Needed | Result |
|---|---:|---:|---:|---|
| Reading a 512-token prompt, median of 5 | 67.4 tokens/s | 151.7 tokens/s | at least 1.10× | 2.25×, pass |
| Generating 128 tokens, median of 5 | 9.64 tokens/s | 9.65 tokens/s | none | No clear change |
| Mean KLD (nats) | 0.000000 | 0.006426 | at most 0.000000 | Fail |
| p99.9 KLD (nats) | 0.000052 | 1.239707 | at most 0.000052 | Fail |
| Top token changed | 0.024% | 0.831% | at most 0.024% | Fail |

**Outcome: NOT ADOPTED.** All five pairs were between 2.248× and 2.253×, so the speed gain is consistent on this laptop. Later batches keep the official build.

Notes and limitations:

- This does not show that the rebuild gives worse answers. The KLD test asks whether the two builds behave the same, and accuracy was not measured. The shift is close to that of the 8-bit V cache in Batch E, where 200 questions showed no significant accuracy change, but that result cannot be carried over to this build.
- The shift is uneven. The median position moved by 0.000029 nats and the largest by 11.651606.
- The predictions were wrong. Prompt speed was expected to change by −10% to +35% and rose by 125%. All three KLD values for the rebuild were above their predicted ranges.
- The gain applies to reading prompts, so it matters for long inputs and little for short questions with long answers.
- Two build settings changed together and the file was compiled on this laptop, so the cause was not isolated.
- Speed was measured with 14 GPU layers and KLD with 11 (4,092 token positions), both on the 9B. The 4B was not tested.
- The checks before the run were scripted and were not independently reviewed. The results were recomputed from the raw logs afterwards by a separate reviewer, Claude, an AI model.
- One laptop, five pairs, one modified 9B model. The final holdout was not used.

### Batch G: does a thinking budget worked out from speed beat a fixed one?

A thinking budget limits how many tokens the model may think for before it must answer. A fixed budget chosen on one setup may be too long when the machine is slower. Batch G compared it with a budget derived from measured speed and the time limit, on 100 GSM8K questions with limits of 30 s and 90 s.

The fixed budgets, 64 tokens at 30 s and 256 at 90 s, were the best of 64, 128, 256 and 512 on separate development questions at the normal setup. The rule was fixed before the run: SUPPORTED if, on at least two of the three slower setups, derived gains at least 3 points over fixed and the whole 95% interval is above zero.

**Correct answers in time, out of 100**

| Setup | 30 s: fixed | 30 s: derived (0 tokens, no thinking) | 90 s: fixed | 90 s: derived | 90 s: no thinking |
|---|---:|---:|---:|---:|---:|
| R0, normal: 14 GPU layers, 6 threads | 31 | 44 | 89 | 86 (369 tokens) | 88 |
| R1: 8 GPU layers, 6 threads | 14 | 32 | 86 | 81 (295 tokens) | 89 |
| R2: 8 GPU layers, 4 threads | 18 | 35 | 81 | 83 (291 tokens) | 89 |
| R3: no GPU layers, 4 threads | 8 | 20 | 73 | 83 (163 tokens) | 88 |

**Difference in points, averaged over both limits (95% CI)**

| Setup | Derived minus fixed | Rule | Derived minus no thinking |
|---|---:|---|---:|
| R0 | +5.0 (−0.5 to +10.5) | Base setup | −1.0 (−4.0 to +1.5) |
| R1 | +6.5 (+1.0 to +12.0) | Pass | −4.0 (−7.5 to −1.0) |
| R2 | +9.5 (+4.0 to +15.0) | Pass | −3.0 (−6.0 to −0.5) |
| R3 | +11.0 (+5.5 to +16.5) | Pass | −2.5 (−5.5 to +0.5) |

**Outcome: SUPPORTED, on 3 of 3 slower setups.** The gain came mostly from not thinking at 30 s. Derived did not beat no thinking on any setup, and on R1 and R2 it was worse.

Notes and limitations:

- At 30 s the derived budget was 0 on every setup, so derived and no thinking are the same answers there. The normal setup gained 13 points at 30 s as well, so that gain is not specific to slower setups.
- At 90 s, where the derived budget was above 0, only R3 showed a clear gain over fixed: +10 points (CI +3 to +17). R1 changed by −5 (−10 to 0) and R2 by +2 (−3 to +7). At 90 s alone the same rule would not have been met. This breakdown explains the result and was not part of the rule.
- No thinking was a comparison and was not one of the fixed budgets to choose from. A fixed budget of 0 would have scored higher than derived on average on all four setups.
- Speed was steady during each 10-minute calibration but not always afterwards. The median speed in the scored run was 7.5% below the calibrated speed on R1 and 4.2% below on R3. The laptop dropped to a slower state for hours at a time, and the cause is unknown. On R1 this made the derived budget too long.
- The slower setups were only about 10–30% slower than the normal one, and R2 was not slower than R1. Larger slowdowns were not tested.
- One run was stopped from the keyboard during a calibration, before any scored question, and started again.
- Claude, an AI model, wrote the experiment code and later recomputed the results from the saved answers with separate code. Neither the review before the run nor this check was independent.
- One laptop, one modified 9B model, one seed and 100 questions, the same on every setup. The final holdout was not used.

### Batch H: is it worth thinking again when an answer looks doubtful?

The idea: answer quickly without thinking, check the answer, and think only if the check doubts it. Batch H asked whether this gives more correct answers per minute than never thinking, on 100 GSM8K and 100 ARC-Challenge development questions. The 9B ran with 14 GPU layers and a thinking budget of 96 tokens.

Two rules were fixed before the run. NOT SUPPORTED if the best check separates right from wrong answers with an AUROC below 0.65, or if a **perfect check**, which thinks again on every wrong answer and no right one, gives no more correct answers per minute than never thinking.

| Policy | Correct of 200 | Minutes | Correct per minute |
|---|---:|---:|---:|
| Never think | 174 | 97.4 | 1.79 |
| Perfect check (not possible in practice) | 180 | 122.1 | 1.47 |
| Always think | 167 | 138.9 | 1.20 |
| Check: token probability of the final answer | 177 | 113.1 | 1.56 |
| Check: two drafts must agree | 174 | 134.4 | 1.30 |
| Check: both | 174 | 134.4 | 1.30 |
| Random questions, as often as the two-draft check | 173.4 | 109.1 | 1.59 |

**Outcome: NOT SUPPORTED, stopped on the development questions.** The perfect check was 0.31 correct answers per minute below never thinking (95% CI 0.23 to 0.38 below). Thinking again took 57 s on average and fixed 6 of the 26 wrong answers. Even if it had fixed all 26, the rate would have been 1.64.

**How well each check separated right from wrong answers**

| Check | AUROC (95% CI) | Readable answers only |
|---|---:|---:|
| Token probability | 0.877 (0.784–0.949) | 0.710 |
| Two drafts | 0.897 (0.819–0.962) | 0.766 |
| Both | 0.877 (0.766–0.964) | 0.716 |

AUROC is the chance that a right answer gets a higher score than a wrong one; 0.5 is guessing. All three passed the 0.65 limit, but much of that came from answers with no readable final value, which are easy to spot.

Notes and limitations:

- The original plan was to test this on the final holdout. After Batch G's timings suggested that even a perfect check would lose, the plan was changed, before this run, to try the development questions first. The final holdout was not opened.
- Development questions are weaker evidence than the holdout. The stop rule is strong evidence but not a proof, because a perfect check does not know which answers thinking will fix. A check that did know would have thought again once and gained less than 0.1%.
- The thresholds were chosen and measured on the same questions, so the rates for the checks are too optimistic. Every chosen threshold was "never think again" for readable answers, so those rows show only what rethinking unreadable answers costs.
- The readable-only column was added after seeing the results. It rests on 10 or 11 wrong answers.
- The two-draft check is adapted from [DART](https://arxiv.org/abs/2606.23181), with a first draft at temperature 0. It ran on GSM8K only. On ARC, every check uses the token probability.
- Two drafts running together changed the answers. With the same settings, the first draft matched the answer given alone word for word on 27 of 100 GSM8K questions, and 7 of 100 changed between right and wrong.
- 13 of the 26 wrong quick answers hit the 512-token limit. Thinking all the time scored lower than never thinking here, with one short budget of 96 tokens. Other budgets were not tested.
- Two of the four predictions were right: the outcome and the never-think rate. The perfect check lost more than predicted, and the best AUROC was higher than predicted.
- ChatGPT wrote most of the experiment code and reviewed it before the run. Claude, another AI model, wrote the plan, the stop rule, the predictions and some helper code, and later recomputed the results from the saved answers with separate code. Neither review was independent.
- One laptop, one modified 9B model, one seed and one run.

## Interpretation

Generating text one token at a time is usually limited by memory bandwidth, because every weight is read once per token.

- Moving 11→14 layers shifts layers 19–21, 367.5 MiB of weights, from system RAM to VRAM (confirmed from the runtime's buffer report in Batch D).
- Before Batch D, assumed bandwidths (38.4/96 GB/s) predicted **+5.7%**, and per-tensor accounting **+6.57%**, against a measured **+9.73%** (replicated at **+10.69%**).
- Batch D measured the bandwidths instead: **33.8 GB/s** effective on the CPU and **114.5 GB/s** on the GPU. With those, the model predicts **8.0 ms per token** saved.
- The measured saving, with the model locked in RAM, is **11.4 ms per token** (95% CI 9.9–12.5).

Measured bandwidths explain about 70% of the saving. Locking the model in RAM did not shrink the gain, so paging from the USB drive is not a supported explanation for the remaining ~3.3 ms per token. It is an open question, not a claim.

## Quickstart

Windows, Python 3.10, one NVIDIA GPU with `nvidia-smi`, AC power and an independently acquired local llama-server executable and GGUF model. No package dependencies or downloads are required for the tests. From the repository root:

```powershell
py -3.10 -m venv --without-pip .venv
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m edgeforge inspect
.\.venv\Scripts\python.exe -B -m edgeforge bench placement --help
```

To **explicitly run inference**, substitute your own existing local paths and use a new evidence directory:

```powershell
.\.venv\Scripts\python.exe -B -m edgeforge bench placement --server .\runtime\llama-server.exe --model .\models\model.gguf --layers 11,12,13,14,auto --out local-output/placement
```

The benchmark inventories GGUF, records hashes and runs an owned loopback server with resource guards and raw evidence.
Keep outputs private; verify reported placement and optional `--expect-sha model=SHA256` / `server=SHA256` before interpreting results.

| Placement benchmark defaults | Value |
|---|---|
| Threads / context | 6 / 2048 |
| Batch / microbatch | 256 / 128 |
| Resident prompts / output | 5 distinct / 64 tokens |
| Sampling | seed 42, temperature 0 |
| Prompt / RAM cache | disabled |
| Safety | 8 GiB RAM, 2800 MiB VRAM preflight; stop below 2 GiB RAM or 256 MiB VRAM, or at 85 C; AC required |

To reproduce the SVG charts from committed aggregate JSON, run `python scripts/plot_placement.py` and `python scripts/plot_batch_c.py`. Both use only the Python standard library; no development dependency or downloads are required.

## Limitations

- Five short, distinct prompts per configuration on one machine; fixed order and uncontrolled OS cache. No controlled model-load comparison or sustained performance claim.
- One of five responses at 14 layers differed from the corresponding 11-layer response; faster does not mean equally correct.
- Hardware, model and runtime versions matter. The historical model is a modified checkpoint of [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B); weights and runtime binaries are not distributed or covered by this project's MIT licence.
- Research preview, not a production release. The GGUF parser supports a limited set of encodings. The portable runner changes some operational controls and is not a byte-identical copy of the historical harness.

## Roadmap

- Reasoning budgets and quality-aware inference policies.
- Small versus large models at equal time budgets.
- Weaker-hardware emulation with explicitly measured limitations.
- An automatic placement tuner with resource and quality gates.

See [claims and evidence](docs/CLAIMS.md), [research log](docs/RESEARCH_LOG.md), and [architecture](docs/ARCHITECTURE.md).

Full plan: [docs/PLAN.md](docs/PLAN.md) · Backlog: [docs/BACKLOG.md](docs/BACKLOG.md)
