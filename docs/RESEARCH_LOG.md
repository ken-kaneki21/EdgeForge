# Research log (sanitised)

Historical Phase 0: see `examples/baseline_receipt.json` for model/runtime identity and actual protocol. The locked intended batch was 512; actual 256 was a deviation. Fixed configuration order and uncontrolled OS cache following the model hash read limit causal interpretation. The benchmark was performance-qualified only; no numerical equivalence, quality certification, or sustained performance result. H07 remains unresolved (sampler gate missed); H09 JSON-shape proxy was rejected for automatic routing (40 wrong fast holdout answers passed). Historical private regression 258/258 is not the portable suite count. Private raw logs and governance ledger are not distributed.

B3 adds a portable derivative of the historical runner, not a fresh experiment. Runtime executable and model hashes are recorded; optional expected hashes replace machine-specific pins. AC power required; single NVIDIA GPU, Windows only. Operational changes include an OS-selected loopback port, bounded request polling, redirect rejection, response size limits, process cleanup and explicit placement-mismatch detection. The portable runner writes an output directory rather than creating an archive automatically. Actual placement review remains mandatory. The chart adds Q1/Q3 derived from the five existing resident responses per configuration in the historical baseline archive identified by `examples/baseline_receipt.json`; existing medians/IQR are unchanged. The bandwidth model uses assumed, not measured, bandwidths. Active-byte accounting and the difference between predicted and observed gain remain unresolved. No automatic tuner implemented.

The historical 11-layer logs report CPU_Mapped/CUDA0 model buffers of 3298.23/2057.68 MiB, and the 14-layer logs report 2930.72/2425.19 MiB. Both differences are 367.51 MiB. At assumed 38.4/96 GB/s, the two-buffer model gives about 112.6 ms/token versus 106.5 ms/token (~+5.7% throughput). The CPU buffer includes input embeddings, not all of which are read for every token. This is arithmetic on reported allocation sizes, not a measurement of bandwidth or proof of causality.

## Batch C and ADR-010

Continuous research calendar with lighter February. H14: joint model size/placement/reasoning-budget policy vs strongest single-knob policy at equal wall-clock; final holdout reserved. Downward capacity/thread emulation is future work, not executed. One primary question per batch; audits limited to artifact hashes and claims. C-001 v1.2 preserves v1.1 resident efficiency, end-to-end including startup, 512/128 caps, H09 A/C only; ARC duplicate groups resolved before scoring, GSM8K split bytes unchanged. Supervision repaired after an interrupted preflight; no new downloads. Negative or blocked results retained. H11 is a capability gate only.

## C-001 v1.3 — continuation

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
