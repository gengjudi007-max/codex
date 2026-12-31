# Seven-city official land source registry

`config/land_official_sources.json` is a machine-readable directory for Beijing, Shanghai, Guangzhou, Shenzhen, Hangzhou, Chengdu and Xi'an.

## Status semantics

- `listing_index`: an official listing or transaction index candidate, not proof that pagination or all active notices have been covered.
- `notice_reference`: a publicly indexed official notice/reference; it is not treated as an index crawler.
- `procurement_portal_candidate`: a lead that still needs verification that it publishes land-transfer notices.
- `adapter` and `automated_discovery`: only Guangzhou and Xi'an map to the bounded discovery adapters already implemented in `land_discovery.py`.
- `live_verified` and top-level `live_connectivity_verified` remain false until an authorized application run retrieves and validates the official endpoint.

The loader `codex.services.land_source_registry.load_land_source_registry()` validates the seven-city set, URL scheme/host consistency, duplicate URLs, source kinds and adapter-to-city mapping. It performs no network requests and does not authorize retrieval. Actual fetches must continue through the existing gateway and explicit authorization path.

## Shanghai listing reference

The Shanghai entry includes the Shanghai Land Market transaction-announcement index:
https://biz.ghzyj.sh.gov.cn/shtdsc/jy/view/web/transaction/publicity/list_publicity_ggzy.html

The public page identifies the location as `土地交易 > 交易公告` and lists categories including `出让公告`, `转让公告`, `预申请公告` and `其他公告`. This confirms the page's relevance as an official listing reference. It does not establish successful retrieval by the application, complete pagination, or live connector status. The registry therefore keeps `adapter=null`, `automated_discovery=false` and `live_verified=false`.

## Known coverage gaps

Beijing, Shanghai, Shenzhen and Hangzhou entries remain reference-only. Chengdu's public procurement portal is a candidate, not a verified land-notice index. Guangzhou and Xi'an have bounded discovery adapters with offline regression coverage, but this registry does not claim current live reachability, complete 30-day coverage, or comprehensive listing discovery in any city.

Source URLs are sourced from public official pages and repository references. Each endpoint must be checked for current ownership, redirects, pagination and SSRF safety before enabling a crawler.

## Operator CLI

Use `codex land-sources` to print the configured source directory, or
`codex land-sources --city 北京` to filter one city. This is a local, read-only
configuration view: it performs no network requests, grants no retrieval
authorization, and does not imply that a source is live or complete. Only
Guangzhou and Xi'an currently have bounded discovery adapters.
