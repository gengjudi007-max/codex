# Exchange disclosure normalization

This module is a bounded, offline normalizer for official exchange disclosure
records already retrieved through the approved gateway. It performs no HTTP
requests and does not bypass gateway authorization.

Supported exact HTTPS hosts:
- CNINFO: `www.cninfo.com.cn`
- Shanghai Stock Exchange: `www.sse.com.cn`
- Shenzhen Stock Exchange: `www.szse.cn`
- Beijing Stock Exchange: `www.bse.cn`

The caller supplies issuer, issuer code, announcement ID, title, publication
date, canonical source URL and original document bytes. The module calculates
SHA-256 over the original bytes, detects new/unchanged/revised documents against
a caller-supplied fingerprint index, and returns malformed or duplicate records
for review.

## Fingerprint history validation

The prior fingerprint index must be a dictionary whose keys follow
`exchange:issuer_code:announcement_id`, whose exchange prefix matches the
current adapter, and whose values are lowercase 64-character SHA-256 digests.
Invalid container types, malformed keys, cross-exchange entries and malformed
digests fail closed with `ValueError`; they are never silently treated as a
new or revised announcement. The caller remains responsible for project-scoped
storage and isolation.

## Limits and review boundary

The adapter accepts at most 1,000 records per batch and 20 MiB per original
document. Every accepted record remains review-required and publication is
never authorized. This is metadata normalization only: no live exchange
endpoint, pagination, durable fingerprint storage, issuer identity resolution,
PDF parsing or API integration is claimed.

Run offline tests:

```bash
python -m pytest tests/test_exchange_disclosure_connector.py -q
```

Live official endpoint access is not claimed by these fixture tests.
