# Exchange disclosure adapter

The read-only `ExchangeDisclosureConnector` normalizes JSON-shaped announcement
payloads supplied by an upstream retrieval layer. It does not make network
requests, discover endpoints, or bypass `ToolGateway`. The caller remains
responsible for explicit URL authorization, retrieval budgets, archiving the
original announcement bytes, and computing each original-document SHA-256.

Each normalized record retains issuer, issuer code, title, announcement date,
index source URL, document URL and original-document fingerprint. Duplicate
records are counted and separated. A prior snapshot with the same identity is
classified as unchanged or changed by comparing original-document fingerprints.
A changed version is retained as a distinct result and is never silently
overwritten.

All records remain `needs_check`; `publication_authorized` is always false.
The adapter sets `live_connectivity_verified` to false because offline payload
normalization is not evidence of a live connection. Only official hosts accepted
by the existing `validate_url` policy are allowed.

Run offline tests:

```bash
python -m pytest tests/test_exchange_disclosure_connector.py -q
```

Known limitations: this module does not fetch exchange pages, parse PDF bytes,
resolve issuer aliases, infer missing dates, or prove that a supplied digest
matches archived bytes. Integrate it only with a trusted archive result that
performs the byte-integrity check.
