# Exchange disclosure parser

`parse_exchange_disclosure()` is a conservative, review-only parser for already archived Chinese listed-company disclosures.

- Extracts issuer, security code, announcement date, title, document number and category only from explicit labelled lines.
- Preserves the exact source line for each extracted field. When multiple equivalent labels carry the same value, all source lines are retained as a quotation list; conflicting values are omitted and surfaced as review items.
- Compares original SHA-256 fingerprints only within the same project and exact source URL; statuses are `first_seen`, `duplicate` and `changed`.
- Rejects URLs outside the existing official-document domain allowlist, malformed fingerprints and empty/oversized text.
- Does not fetch URLs, persist version history, infer missing values, validate an issuer/security-code relationship, or authorize publication. Callers must retrieve and archive originals through the existing explicitly authorized gateway, supply project-scoped prior versions from durable storage, and retain human review.

Run offline tests:

```bash
python -m pytest tests/test_exchange_disclosure_connector.py -q
```

This parser is not a live exchange connector. CNINFO, SSE, SZSE and HKEX source discovery and live retrieval remain separate integration and security-validation work.
