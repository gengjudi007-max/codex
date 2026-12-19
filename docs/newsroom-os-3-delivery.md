# Newsroom OS 3.0 — delivery acceptance checklist

Keep the upgrade branch separate from main until the acceptance gates pass.
Do not mistake simulated connectors, model stubs, or a green unit-test run for
production readiness.

## Land monitoring

`codex land-monitor approved-land.json --project land --db data/newsroom.db --authorize-research --baseline`

Input is a JSON array of explicit city and HTTPS notice URL pairs, e.g.
`[{"city":"西安","url":"https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2115058672871788545.html"}]`.
Remove --baseline for subsequent runs. The command collects approved URLs only,
retains source URL/document fingerprints and parcel histories, suppresses identical
structured observations even if page chrome changes, reports explicit errors and
review items, and never authorizes publication. It does not yet discover notices,
establish a complete current listing/30-day baseline, or automatically parse all
real-world notice formats (including multi-parcel tables). Such documents must be
reviewed. Only explicitly labelled single-parcel notices are extracted today.

### Official source directory (research links, not tested live connector endpoints)

- Beijing: https://ghzrzyw.beijing.gov.cn/zhengwuxinxi/tzgg/sj/202101/t20210106_2199054.html ; https://ggzyfw.beijing.gov.cn/xycrcrgg/index.html
- Shanghai: https://biz.ghzyj.sh.gov.cn/shtdsc/wz/wzxx/7E5EB0DDE9764B41E63CF8B613E18114.jhtml
- Guangzhou: https://ghzyj.gz.gov.cn/ywpd/tdgl/tdjysc/crgg/content/post_9981106.html
- Shenzhen: https://pnr.sz.gov.cn/attachment/0/812/812320/9049545.pdf
- Hangzhou: https://www.hhtz.gov.cn/col/col1229250261/art/2026/art_cd9abf9792d44427a96e08d55cc0a4f4.html
- Chengdu: candidate https://www.cdggzy.com/ ; not enabled pending endpoint and security verification.
- Xi'an: https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/1.html

## Acceptance gates

- [x] Explicit gateway authorization, project-scoped evidence and source fingerprints
- [x] Durable queue, bounded research rounds and land registry
- [x] Local incremental land monitoring tests with injected connector
- [ ] All seven official source connections executed against live notices
- [ ] Real multi-parcel HTML/PDF fixtures, discovery and pagination, 30-day baseline
- [ ] Public facilities and sales-condition parsing with source quotations
- [ ] Exchange disclosures, policy, financial reports and REITs specialized connectors
- [ ] Live model API test with supported model, credentials and budget
- [ ] End-to-end desktop/API installation and workflow verification
- [ ] Production deployment, backup, incident/recovery testing and final acceptance

The source directory was assembled from publicly indexed documents. The restricted
development environment could not verify live network connectivity; it must be
tested separately before asserting full coverage.

## 2026-12-19 engineering checkpoint

- Previous head 6f7702ed29d196478a61dde2b9ee6eb8427e492c: CI #249 and newsroom-os-ci #112 passed.
- Parser f815da17ff3f26d92c9650e6bfd0f424e80b288a supports explicit Chinese dates and field aliases; regression tests f585312acd532f79816453b08672b1709773b81a. CI at inspection: [{"name":"newsroom-os-ci","status":"queued","conclusion":null},{"name":"CI","status":"queued","conclusion":null}].
- Chengdu government source candidate: https://mpnr.chengdu.gov.cn/ (official planning bureau documents indexed, land listing endpoint not verified; not enabled).
- Next: bounded notice-link discovery, real source fixtures, multi-parcel parsing and live connector validation. No production merge.
