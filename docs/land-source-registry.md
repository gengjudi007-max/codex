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

## Shanghai official reference added 2027-01-01

Added the Shanghai Land Market official notice page for “上海市2026年拟出让住宅用地清单信息公示和出让预告（十四）”, dated 2026-12-23:

https://biz.ghzyj.sh.gov.cn/shtdsc/wz/qtgg/40D2D3D55467E5E51E8F925372602EFB.jhtml

This is a `notice_reference` only. It is not a listing index, does not enable automated discovery, and is not marked live-verified by the application. The public page describes the Pudong C000203 unit 2-04-01 ordinary commodity-housing parcel (2.14 hectares, FAR 2.2) and says transaction activities are planned for late January 2027; the official transfer notice remains authoritative for final conditions and timing.

## Operator CLI

Use `codex land-sources` to print the configured source directory, or
`codex land-sources --city 北京` to filter one city. This is a local, read-only
configuration view: it performs no network requests, grants no retrieval
authorization, and does not imply that a source is live or complete. At present,
only Guangzhou and Xi'an have bounded discovery adapters; the other five cities
remain reference-only pending endpoint and security verification.
