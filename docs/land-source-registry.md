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

### Hangzhou official transaction-system reference (2027-01-01)

The Zhejiang provincial land-use-rights transaction system publishes Hangzhou municipal land-transfer notices. The registry includes one currently indexed Hangzhou notice as a `notice_reference` only:
- 杭规划资源告〔2026〕R035号, 杭政储出〔2026〕116号 (上城区牛田单元R2-01地块).
- Source: https://www.zjzrzyjy.com/landView/public-message/news-detail?detailId=2133449512147091456&type=true

The exact `detailId` and `type=true` query is narrowly allowlisted for this one Hangzhou reference because the official detail page requires it. The exception is valid only for a reference-only record with no adapter, no automated discovery and `live_verified=false`. Any other query, changed parameter, city, host or automation flag is rejected. This exception does not authorize retrieval; the registry remains non-executing and all live-connectivity flags remain false.

Source URLs are research references and must be rechecked against the issuing authority before enabling new crawlers.

## Operator CLI

Use `codex land-sources` to print the configured source directory, or
`codex land-sources --city 北京` to filter one city. This is a local, read-only
configuration view: it performs no network requests, grants no retrieval
authorization, and does not imply that a source is live or complete. At present,
only Guangzhou and Xi'an have bounded discovery adapters; the other five cities
remain reference-only pending endpoint and security verification.
