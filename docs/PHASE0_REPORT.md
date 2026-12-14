# Phase 0 — research report (C-001 v1.2)

Reference: Ryzen 5 5600H, GTX 1650 4 GiB, 16 GiB DDR4-3200, Windows, llama.cpp b13171. Existing HDD-only experiment storage; OS cache uncontrolled. CPU theoretical memory bandwidth 51.2 GB/s; assumed effective CPU/GPU values 38.4/96 GB/s are not measured.

Historical placement (5 distinct prompts/config): 11 = 8.345, 12 = 8.581, 13 = 8.941, 14 = 9.157, automatic = 8.380 decode tok/s; historical 14 vs 11 +9.73%, vs auto +9.28%; 1/5 outputs differed at 14. No fidelity certification. H07 unresolved; H09 routing proxy rejected. B3 historical tests 190, not new model quality evidence.

## Batch C results

C-001 v1.2: thinking off, matched GSM8K and ARC-Challenge tasks; correct answers per **resident request hour** is primary. Startup is reported separately.

| Config | Attempted / 200 | Accuracy (attempted) | Correct / resident hour | Correct / end-to-end hour | Startup (s) |
|---|---:|---:|---:|---:|---:|
| 9B / 14 (blocked/partial) | 0 / 200 | — | — | 0.00 | 0.00 |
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
H11 capability: PASS; no accuracy scoring, H11/H12/H14 not tested as hypotheses.
Chart: BLOCKED.

## Limits and provenance

Pinned dataset identities, exact source bytes, SHA256 and licences: `../examples/batch_c_aggregate.json`. GSM8K (OpenAI, MIT), ARC-Challenge (AI2, CC BY-SA 4.0). Selected quantization by mradermacher from Huihui abliterated Qwen3.5-4B (Apache-2.0 declared). No dataset redistribution or model weights. No guarantee of pretraining independence. DEV/BATCH-C/FINAL HOLDOUT split before scoring; final holdout not used.

Per-tensor accounting uses actual GGUF payload sizes and runtime layer assignments, not profiled memory reads. CPU-mapped/GPU allocation sizes, tied/untied embeddings, kernel overhead, effective bandwidth, synchronization, KV and recurrent state can differ. Unknown mappings remain unresolved.

See `CLAIMS.md` for evidence mapping. Public aggregates exclude raw task text, reference answers, responses, absolute paths and private source history. No new hardware, dependencies, or runtime downloads.
