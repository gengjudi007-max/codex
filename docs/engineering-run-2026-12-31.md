# Newsroom OS 3.0 — engineering run record (2026-12-31 UTC)

This record supplements the canonical delivery checklist and is tied to the isolated PR below.

## Baseline and implementation

- Fixed base: `f667b5ea1753d50a3cc0b013ebaffdd16f6ae0b6` (PR #58 head; Beijing source classification and focused regression tests already present).
- New branch: `eng/codex/land-source-ssrf-config-invariants-20261231`.
- Change: add cross-registry security invariant tests for every configured city/source.
- Tests assert HTTPS-only URLs, exact URL-host binding, no embedded URL credentials or fragments, and that automated/live status cannot be asserted without an explicit adapter. The suite also asserts that the seven-city registry does not claim live connectivity.
- Test commit: `ab6c5cf858a7bdd2c8fe407890f89c4decd61edf`.

## Validation state

- PR #8 integration head: `11b5828082da4e4c519a3c423ca512fd0eafb19c`; remains Draft and unmerged.
- PR #8 CI #339 and newsroom-os-ci #383: successful.
- PR #57 full integration suite: run #3 successful on Python 3.9 and 3.12 matrix; newsroom-os-ci #722 successful.
- PR #58 Beijing source classification: newsroom-os-ci #715 successful.
- New test commit: awaiting PR Actions; no local checkout execution is claimed.

## Current official-source evidence

- Guangzhou official land-market index lists the Zengcheng notice 穗规划资源增挂出告字〔2026〕77号 dated 2026-12-31.
- Beijing official portal index currently lists the Daxing logistics/warehouse parcel dated 2026-12-31, the Beijing commercial-space industrial parcel dated 2026-12-30, and the Tongzhou residential parcel dated 2026-12-29. These use classifications matter: logistics and industrial records must not be counted as residential supply.
- The central three-ministry notice 建房规〔2026〕3号 dated 2026-08-28 remains the policy baseline for new-land residential projects: priority for existing-home sales, with local implementation details to be monitored separately.

## Acceptance boundaries and next steps

- The seven-city directory is not a live-verified connector: only Guangzhou and Xi'an have bounded discovery adapters; the other five remain reference-only.
- Multi-parcel table parsing, public-facility/sales-condition extraction with source quotations, exchange disclosures, policy/financial-report/REITs specialized connectors, live model/API verification, desktop end-to-end install and recovery remain open gates.
- Do not enable new crawlers until endpoint allowlisting, SSRF controls, retrieval authorization and real-source fixtures pass review.
- No merge, deployment, publication, credentials, private interview materials or local database upload in this run.
