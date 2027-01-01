# REIT disclosure evidence parser

`parse_reits_disclosure` parses UTF-8 JSON bytes that have already been retrieved
and archived through the operator-authorized official-document workflow.

## Evidence contract

- Requires fund code, explicit reporting period, HTTPS source URL, a separate non-empty `source_text` field and 1–500 metric records.
- Each metric preserves its original string value, unit, exact quotation, source URL and SHA-256 of the complete archived JSON bytes.
- A quotation must occur verbatim in the separate `source_text` field. A quote that appears only in the metric's own JSON metadata is rejected; this prevents self-authenticating quotations.
- Version status is scoped to fund code + reporting period + source URL + metric: new, unchanged or revised.
- All records remain review-required and publication-unauthorized.

## Security and limitations

The parser calls the existing official-document URL validator and performs no network requests.
The caller must authenticate archive provenance and obtain bytes through the approved
ToolGateway. The parser does not extract PDF/HTML/XBRL, calculate occupancy or rent,
convert units, infer distribution amounts, or establish live exchange connectivity.
The SHA-256 identifies the archived JSON envelope; the upstream archiver remains
responsible for preserving and authenticating the underlying original document bytes.
Missing values must remain missing. Duplicate metrics are rejected for human
reconciliation rather than silently overwritten.

Run offline tests:

```bash
python -m pytest tests/test_reits_disclosure_connector.py -q
```
