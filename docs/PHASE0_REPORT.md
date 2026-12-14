# Phase 0 — research report (C-001 v1.2)

Reference: Ryzen 5 5600H, GTX 1650 4 GiB, 16 GiB DDR4-3200, Windows, llama.cpp b13171. Existing HDD-only experiment storage; OS cache uncontrolled. CPU theoretical memory bandwidth 51.2 GB/s; assumed effective CPU/GPU values 38.4/96 GB/s are not measured.

Historical placement (5 distinct prompts/config): 11 = 8.345, 12 = 8.581, 13 = 8.941, 14 = 9.157, automatic = 8.380 decode tok/s; historical 14 vs 11 +9.73%, vs auto +9.28%; 1/5 outputs differed at 14. No fidelity certification. H07 unresolved; H09 routing proxy rejected. B3 historical tests 190, not new model quality evidence.

## Batch C results

C-001 v1.2: thinking off, matched GSM8K and ARC-Challenge tasks; correct answers per **resident request hour** is primary. Startup is reported separately.

| Config | Attempted / 200 | Accuracy (attempted) | Correct / resident hour | Correct / end-to-end hour | Startup (s) |
|---|---:|---:|---:|---:|---:|
| 9B / 14 (blocked/partial) | 0 / 200 | — | — | — | 0.00 |
| 9B / 11 | 200 / 200 | 55.5% | 75.59 | 72.97 | 132.26 |
| 4B / safe (blocked/partial) | 0 / 200 | — | — | — | 0.00 |

Primary comparison **BLOCKED**: required complete valid A/C workloads were not established. Partial observations are descriptive only.

Public placement-tool replication: BLOCKED or incomplete. Historical +9.73% is not a newly reproduced result.
Embedding-excluded dense weight-read arithmetic predicts +6.57% historical gain at assumed 38.4/96 GB/s. The remaining gap is unresolved; tensor layer assignment is not measured memory traffic.

No universal quality certification or H14 conclusion. See [Phase 0 report](PHASE0_REPORT.md) and [claims](CLAIMS.md).


## Batch C per-dataset results

| Config | Dataset | Attempts | Correct | Accuracy | Cap-hit rate | Context truncations | Decode TPS median / IQR |
|---|---|---:|---:|---:|---:|---:|---:|
| A | gsm8k | 0 | 0 | — | — | 0 | — / — |
| A | arc | 0 | 0 | — | — | 0 | — / — |
| B | gsm8k | 100 | 89 | 89.0% | 5.0% | 0 | 8.482 / 0.131 |
| B | arc | 100 | 22 | 22.0% | 78.0% | 0 | 8.717 / 0.069 |
| C | gsm8k | 0 | 0 | — | — | 0 | — / — |
| C | arc | 0 | 0 | — | — | 0 | — / — |

Wilson intervals, paired bootstrap, resident cutoff, startup/load, active wall-clock, resource peaks, paging samples, coverage and truncation details are in `../examples/batch_c_aggregate.json`. CPU temperature remains unavailable. Observed resource peaks are periodic samples, not continuous maxima.

## Supporting results

| Stage | Status |
|---|---|
| interrupted_verification | PASS |
| private_preflight | PASS |
| public_base | PASS |
| runtime_pin | PASS |
| reference_9b | PASS |
| acquire_4b | PASS |
| acquire_gsm8k | PASS |
| acquire_arc | PASS |
| split_gsm8k | PASS |
| split_arc | PASS |
| freeze_split | PASS |
| placement_replication | BLOCKED |
| tensor_accounting | PASS |
| fit_4b | BLOCKED |
| main_prepare | PASS |
| main_block_01_A | BLOCKED |
| main_block_01_B | PASS |
| main_block_02_B | PASS |
| main_block_03_B | PASS |
| main_block_04_B | PASS |
| main_block_05_B | PASS |
| main_block_06_B | PASS |
| main_block_07_B | PASS |
| main_block_08_B | PASS |
| main_block_09_B | PASS |
| main_block_10_B | PASS |
| batch_c_comparison | BLOCKED |
| historical_h09_A | PASS |
| historical_h09_C | BLOCKED |
| h11_capability | PASS |
| historical_h09 | BLOCKED |
| comparison_chart | BLOCKED |

4B fit: BLOCKED; selected requested layers: None. Highest eligible safe placement is not a demonstrated speed optimum.
Historical H09: BLOCKED; A/C only, 30-minute active budgets, no coding execution. Separate historical metric.
H11 capability: PASS (5/5 nonempty post-reasoning outputs; 2/5 complete FINAL lines); no accuracy scoring, H11/H12/H14 not tested as hypotheses.
Chart: BLOCKED.

## Limits and provenance

Pinned dataset identities, exact source bytes, SHA256 and licences: `../examples/batch_c_v12_aggregate.json` and `../examples/batch_c_aggregate.json`. GSM8K (OpenAI, MIT), ARC-Challenge (AI2, CC BY-SA 4.0). Selected quantization by mradermacher from Huihui abliterated Qwen3.5-4B (Apache-2.0 declared). No dataset redistribution or model weights. No guarantee of pretraining independence. DEV/BATCH-C/FINAL HOLDOUT split before scoring; final holdout not used.

Per-tensor accounting uses actual GGUF payload sizes and runtime layer assignments, not profiled memory reads. CPU-mapped/GPU allocation sizes, tied/untied embeddings, kernel overhead, effective bandwidth, synchronization, KV and recurrent state can differ. Unknown mappings remain unresolved.

See `CLAIMS.md` for evidence mapping. Public aggregates exclude raw task text, reference answers, responses, absolute paths and private source history. No new hardware, dependencies, or runtime downloads.

## Batch C — protocol v1.3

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

H11 retained capability observation: 5/5 reasoning-budget exhaustion traces and nonempty post-reasoning outputs; only 2/5 complete `FINAL:` lines. No accuracy claim.

Zero observations are unavailable for efficiency, not a measured rate of zero. B mixed-session end-to-end efficiency is unavailable because the retained GSM8K observations shared startup overhead with historical ARC-128. All historical and new active expenditure remains charged to the original budgets.

See `examples/batch_c_aggregate.json` for coverage, resource measurements, cumulative budgets, Wilson intervals and paired bootstrap results. H09 remains a separate historical noncoding workload; coding excluded. No H14 or universal quality certification.

### R3-008 offline audit corrections

Four manual placement conditions reproduced the historical ordering; 14 vs 11 layers improved median decode throughput by 10.69% (8.307 to 9.195 tokens/s), with 4/5 identical responses. Automatic placement remains uncertified (original overall replication status BLOCKED); its final logged 11/33 offload followed multiple fit probes, but is not a certified count. No output-identity or quality-preservation claim.

B is incomplete: 100 retained GSM8K + 60 new ARC = 160/200; 40 ARC items unattempted. Cumulative active accounting ended at 7200.158 s against the 7200 s ceiling (0.158 s overrun); no budget reset. B remains descriptive, not a full matched control.

4B shows lower strict output-format compliance on H09. H09 is a separate, cross-session, strict-scored workload; coding excluded. Strict outcomes unchanged. The post-hoc wrapped-value diagnostic is separate from confirmatory scoring and does not enter the primary decision. See [the exploratory H09 diagnostic](H09_EXPLORATORY.md).

Workload-aware selection is motivated by GSM8K (C−A accuracy −14 percentage points, paired 95% CI −25 to −3) versus ARC (−4 points, CI −10 to +2). These are conditional, unadjusted per-dataset intervals; ARC is not an equivalence test, and differing intervals do not establish a formal interaction.

Tuner safety input: C's minimum observed free VRAM was 353 MiB versus the 256 MiB stop threshold (97 MiB margin); not a guarantee of future safe placement. No H14 result or final holdout evaluation.
