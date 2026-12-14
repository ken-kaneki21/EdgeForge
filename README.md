# EdgeForge

Research tooling for running local LLMs well on weak consumer hardware. EdgeForge measures the hardware's limits, then chooses model size, GPU placement and thinking budget from those measurements, with a quality gate.

Testbed: Ryzen 5 5600H, 16 GiB DDR4-3200, GTX 1650 (4 GiB), Windows 11, llama.cpp b13171, Qwen3.5 Q4_K_M models.

## Key findings

- **The smaller model that fits in VRAM wins on throughput.** A 4B model fully on the GPU produced **6.24× more correct answers per hour** than a 9B model partly offloaded to the CPU (95% CI 5.57–7.12×). The cost is accuracy: **90% → 81%**. The drop is significant on GSM8K (−14 pp) and inconclusive on ARC-Challenge (−4 pp, CI −10 to +2).
- **GPU layer placement matters, but much less.** Moving the 9B from 11 to 14 GPU layers raised decode speed by **+10.7%** (replicated; the original measurement was +9.73%). A memory-bandwidth model explains about two-thirds of the gain; the rest is under investigation.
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

## Interpretation

Generating text one token at a time is usually limited by memory bandwidth, because every weight is read once per token.

- Moving 11→14 layers shifted about 367.5 MiB of weights from system RAM to VRAM.
- A simple bandwidth model (assumed 38.4/96 GB/s) predicts **+5.7%**.
- Per-tensor accounting refines this to **+6.57%**.
- The measured gain is **+9.73%**, replicated at **+10.69%**.

The model explains about two-thirds of the measured time saving. Batch D tests the remaining candidates: real CPU and GPU bandwidth, per-layer differences, paging from the USB drive (`--mlock`), and fixed-length runs. Until then the gap is an open question, not a claim.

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
