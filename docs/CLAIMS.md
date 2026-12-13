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
