# EdgeForge — Backlog (not executed before v0.1, 15 Apr 2027)

New ideas are recorded here and **not executed** before v0.1. Anything needs a new ADR after v0.1.

## A. Post-v0.1 research items (frozen plan §5)

- N5 tensor-class `-ot` placement
- N7/H13b probe-free early exit
- N8 batched voting
- N9 n-gram speculation
- MTP drafting
- non-hybrid control model
- expanded 300-task suite (Reasoning Gym, IFEval, BBH, MATH-500)
- Q8_0/Q6_K fidelity reference beyond Batch E's KLD reference
- B3 concurrent CPU+GPU split
- multi-PC cluster
- custom kernels
- Wii console / Homebrew integration

## B. Added 14 Dec 2026 (offline review)

- **E2 — hybrid-layer CPU overhead.** Profile non-weight CPU work in Gated DeltaNet layers (small ops, thread barriers) as a cause of the placement-model gap. Needs profiling tools.
- **E5 — shared CPU/GPU power and thermal budget.** Test with fixed clocks (Windows max processor state 99%) and full HWiNFO logging.
- **Two-level bootstrap.** Resample both runs and items, so timing noise enters the CIs.

### 8. After v0.1 — v0.2 scope (BACKLOG only; not started)

Source: `EdgeForge_v0.2_scoping_local_multimodal_AI_on_weak_hardware_Dec_2026.pdf` (store unchanged in `docs/research/`).

- **Core finding:** the v0.1 *lever* does not transfer. Diffusion and Whisper encoders are compute-bound, so placement is nearly free. The v0.1 *decision rule* does transfer: memory filter → timed trial → reference quality gate → deadline pick. Unified metric: **accepted outputs per resident hour**.
- **Quality gate:** paired against the same-seed reference; tolerance = seed-variance floor.
  - Image: DreamSim / LPIPS.
  - STT: ΔWER paired bootstrap.
  - TTS: round-trip WER + UTMOS.
  - Video: per-frame + VBench temporal metrics.
- **Runtimes:** stable-diffusion.cpp (image, edit, video), whisper.cpp (STT), sherpa-onnx / ONNX (TTS, phones). Avoid PyTorch-first stacks on this card (FP16 issues on Turing).
- **Hypotheses V1–V10** (~121 laptop hours):
  - V1 thesis transfer;
  - V2 STT;
  - V3 TTS;
  - V4 LAN client;
  - V5 offload invariance;
  - V6 quantisation ladder;
  - V7 time calibration;
  - V8 editing;
  - V9 phone on-device;
  - V10 video stress test.
- **Order from May 2027:** ADR + adapter interface → STT → TTS + LAN client → images (V7, V5, V6) → editing → phone on-device → video (first to cut) → V1. Target release late Jan 2028. Checkpoint on 1 Oct 2027: if more than 6 weeks behind, cut V10, then V9.
- **Preconditions:**
  - v0.1 released;
  - a v0.2 dependency ADR (native binaries + ONNX Runtime; no AGPL code);
  - re-verify all versions and licences in May 2027.
- **IoT:** Xbox push-to-talk and A/B rating only. Wii Remote is skipped in v0.2. An ESP32-S3 voice satellite comes only after v0.2's voice loop passes its gates.
- **"Own method" claims to target:**
  - a deadline- and quality-gated config chooser for local diffusion on ≤4 GB Turing cards;
  - an FP16-safety map for the GTX 16-series under ggml;
  - a measured 4 GB video feasibility map, including the cells that don't fit.
