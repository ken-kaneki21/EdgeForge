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
