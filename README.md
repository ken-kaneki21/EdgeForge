# EdgeForge — research preview

Experimental local inference inspection and evidence tooling, not v0.1 or a production release. The exported Python modules cover Windows hardware inspection, CPU/GPU telemetry, resource safety checks, Ollama loopback transport, streaming and worker supervision, offline SQLite evidence staging and read-only GGUF v3 directory inspection. The Phase 0 llama.cpp experiment runner is not included; this package does not implement automatic placement tuning.

## Historical Phase 0 results

Hardware: Ryzen 5 5600H (6 cores/12 threads), 16 GiB dual-channel DDR4-3200, GTX 1650 4 GiB, Windows 11, external USB HDD for model/runtime. Runtime: llama.cpp b13171 (88405c1af), CUDA 12.4, Clang 22.1.8. Model: Huihui Qwen3.5-9B abliterated (modified) Q4_K_M checkpoint; upstream model family [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B). Weights and runtime binaries are not included; this project's MIT licence does not license third-party weights or runtimes.

| Requested GPU layers | Actual layers / 33 | Median decode tok/s | IQR tok/s |
|---|---:|---:|---:|
| 11 | 11 | 8.345 | 0.182 |
| 12 | 12 | 8.581 | 0.006 |
| 13 | 13 | 8.941 | 0.029 |
| 14 | 14 | 9.157 | 0.023 |
| auto | 11 | 8.380 | 0.131 |

14 layers gave +9.73% versus 11 and +9.28% versus automatic placement, with no additional hardware expenditure. Performance-qualified on this workload only, not quality-certified. Five distinct short prompts per configuration, 64 generated tokens, first request excluded, six threads, context 2048, batch 256, microbatch 128, temperature 0, seed 42, prompt cache disabled, RAM cache disabled. Fixed configuration order, uncontrolled OS cache (preceding model hash read), no controlled load-speed claim. The locked intended batch size was 512; actual 256 is a protocol deviation. One of five 14-layer completions differed from the corresponding 11-layer text. Sustained-performance hypothesis H07 remains unresolved; H09 JSON-shape proxy rejected for automatic quality routing. No universal speedup, numerical equivalence or quality certification. Historical private regression: 258/258, not the portable suite count.

See `examples/phase0_aggregate.json`, `examples/baseline_receipt.json`, `docs/CLAIMS.md` and `docs/ARCHITECTURE.md`. The aggregate receipt is a sanitised derivative; private raw logs and original archives are not redistributed. Independent full experimental reproduction is not supplied by this preview.

## Offline quickstart (Windows, Python 3.10)

From the repository root, using an already-installed Python 3.10:

```powershell
py -3.10 -m venv --without-pip .venv
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m edgeforge --help
.\.venv\Scripts\python.exe -B -m edgeforge inspect --help
.\.venv\Scripts\python.exe -B -m edgeforge.bench.ingest --source examples/synthetic --output local-output
```

Use `python -m edgeforge.gguf --help` for the read-only parser; supply an explicit existing local GGUF path to inspect it. Ingestion requires explicit source and output paths, which must not overlap. No dependency installation or model acquisition is needed for tests or synthetic staging. Real hardware inspection uses Windows facilities and optional NVIDIA tooling; local inference adapters require an independently configured loopback runtime. Unit tests use mocks, fixtures and local loopback test servers, not model inference. Do not infer live hardware or model validation from the unit suite.

Historical comparison reproduction specification: match the hardware, model and runtime identities in the receipt, actual settings above and the five prompts in the receipt, exclude first request, collect authoritative decode counts/durations and median/inclusive IQR. Preserve actual placement and safety telemetry; stop on safety violations. The original harness is private, so this is a protocol description, not a turnkey benchmark. No new runs are requested by this preview.
