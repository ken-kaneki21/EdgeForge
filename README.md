# EdgeForge

Research tooling for understanding and improving local LLM inference on consumer hardware.

![Median decode throughput by GPU placement, with Q1–Q3 whiskers](docs/assets/placement.png)

On a Ryzen 5 5600H, GTX 1650 (4 GiB) and 16 GiB DDR4-3200 laptop, moving from 11 to 14 GPU layers raised median decode throughput from 8.345 to 9.157 tokens/s (+9.73%) using a modified Huihui Qwen3.5-9B Q4_K_M model and llama.cpp b13171. That was 9.28% faster than automatic placement (8.380 tokens/s), with no additional hardware expenditure. This is a historical, hardware-specific result, not a quality certification or a universal speedup.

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

No universal quality certification or H14 conclusion. See [Phase 0 report](docs/PHASE0_REPORT.md) and [claims](docs/CLAIMS.md).

## Why it works

Autoregressive decoding often runs into memory bandwidth limits because weights must be read for each token. In this experiment about 367.5 MiB of model weights were shifted from CPU to GPU placement (as indicated by model buffer sizes); a simple bandwidth model using assumed CPU/GPU bandwidths of 38.4/96 GB/s predicts roughly +5.7%, versus the measured +9.7%. The gap is an open question: active weights, embeddings, effective bandwidth and other overheads were not isolated; the experiment does not establish a measured bandwidth bottleneck.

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

To reproduce the chart only, use an existing development environment with matplotlib installed: `python scripts/plot_placement.py`. Matplotlib is optional and listed in `requirements-dev.txt`; it is not required for the package or CI.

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
