# Financial report evidence parser

`parse_financial_report_records` consumes already archived UTF-8 JSON extracts from financial reports. It does not fetch exchange websites, download PDFs, calculate financial ratios, or publish copy.

## Contract

- Required document fields: `issuer`, explicit `report_period` and 1–500 `items`.
- Each item requires `metric`, `value`, `unit` and an exact source quotation (`quote`).
- Values and units remain strings; no unit conversion or numeric inference occurs.
- Each record retains the source URL and SHA-256 of the complete archived JSON bytes.
- Version status is scoped to source URL + reporting period + metric. Callers must supply the prior fingerprint map.
- Every record is review-required and publication-unauthorized, including unchanged records.

## Security and limitations

The parser accepts only credential-free HTTPS URLs whose hostname exactly matches the caller-supplied allowlist. It performs no network access. The caller remains responsible for authenticating the archive's provenance and obtaining the bytes through the approved ToolGateway. This is an extract parser, not a PDF/XBRL/HTML parser or live SSE/SZSE/CNINFO connector. Duplicate metrics are retained but explicitly flagged for human review. No computed metrics are emitted.
