# Seven-city official land source registry

`config/land_official_sources.json` is a machine-readable directory for Beijing, Shanghai, Guangzhou, Shenzhen, Hangzhou, Chengdu and Xi'an.

## Status semantics

- `listing_index`: a candidate listing page, not proof that pagination or all active notices have been covered.
- `notice_reference`: a publicly indexed official notice/reference; it is not treated as an index crawler.
- `procurement_portal_candidate`: a lead that still needs verification that it publishes land-transfer notices.
- `adapter` and `automated_discovery`: only Guangzhou and Xi'an map to the bounded discovery adapters already implemented in `land_discovery.py`.
- `live_verified` and top-level `live_connectivity_verified` remain false until an authorized run actually retrieves and validates the official endpoint.

The loader `codex.services.land_source_registry.load_land_source_registry()` validates the seven-city set, URL scheme/host consistency, duplicate URLs, source kinds and adapter-to-city mapping. It performs no network requests and does not authorize retrieval. Actual fetches must continue through the existing gateway and explicit authorization path.

## Known coverage gaps

Beijing, Shanghai, Shenzhen and Hangzhou entries are research references only. Chengdu's public procurement portal is a candidate, not a verified land-notice index. The Guangzhou and Xi'an adapters have offline regression coverage, but this registry does not claim current live reachability, complete 30-day coverage, or comprehensive listing discovery in any city.

Source URLs are sourced from the repository delivery checklist and must be rechecked against the issuing authority before enabling new crawlers.


## Operator CLI

Use `codex land-sources` to print the configured source directory, or
`codex land-sources --city 北京` to filter one city. This is a local, read-only
configuration view: it performs no network requests, grants no retrieval
authorization, and does not imply that a source is live or complete. At present,
only Guangzhou and Xi'an have bounded discovery adapters; the other five cities
remain reference-only pending endpoint and security verification.


## Beijing listing-path correction (2026-12-30)

The public-resource portal exposes a separate `/zpgcrgg/index.html` page for
`招拍挂出让` announcements. Keep it as a reference-only listing index until
the approved gateway has retrieved and validated it. The existing
`/xycrcrgg/index.html` path is retained as an agreement-transfer notice
reference; it must not be treated as the auction listing index.

Publicly indexed portal content observed on 2026-12-30 included residential
auction notices dated 2026-12-04 and 2026-12-09. This is public-index evidence,
not an application-level live retrieval test. Neither Beijing source is
enabled for automated discovery by this change.
