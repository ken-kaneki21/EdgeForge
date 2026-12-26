# README claims and evidence mapping

| Claim | Evidence in review package / provenance | Limitation |
|---|---|---|
| Inspection, telemetry, safety, streaming, supervision and loopback transport | `edgeforge/*.py`, `tests/` | Unit coverage, not a live runtime certification |
| Offline SQLite staging | `edgeforge/bench/ingest.py`, `contracts.py`, `tests/test_ingestion.py`, `examples/synthetic/` | No Parquet/warehouse export |
| GGUF v3 directory parser | `edgeforge/gguf.py`, `tests/test_gguf.py` | Extracted from prior runner; limited supported encodings |
| Hardware, pinned runtime, model identity and protocol | `examples/baseline_receipt.json` | Sanitised derivative of baseline pin, protocol, handoff and GGUF inventory |
| Five configuration medians, IQR, placement, relative gains, output divergence | `examples/phase0_aggregate.json`, `examples/baseline_receipt.json` | Derived from original baseline resident responses and Step 260 aggregate; five distinct prompts |
| Fixed order, uncontrolled cache, short workload, batch deviation and no quality/load certification | `examples/baseline_receipt.json` | Historical protocol and governance limitations |
| H07 unresolved; H09 proxy rejected; historical 258 tests | `examples/baseline_receipt.json` | Private historical handoff and Step 260 receipt, not portable test count |
| Upstream attribution and weights excluded | `examples/baseline_receipt.json`, package inventory | Upstream attribution from locked roadmap; no third-party licence assertion |
| No additional hardware expenditure | `examples/baseline_receipt.json` | Owner-recorded existing hardware; not an independent spending audit |
| Portable placement controller | `edgeforge/bench/placement.py`, `tests/test_placement.py` | Mock tests only; no new live benchmark; review actual placement logs |
| Chart Q1/Q3 | `examples/phase0_aggregate.json`, `scripts/plot_placement.py` | Inclusive quartiles recovered from the existing five resident responses per configuration; not confidence intervals |
| Approx. 367 MiB placement shift and +5.7% bandwidth arithmetic | Historical buffer accounting and assumed 38.4/96 GB/s CPU/GPU bandwidth; see `docs/RESEARCH_LOG.md` | Not measured bandwidth, causal proof or model validation; active-byte accounting pending |

## Batch C — protocol v1.2 (superseded by v1.3; historical record)

| Claim | Status | Evidence | Limitation |
|---|---|---|---|
| Historical +9.73% vs 11 and +9.28% vs auto | VERIFIED_HISTORICAL | `examples/phase0_aggregate.json` | five distinct prompts, fixed order, one host; not quality-certified |
| Live public placement tool replication | BLOCKED | `examples/placement_replication.json` | exact B3 source, reordered five conditions; classification separately recorded |
| Per-tensor active-byte accounting | PASS | `examples/tensor_accounting.json` | inferred layer placement, assumed bandwidth, not hardware memory traffic; residual unresolved |
| 4B safe placement | BLOCKED | `examples/batch_c_v12_aggregate.json` | short DEV smoke and headroom, not guaranteed sustained or fastest fit |
| Batch C primary C/A resident efficiency | BLOCKED | `examples/batch_c_v12_aggregate.json` | complete paired workloads required; rate and accuracy distinct; bootstrap conditional on one host |
| Historical H09 A/C secondary | BLOCKED | `examples/batch_c_v12_aggregate.json` | historical, separate scores; coding blocked; 30 min each |
| H11 capability gate | PASS | `examples/batch_c_v12_aggregate.json` | flags alone do not prove enforcement; 5/5 nonempty post-reasoning outputs, 2/5 complete FINAL lines; no accuracy score or hypothesis test |
| H14 and final holdout | NOT_TESTED | `docs/RESEARCH_LOG.md` | no joint-optimization or fidelity conclusion |

## Batch C — protocol v1.3

| Claim | Status | Evidence | Limitation |
|---|---|---|---|
| C/A resident efficiency (combined) | PASS | `examples/batch_c_aggregate.json` | complete matched scope required; one host; per-dataset intervals not multiplicity-adjusted |
| C/A resident efficiency (gsm8k) | PASS | `examples/batch_c_aggregate.json` | complete matched scope required; one host; per-dataset intervals not multiplicity-adjusted |
| C/A resident efficiency (arc) | PASS | `examples/batch_c_aggregate.json` | complete matched scope required; one host; per-dataset intervals not multiplicity-adjusted |
| ARC cap correction | OWNER_APPROVED | `examples/batch_c_v12_aggregate.json`, `examples/batch_c_aggregate.json` | no retrospective rescoring; B earlier-session composite |
| SVG charts | PASS | `edgeforge/visualization/svg.py`, `tests/test_svg_charts.py` | deterministic aggregate rendering; no inference |
| Manual placement replication, 14 vs 11: +10.69% | VERIFIED_MANUAL | `examples/placement_replication.json` | four valid manual conditions, automatic uncertified; 4/5 outputs identical; five prompts; fixed order and uncontrolled cache |
| 4B fit at 33 requested layers | PASS | `examples/batch_c_aggregate.json` | observed minimum free VRAM 353 MiB, stop threshold 256 MiB; not a guaranteed safe margin or speed optimum |
| H09 strict output-format compliance | NEGATIVE_FORMAT_COMPLIANCE | `examples/batch_c_aggregate.json` | lower strict output-format compliance for 4B; not an underlying capability finding; separate cross-session workload |
| B comparison coverage | PARTIAL | `examples/batch_c_aggregate.json` | 160/200; ARC 60/100; active ceiling exhausted, recorded 0.158 s overrun; no full matched B comparison |

## Batch D — D-001

| Claim | Status | Evidence | Limitation |
|---|---|---|---|
| Rerun noise floor: 0/200 correctness and 0/200 wording changes, 9B@14 | VERIFIED | `examples/batch_d_aggregate.json` | one host, one build; Wilson 95% upper bound 1.9% |
| Placement noise floor: 1/160 correctness changes, 9B@14 vs 9B@11 (0.625%) | VERIFIED_PARTIAL | `examples/batch_d_aggregate.json` | 160 matched items from a cross-session control; wording changed in 85/160 |
| Moved bytes 11 → 14: layers 19–21, 385,355,264 B, equal to the GPU buffer change | CONFIRMED | `examples/batch_d_aggregate.json` | runtime buffer report, not memory traffic |
| P1 effective bandwidth in range (CPU 28–31 GB/s, GPU ≥110 GB/s) | NOT_SUPPORTED | `examples/batch_d_aggregate.json` | payload-throughput estimate, not a counter; CPU range had been fitted to history; GPU memory type not measured |
| P2 bandwidth model predicts the 11 → 14 saving | NOT_SUPPORTED | `examples/batch_d_aggregate.json` | predicted 8.02 vs measured 11.36 ms/token (CI 9.90–12.52); cross-session inputs |
| P3 locking the model in RAM shrinks the gain below +9.7% | NOT_SUPPORTED | `examples/batch_d_aggregate.json` | lock requested and unwarned, not certified; system paging counters only; no causal conclusion |
| Fixed-length benchmark 11 → 14: +9.5% | DESCRIPTIVE | `examples/batch_d_aggregate.json` | different benchmark; no outcome by design |
| Answer forcing recovers capped held-out traces (23/62) | SUPPORTED | `examples/batch_d_aggregate.json` | synthetic 80-task workload; all baselines wrong, so no losses possible; 20/23 from one family; three forcing texts nearly identical in effect |
| Turing no-tensor-core warning on this GPU and build | PRESENT (corrected 23 December 2026; was NOT_FOUND) | `examples/batch_d_aggregate.json` | the first scan covered three archives older than the Batch D runs; the warning does not show that a rebuild is faster; see Batch F |

## Batch E — E-001

| Claim | Status | Evidence | Limitation |
|---|---|---|---|
| 12 and 13 GPU layers stay within the KLD limits against 11 layers | VERIFIED | `examples/batch_e_aggregate.json` | batched scoring only; not token-by-token generation; accuracy not tested |
| 14 GPU layers, V cache q8_0, V cache q4_0 and flash attention off exceed the KLD limits | VERIFIED | `examples/batch_e_aggregate.json` | limits come from repeated reference runs; they test sameness, not quality |
| No accuracy loss above 0.625 points for q4_0, q8_0 or flash attention off | INCONCLUSIVE | `examples/batch_e_aggregate.json` | 200 items; losses up to 3.6, 2.8 and 3.3 points not ruled out |
| Accuracy differs from the reference for q4_0, q8_0 or flash attention off | INCONCLUSIVE | `examples/batch_e_aggregate.json` | none significant after Holm; 9 of 12 gains are reference answers that hit the token limit |
| KLD and paired accuracy agree | INCONCLUSIVE | `examples/batch_e_aggregate.json` | KLD flagged all three, accuracy none; too few items and settings to resolve |

## Batch F — F-001

| Claim | Status | Evidence | Limitation |
|---|---|---|---|
| The Pascal-code rebuild reads a 512-token prompt 2.25× as fast as the official build | VERIFIED | `examples/batch_f_aggregate.json` | one laptop, one 9B model, 14 GPU layers, five pairs; cause not isolated |
| Generation speed is unchanged by the rebuild | DESCRIPTIVE | `examples/batch_f_aggregate.json` | medians 9.64 and 9.65 tokens/s; no equivalence test |
| The rebuild stays within the KLD limits | NOT_SUPPORTED | `examples/batch_f_aggregate.json` | tests sameness, not quality; measured with 11 GPU layers |
| The rebuild replaces the official build | NOT_ADOPTED | `examples/batch_f_aggregate.json` | rule fixed before the run; needed both speed and KLD; accuracy not tested |

## Batch G — G-001

| Claim | Status | Evidence | Limitation |
|---|---|---|---|
| A speed-derived thinking budget beats the transferred fixed budget on slower setups, averaged over 30 s and 90 s | SUPPORTED | `examples/batch_g_aggregate.json` | 3 of 3 slower setups; most of the gain is from no thinking at 30 s, which also helped the normal setup |
| The derived budget beats no thinking | NOT_SUPPORTED | `examples/batch_g_aggregate.json` | lower on all four setups; the interval is below zero on R1 and R2 |
| The derived budget beats the fixed one at 90 s alone | DESCRIPTIVE | `examples/batch_g_aggregate.json` | clear gain only on R3; not part of the rule |
| Speed stays within 5% of the calibrated speed during the scored runs | NOT_SUPPORTED | `examples/batch_g_aggregate.json` | R1 ran 7.5% below; cause unknown |

## Batch H — H-001

| Claim | Status | Evidence | Limitation |
|---|---|---|---|
| Thinking again on doubtful answers gives more correct answers per minute than never thinking | NOT_SUPPORTED | `examples/batch_h_aggregate.json` | stopped on development questions; even a perfect check was lower; one 96-token budget |
| The best check separates right from wrong answers with an AUROC of at least 0.65 | DESCRIPTIVE | `examples/batch_h_aggregate.json` | 0.897, but 0.766 on readable answers only; development questions, not the holdout |
| Always thinking gives more correct answers per minute than never thinking | DESCRIPTIVE | `examples/batch_h_aggregate.json` | it gave fewer: 1.20 against 1.79 |
| Drafts run together match the same request run alone | NOT_SUPPORTED | `examples/batch_h_aggregate.json` | 27 of 100 texts identical; 7 of 100 changed between right and wrong |
