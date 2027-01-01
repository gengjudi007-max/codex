# Exchange disclosure feed parser

This module adds a bounded parser for archived JSON disclosure-feed documents
from approved Chinese exchange information domains. It deliberately does not
discover endpoints or perform network requests.

## Retrieval and authorization

Use the existing operator-approved document flow:

1. Add an exact official feed URL to the project's approved URL set.
2. Retrieve it through `ToolGateway.fetch_official_document`.
3. Pass the archived document result to `parse_disclosure_feed`.

The shared `OfficialDocumentConnector.validate_url` policy permits HTTPS
subdomains of `cninfo.com.cn`, `sse.com.cn`, and `szse.cn` (among other
configured official domains). Redirects are disabled by the underlying
connector. The parser does not bypass these controls.

## Input shape

The archived document's extracted text must be JSON with an
`announcements` array. Each record must contain non-empty `issuer`,
`announcement_date`, `title`, and an HTTPS official `url`. The parser
retains the source URL and raw source SHA-256, and computes a deterministic
record fingerprint.

## Revision semantics and limitations

Records are identified by issuer, announcement date and notice URL. Duplicate
identities within a feed are collapsed. If a caller supplies a prior
identity-to-fingerprint mapping, a record is labelled `new`, `unchanged`,
or `revised`. The caller is responsible for persisting that mapping and for
reconciling issuer aliases or corrected dates.

This is an offline parser for an explicit normalized JSON feed contract. It is
not a live SSE/SZSE/CNINFO API adapter, does not claim that an issuer identity
has been independently verified, and does not extract PDF financial metrics.
Live endpoint schemas and access remain unverified. All parsed disclosures
require source review before editorial use; publication is never authorized.
