# REITs disclosure parser

This module parses already archived text from public REIT disclosure documents.
It does not crawl, download, authenticate, persist, calculate financial metrics, or
authorize publication. Retrieval must use the existing approved source gateway.

## Supported explicit fields

- Occupancy rate (出租率, 租赁率, 物业出租率)
- Rental income (租金收入, 租赁收入, 物业租金收入)
- Distributable amount (可供分配金额, 可供分配收益)
- Distribution per 10 units
- Lettable / gross floor area
- Average rent

Only values explicitly present on a matching line are emitted. The original quotation,
fund code, reporting period, source URL, SHA-256 fingerprint and explicit unit travel
with each value. Missing fields remain missing; duplicate or conflicting metric labels
remain review items. Values are labelled as reported, not computed.

## Source and security boundary

Allowed source hosts are exact official exchange / CNINFO domains: sse.com.cn,
sseinfo.com, szse.cn, cninfo.com.cn and bse.cn (including their subdomains).
Only HTTPS on the default port is accepted. URL validation is not a fetch permission.
The parser performs no network access, DNS resolution or redirect following. The caller
must enforce the gateway's redirect, byte, timeout and SSRF policies before passing
the archived bytes. The supplied SHA-256 is checked against the bytes.

Every result has review_required, needs_check and publication_authorized=false.
A fingerprint change only signals a new document version; it does not prove a
substantive correction or a change in operating facts.

## Offline tests

    python -m pytest tests/test_reits_disclosure_connector.py -q

No live endpoint, current fund filing, database persistence or production integration
is claimed by this parser.
