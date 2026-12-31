# Exchange disclosure adapter (review-only)

This adapter parses documents already retrieved and archived by the
operator-authorized official-document gateway. It does not fetch URLs, discover
announcements, authenticate issuers, or approve publication.

Each input requires an approved HTTPS source URL, extracted text, and the
SHA-256 fingerprint of the original archived bytes. When the original `raw_body`
is supplied, the parser recomputes SHA-256 and rejects mismatches. If the caller
omits raw bytes, the output explicitly sets `fingerprint_verified=false` and
adds `raw_fingerprint_not_reverified` to the review items; a supplied digest is
not silently treated as verified. The shared official
document connector restricts URLs to approved government, exchange and
disclosure domains. The parser extracts only explicitly labelled issuer, title,
announcement date, announcement number and category fields. Dates are
normalized only when calendar-valid. Conflicts, invalid dates and missing
required fields remain review items. Extracted values retain exact source-line
quotations.

Prior fingerprints are compared only when both project ID and source URL match.
The result is first_seen, duplicate, or changed. Durable source bytes and
historical rows remain the responsibility of the existing project-scoped
archive. Every result requires human review and explicitly denies publication
authorization.

## Offline tests

Run: python -m pytest tests/test_exchange_disclosure_connector.py -q

Fixture tests do not claim live exchange connectivity. Retrieval must use the
existing gateway, bounded size/time budgets and redirect rejection. This module
performs no network access.


## Original-byte and extracted-text integrity boundary

When the archived original bytes are supplied, the parser recomputes SHA-256 and verifies the supplied original-document fingerprint. This proves the identity of those bytes only. It does not prove that a separately supplied extracted-text field was produced from them.

The parser therefore reports `text_matches_raw_bytes`. A value of `true` means the supplied text is byte-identical to the original UTF-8 bytes. A value of `false` adds `extracted_text_not_byte_identical_to_original` to the review items. This is expected for many HTML/PDF extraction pipelines and remains a mandatory manual evidence check until the archive layer can provide a trusted extraction receipt. A missing original byte payload remains explicitly unverified. No parser result authorizes publication.
