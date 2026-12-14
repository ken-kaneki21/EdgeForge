# H09 — post-hoc exploratory output diagnostic

4B shows lower strict output-format compliance on H09.

Original strict scores are unchanged. This diagnostic is not in the claims table and is never used for the primary A/C decision. The original H09 workload was separate and cross-session; coding tasks excluded.

Original strict-correct classification takes precedence. Otherwise parse entire response as JSON, reject duplicate keys and nonfinite values, require a single-key object whose value equals historical_reference.expected (boolean distinct from numbers). Otherwise wrong under this diagnostic.

| Configuration | Category | Strict correct | Wrapped correct | Wrong |
|---|---|---:|---:|---:|
| A | arithmetic | 16 | 0 | 4 |
| A | instruction | 16 | 0 | 4 |
| A | reasoning | 14 | 0 | 6 |
| A | retrieval | 16 | 0 | 4 |
| A | Total | 62 | 0 | 18 |
| C | arithmetic | 0 | 13 | 7 |
| C | instruction | 13 | 1 | 6 |
| C | reasoning | 0 | 10 | 10 |
| C | retrieval | 1 | 12 | 7 |
| C | Total | 14 | 36 | 30 |

“Wrong” means neither strict correct nor wrapped correct under this narrow diagnostic; it does not certify every possible semantic interpretation. No retrospective rescoring, new inference, quality-equivalence claim or capability ratio.
