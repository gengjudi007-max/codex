# Policy notice connector (review-only)

This module parses an already archived official policy document. It does not
perform network access; retrieval must use the operator-authorized
`ToolGateway.fetch_official_document` path and the existing official-document
connector. The raw document SHA-256 and source URL are mandatory.

Only explicit labelled lines are parsed: issuing body, publication/effective
dates, document number, title and document action. Dates are normalized to ISO
format only when calendar-valid. Conflicting repeated labels, invalid dates,
absent effective dates and unknown action labels remain review items; the parser
never fills missing values.

Correction, amendment and withdrawal states are assigned only when an explicit
`公告类型` or `文件类型` label contains a recognized value. Narrative mentions
are not treated as legal status.

Prior fingerprints are filtered by exact project and source URL. Results are
classified as `first_seen`, `duplicate` or `changed`. Durable original bytes and
historical rows remain the responsibility of the project-scoped archive.

Every result remains `review_required`; `publication_authorized` is always false.
This parser does not establish legal effect or publication readiness.

Run offline tests:
```bash
python -m pytest tests/test_policy_notice_connector.py -q
```
Live official endpoint access is not claimed.

## Source quotation completeness

When multiple explicit labels map to one semantic field, the parser retains every
original labelled line in encounter order. A single source line remains a scalar
for backward compatibility; repeated equivalent or conflicting lines are returned
as a list. Conflicting values remain excluded from normalized fields and require
manual review. This prevents alias normalization from discarding evidence.
