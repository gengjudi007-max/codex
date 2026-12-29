# Policy notice connector (review-only)

This module parses an already archived official policy document. It does not
perform network access; retrieval must use the operator-authorized
`ToolGateway.fetch_official_document` path and the existing official-document
connector. The raw document SHA-256 and source URL are mandatory.

## Extracted fields

Only explicit labelled lines are parsed: issuing body, publication date,
effective date, document number, title, and document action. Dates are normalized
to ISO format only when calendar-valid. Conflicting repeated labels, invalid
dates, absent effective dates, and unknown action labels remain review items;
the parser never fills missing values.

Correction, amendment, and withdrawal states are assigned only when an explicit
`公告类型` or `文件类型` label contains a recognized value. Mentions elsewhere
in narrative text are not treated as a legal status.

## Version handling

Pass prior fingerprint records from the same project to
`parse_policy_notice`. The parser filters those records again by exact project
and source URL, then returns `first_seen`, `duplicate`, or `changed`.
Durable source bytes and historical document rows remain the responsibility of
the existing project-scoped document archive. Never pass another project's
history into the adapter.

Every result is marked `review_required` and
`publication_authorized: false`. This is an extraction adapter, not legal
interpretation, policy-effectiveness verification, or a publication workflow.

## Offline tests

```bash
python -m pytest tests/test_policy_notice_connector.py -q
```

Live official endpoint access is not claimed by these fixture tests.
