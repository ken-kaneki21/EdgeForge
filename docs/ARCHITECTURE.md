# Architecture

Hardware and command adapters collect Windows snapshots; CPU/GPU samplers supply telemetry to safety and supervision modules. Transport and streaming parse loopback responses, with an isolated worker supervised by the controller. Evidence staging is separate: explicit local source → immutable content objects → validated SQLite records and quarantine. GGUF inspection is read-only and independent of inference. The public package does not include private experiment controllers, warehouse analytics, weights or a tuning engine.
