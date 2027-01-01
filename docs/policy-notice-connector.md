# Official policy notice parser

The policy parser is a bounded, read-only normalizer for text already retrieved
and archived through the approved official-document workflow.

## Contract

- Accepts only HTTPS URLs under the official-domain allowlist enforced by
  `official_document_connector.validate_url`.
- Preserves the source URL, evidence SHA-256, and every exact labelled source
  line. A single quotation remains a string; repeated equivalent labels are
  returned as an ordered list so evidence is not silently discarded.
- Extracts only explicit labelled metadata: title, issuing body, publication
  date, effective date, document number, and policy status.
- Supports explicit correction, revision, withdrawal, and active-status labels.
- Missing effective dates remain null. Body-text keyword matches are not used
  to infer legal status or effective dates.
- Equivalent ISO and Chinese date representations normalize to the same ISO value before conflict detection; every original labelled line remains in the quotation record.
- Conflicting labels and invalid dates remain review-required.
- Every result is marked `needs_check` and `publication_authorized: false`.

## Limits

This module does not retrieve documents, parse PDF/HTML, discover policy feeds,
establish legal force, resolve amendments across documents, or connect to the
research queue. Retrieval must use the approved gateway and archived originals.
The parser has offline fixture coverage only; live policy endpoints have not
been tested. Human legal/editorial review remains mandatory.
