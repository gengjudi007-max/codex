# Newsroom OS 3.0 — delivery acceptance checklist

Keep the upgrade branch separate from main until the acceptance gates pass.
Do not mistake simulated connectors, model stubs, or a green unit-test run for
production readiness.

## Land monitoring

`codex land-monitor approved-land.json --project land --db data/newsroom.db --authorize-research --baseline`

Input is a JSON array of explicit city and HTTPS notice URL pairs. The command collects approved URLs only, retains source URL/document fingerprints and parcel histories, suppresses identical structured observations even if page chrome changes, reports explicit errors and review items, and never authorizes publication. It does not establish a complete current listing/30-day baseline or automatically parse all real-world notice formats.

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
- [x] Guangzhou bounded index discovery and pagination (injected connector tests)
- [ ] Real multi-parcel HTML/PDF fixtures, other city discovery, 30-day baseline
- [ ] Public facilities and sales-condition parsing with source quotations
- [ ] Exchange disclosures, policy, financial reports and REITs specialized connectors
- [ ] Live model API test with supported model, credentials and budget
- [ ] End-to-end desktop/API installation and workflow verification
- [ ] Production deployment, backup, incident/recovery testing and final acceptance

The source directory is a research reference set. It is not evidence of live
connectivity. Each source must be individually tested before full coverage is claimed.

## 2026-12-30 UTC — strict seven-city live-verification metadata

- Fixed base SHA: `11b5828082da4e4c519a3c423ca512fd0eafb19c` (integration branch and Draft PR #8 head).
- Engineering increment: registry rejects a non-boolean global `live_connectivity_verified` value and rejects a global live-verification claim unless every configured source is individually marked `live_verified=true`.
- Regression coverage: two tests cover string-valued global flags and contradictory global/per-source verification.
- Code commit: `c47ca076639e8b99d0c2b0ccf64d155c2718a45e`; test commit: `9225ddec8bb8f4bd801b8d02d64e8e7d2230d721`.
- CI verification: PR #40 head `499f2924fdb5b219db0d4d5eee573c6e6a53a509`, Actions `newsroom-os-ci` run #582 (run ID `52869835548`) completed successfully; job `test` passed setup, install, smoke tests and Astra regression tests. This workflow did not report a separate full `CI` run or a dedicated `tests/test_land_source_registry.py` invocation; do not overstate it as full acceptance.
- Validation boundary: connector-based run; no local checkout or local pytest execution claimed. Seven-city live endpoint connectivity remains unverified.
- Existing live source status: all seven cities have reference records; Guangzhou and Xi'an have bounded discovery adapters; Chengdu remains an unverified candidate. No seven-city live connectivity claim.
- Next: obtain explicit dedicated land-registry test coverage in supported CI, then complete bounded official-source live checks and public-facility/sales-condition parsing with retained quotations. No merge, deployment or publication.


- 2026-12-30 UTC CI coverage increment: `.github/workflows/newsroom_os_ci.yml` now explicitly runs `tests/test_land_source_registry.py` in the Astra regression job. The prior workflow omitted this dedicated suite, so PR #40's successful run #582 did not prove the two new registry regressions were executed. Workflow commit: `f0aa0938cb8369960abb2cba8f7ef455c9a9ad4c`. This change must be verified by a new Actions run before claiming the land-registry tests are CI-covered. No local test execution is claimed.
