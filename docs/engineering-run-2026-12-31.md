# Newsroom OS 3.0 — engineering run record (2026-12-31 UTC)

## Fixed baseline and commits

- Integration baseline: `11b5828082da4e4c519a3c423ca512fd0eafb19c` (PR #8 head, re-read from GitHub).
- Branch: `eng/codex/land-source-security-invariants-20261231`.
- Regression suite: `tests/test_land_source_registry_security_invariants.py`.
- Assertions: all configured sources use credential-free HTTPS URLs; URL hostname exactly matches the registered host; no fragment or embedded user credentials; automated discovery/live verification requires an explicit adapter; the registry does not claim seven-city live connectivity.
- The test and run record are committed in this PR; see PR metadata for actual commit SHAs.

## CI baseline observed in this run

- PR #8: CI #339 and newsroom-os-ci #383 succeeded on head `11b5828082da4e4c519a3c423ca512fd0eafb19c`.
- PR #57: full integration test suite run #3 succeeded on Python 3.9 and 3.12; newsroom-os-ci #722 succeeded. The full-suite jobs completed install and complete pytest steps successfully.
- PR #58: newsroom-os-ci #715 succeeded for Beijing listing/agreement-transfer source classification.
- New regression PR: awaiting its own Actions; no local test execution is claimed.

## Public source and policy evidence checked 2026-12-31

- Guangzhou official land-market index lists the Zengcheng notice 穗规划资源增挂出告字〔2026〕77号 dated 2026-12-31.
- Beijing official portal index lists a Daxing logistics/warehouse parcel dated 2026-12-31, a commercial-space industrial parcel dated 2026-12-30, and a Tongzhou residential parcel dated 2026-12-29. Logistics and industrial parcels must not enter residential-supply totals.
- The three-ministry notice 建房规〔2026〕3号 dated 2026-08-28 remains the central policy baseline: newly transferred residential projects should prioritize existing-home sales, with local implementation and parcel-specific conditions separately monitored.

## Open acceptance gates

- Only Guangzhou and Xi'an have bounded discovery adapters. The other five cities remain reference-only; no seven-city live connectivity claim is made.
- Real multi-parcel HTML/PDF fixtures, evidence-quoted public-facility and sales-condition extraction, exchange disclosures, policy/financial-report/REITs connectors, live model/API verification, desktop end-to-end installation and backup/recovery tests remain incomplete.
- New crawlers remain disabled pending endpoint allowlisting, SSRF review, retrieval authorization and real-source fixtures.
- No merge, deployment, publication, credentials or private-data upload was performed.
