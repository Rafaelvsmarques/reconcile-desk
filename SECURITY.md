# Security / Segurança

A local demonstration tool. Do not process real financial, banking, customer, confidential or personal data. No connections to banks or APIs. It does not provide investment, tax, accounting or payment advice.

| Risk | Mitigation | Remaining limits |
|---|---|---|
| Incorrect financial match | Exact ID/date/currency/Decimal comparisons, duplicate IDs always ambiguous | Does not prove settlement or accounting correctness; no domain validation |
| CSV formula injection | Prefix unsafe textual export cells with apostrophe; numeric outputs originate from strict Decimal validation | Final spreadsheet behavior depends on the application; exported review note may preserve apostrophe on subsequent import |
| Invalid/malformed input | UTF-8, expected exact headers/order, column count, 2 MiB/10,000 rows, strict values/control-character checks | Not a sandbox for arbitrary hostile files |
| File overwrite | Validate output names and create with exclusive mode | Multi-file writes are not one atomic transaction; a later I/O failure may leave earlier reports |
| False review authority | Only pending/investigate/acknowledged; notes required; comparison status immutable across review | No authentication, signed review, approval workflow, tamper-proof audit or reviewer identity |
| Privacy | Local file processing, no external APIs; synthetic fixtures | Output contains input descriptions and notes; keep them synthetic, do not commit confidential files |

Review decisions are keyed by exact ID, not by input hashes: source modifications warrant a new review. Use trusted local directories and files. Do not expose this CLI as a public file service without stronger controls. No production penetration tests, accounting validation or regulatory assessments have occurred.
