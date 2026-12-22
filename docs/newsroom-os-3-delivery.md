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
review items, and never authorizes publication. It does not itself discover notices,
establish a complete current listing/30-day baseline, or automatically parse all
real-world notice formats (including multi-parcel tables). Such documents must be
reviewed. Explicit independent labelled parcel blocks are also supported; real tables remain review-only.

### Guangzhou bounded index discovery

`codex land-discover --project land --db data/newsroom.db --pages 2 --authorize-research`

The official Guangzhou listing is https://ghzyj.gz.gov.cn/ywpd/tdgl/tdjysc/crgg/ (page two: index_2.html).
Discovery reads 1–5 configured index pages, archives originals and fingerprints, and returns canonical same-host notice links with source evidence. Add `--fetch-details --max-details 24` to explicitly authorize bounded retrieval; use `--detail-offset` for additional batches. This covers configured pages only, not a complete 30-day or active-listing baseline. Live Python retrieval is unverified. Existing raw fingerprints with conflicting newly decoded text require review rather than overwriting their old extraction.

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

The source directory was assembled from publicly indexed documents. The restricted
development environment could not verify live network connectivity; it must be
tested separately before asserting full coverage.

## 2026-12-19 engineering checkpoint

- Previous head 6f7702ed29d196478a61dde2b9ee6eb8427e492c: CI #249 and newsroom-os-ci #112 passed.
- Parser f815da17ff3f26d92c9650e6bfd0f424e80b288a supports explicit Chinese dates and field aliases; regression tests f585312acd532f79816453b08672b1709773b81a. CI at inspection: [{"name":"newsroom-os-ci","status":"queued","conclusion":null},{"name":"CI","status":"queued","conclusion":null}].
- Chengdu government source candidate: https://mpnr.chengdu.gov.cn/ (official planning bureau documents indexed, land listing endpoint not verified; not enabled).
- Next: bounded notice-link discovery, real source fixtures, multi-parcel parsing and live connector validation. No production merge.

- Guangzhou discovery 293a0a5508a2720eae7cecbb1c8ba20f9cad8360; tests b2a952e5b2356f7faa577113b3f9bbf393987fc1; CLI 54d00a8828f5cc80cb3aae3666eebce2faeba634. Local 14 land tests and 3 encoding tests passed using prior parser snapshot; remote CI pending. Real index and page-two path inspected through web search (not live Python connector verification).

- 2026-12-19: verified fe0398e98c1e4e932460e8ca626bf56bc605b1d1 CI #254 and newsroom-os-ci #128 passed. Discovery continuation metadata cddf40a539bcf446856681a2e4a2e69bd037b2aa; regression db610452b4b4c5d8a1d673ea8c476a21f7b5757a. CI observed: []. No local test execution this run. Offsets do not establish earlier batch coverage. Xi'an official 2026-10-28 notice https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2115058672871788545.html confirms multi-row grouped headers; 2026-09-15 termination https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2099714649207402497.html confirms prose-only event format. Next: source-specific table and termination parsing, retain parcel-level evidence; live connector verification still pending.

- 2026-12-19: head 210e88bbb824071d01c603fc88bed6e4683c9d64 CI #257 and newsroom-os-ci #136 passed. Added explicit independent labelled parcel block parser c63d4c55bf45f72e7352ae8f7083a5486112b959, regression tests db1d915b3d743c76a80824bc24510bb200f58f6d. New CI not yet confirmed; no local execution. Standalone parser only, not wired to monitoring; no claim of real HTML table coverage. Official reference https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2115058672871788545.html (2026-10-28). Next: extract real table rows with grouped headers, associate parcel-specific clauses and integrate with monitor. Live interfaces remain unverified.

- 2026-12-19: integrated monitor head c4d13318740e8128e4021e09e186281dc4701c86 passed CI #260 and newsroom-os-ci #144. Fixed repeated identical parcel IDs bypassing block review in 1ddb186e296de2b1202a09c439407d8bb10a1d08; regression a2ff24a2cbadd0cada849b44c86b0a32f04581ba. CI observed: []. No local execution. Repeated explicit ID lines now require independent block parsing, conservatively reviewing ambiguous formatting. Official Xi'an index https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/1.html rechecked; November 21 notice 24 and November 20 notice 23 listed. Next: real grouped table fixtures and live connector validation; no production merge.

- 2026-12-19: verified ce0130a0b37abb33116a01dda44bba33d77e469f CI #263, newsroom-os-ci #150 and push #149 passed. Grouped header span normalization 69bb0154dbd0b6301ba24007b0e1fdc777e92e44; regression tests 9cfa75e953e5d68bdcad07607f244a1a0cf6b850. CI observed: [[],[{"name":"newsroom-os-ci","status":"queued","conclusion":null,"number":153}]]. No local execution. Structural helper accepts explicit header spans, rejects incomplete/overlapping/duplicate headers and mismatched row widths; not wired to HTML/PDF extraction or monitor. Synthetic fixture based on grouped header structure in official 2026-10-28 notice https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2115058672871788545.html. Next: extract spans from archived HTML, preserve original cell evidence, integrate only after review gates; live connector verification pending.

- 2026-12-20 UTC: verified b62c1796ab23324b989ddd8a689cefe65548f6b5 CI #266, newsroom-os-ci #156 and push #155 passed. Added bounded review-only HTML table extraction 37a371f6e2c8b56dc7ac52791de85ac04be812b3 and regression d04e3b7dfe31094f55b630ad822b03df78a5048b. CI observed: [[{"name":"newsroom-os-ci","status":"queued","conclusion":null,"number":160},{"name":"CI","status":"queued","conclusion":null,"number":268}],[{"name":"newsroom-os-ci","status":"queued","conclusion":null,"number":159}]]. No local execution. Explicit th headers only; rejects nested tables, merged body cells and malformed spans; decoded cell text is not byte-exact source evidence. Official 2026-10-28 reference https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2115058672871788545.html rechecked. Synthetic tests only; no live HTML retrieval or monitor integration. Next: bind archived source digest and table index to review records, handle verified td-based headers conservatively, then integrate. No production merge.

- 2026-12-20 UTC: verified previous head 304be31258e17b9d8c97d0526d58e650b3fd76c0 CI #269, newsroom-os-ci #162 and push #161 passed. Archive-byte fingerprint binding 3c7ba50626bb2a3bd32101ff5257eaee30f7e2ba; regression 6b3bfecdea40b8b8558e9f968478a726d032c0ae. New CI not yet listed for test commit; no local execution. Review-only records carry source URL, raw SHA-256 and table index; digest mismatch, non-HTML and non-approved URL rejected. Caller must supply trusted archive metadata; this helper does not authenticate origin or persist records, and decoded cell text is not byte-exact. Official 2026-10-28 notice https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2115058672871788545.html rechecked. Next: integrate with trusted archive lookup and monitor review queue, test real HTML and conservative td headers. Live model/data interfaces remain unverified; no production merge.

- 2026-12-20 UTC: verified previous head 4892e7294e5a994487329fd93070941485be3782 CI #272, newsroom-os-ci #168 and push #167 passed. HTML parser rejects duplicate rowspan/colspan attributes (including case variants) in 21d0990c2930ffa5cf0d644452877b946381c90b; regression 91b4da6aa824c709ecb56889c511cc84beb67477. CI observed: [[],[]]. No local execution. This is a narrow fail-closed ambiguity fix, not live connector or archive integration. Official Xi'an 2026-11-20 notice https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2123638539919409153.html rechecked: separate operating and industrial land sections require section-aware attribution. Next: trusted archive lookup and review queue integration, real fixtures and live validation. No production merge.

- 2026-12-20: previous head 129f2f605322148a9bbc5168e59cac452e7a7a68 verified CI #274, newsroom-os-ci #173 and push #172 passed. Reject self-closing structural HTML tags 60f1e8ce41f239178e6f3f9b0d22e07bec6b885f; regression 19e8b405ee8fde680b97ab04ef0541cce8bc0d51. CI observed: []. No local execution. Review-only parser; valid br void tags retained. Official reference https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2123638539919409153.html (2026-11-20) rechecked. Next: trusted archive lookup and review queue integration, hidden content handling, real fixtures and live validation. No production merge.

- 2026-12-21 UTC: previous head 7d12cb4dfebad81a3596f505d7c63d72b799ad47 verified CI #276 and newsroom-os-ci #178 passed. Explicit hidden/aria-hidden table content rejection 178669b834baec917318475c956d02b1920256a8; regression 02556c53b06312e46324e106353b2bebb47af95f. CI observed: []. No local execution. Conservative review-only guard; CSS, hidden ancestors outside tables and duplicate visibility attributes remain unhandled. Official 2026-10-14 notice https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2109948537043255298.html rechecked. Next: trusted archive lookup and review queue integration, real fixtures and live validation. No production merge.

- 2026-12-21 UTC: verified previous head 2764f65575e8ec309a1574978cdc9090c9f9e3a2 CI #278 and newsroom-os-ci #183 passed. Duplicate visibility attributes rejected in 7edeb82db4b26e998af502b275164d64549c80a1; regression 08c2fda9522efe7f6b8b59d772a64bf160d37c5a. CI observed: [[],[]]. No local execution. Review-only guard, not CSS interpretation or hidden ancestor detection. Official Xi'an 2026-10-28 grouped table PDF reference https://zygh.xa.gov.cn/web_files/zygh/file/2026/10/28/202610281030553243769.pdf rechecked via public search, not live connector. Next: trusted archive lookup and review queue integration, real fixtures and live validation. No production merge.

- 2026-12-21 UTC: verified head 8cd2925d20134879f1902fb9d2e7f49366839cf9 CI #281, newsroom-os-ci #189 and push #188 passed. Inline CSS fail-closed guard b547d7606282bd0c60dbee00c6e0e4b9e60c5963; regression e45c279153bdaebe45253f7c68bc57165fbe21f8. CI queried for test commit, no runs listed yet; no local execution. All nonempty inline styles inside tables require manual review, including harmless formatting; this is not CSS rendering and does not cover external styles or hidden ancestors. Official 2026-10-14 residential notice https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2109948537043255298.html rechecked: grouped headers include facilities. Next: trusted archive lookup and review queue integration, real fixtures and live validation. No production merge.

- 2026-12-21 UTC: verified previous head 3f4e42bb129714770526b76b48d403577abcc7a5 CI #283, newsroom-os-ci #194 and push #193 passed. Reject template/noscript inside tables in 4b917b4d3ece0c3346ffad3c3a8d91cd76c009b1; regression c7fd87a86cb43e3af1526188451633cfdc7aff7c. CI observed: [[],[{"name":"newsroom-os-ci","status":"queued","conclusion":null,"number":197}]]. No local execution. Review-only guard; does not cover inert ancestors or external CSS. Official Xi'an 2026-11-21 notice 24 listed at https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/1.html (parking, power and fire-service land; not residential). Next: trusted archive lookup and review queue integration, real fixtures and live validation. No production merge.

- 2026-12-21 UTC: verified previous head b4a5617b99c21369efc3999a4525fddd9adb995b CI #286, newsroom-os-ci #200 and push #199 passed. Document-wide explicit visibility/inert markup guard 9991e9c55a0e5d91dead9cb0df0911b2ad6707fa; regression 8f5c579cdb8b62536bf80f3e7eae15d5c751afc9. CI observed: [{"result":{"workflow_runs":[{"id":50821560763,"name":"newsroom-os-ci","status":"queued","conclusion":null,"run_number":204,"jobs_url":"https://api.github.com/repos/gengjudi007-max/codex/actions/runs/50821560763/jobs","logs_url":"https://api.github.com/repos/gengjudi007-max/codex/actions/runs/50821560763/logs","workflow_id":272419922},{"id":50821560859,"name":"CI","status":"queued","conclusion":null,"run_number":288,"jobs_url":"https://api.github.com/repos/gengjudi007-max/codex/actions/runs/50821560859/jobs","logs_url":"https://api.github.com/repos/gengjudi007-max/codex/actions/runs/50821560859/logs","workflow_id":271308675}]}},{"result":{"workflow_runs":[{"id":50821552010,"name":"newsroom-os-ci","status":"in_progress","conclusion":null,"run_number":203,"jobs_url":"https://api.github.com/repos/gengjudi007-max/codex/actions/runs/50821552010/jobs","logs_url":"https://api.github.com/repos/gengjudi007-max/codex/actions/runs/50821552010/logs","workflow_id":272419922}]}}]. No local execution. Conservative document-wide rejection includes unrelated hidden or styled siblings and noscript; may substantially increase review workload. External CSS and browser rendering remain unverified. Official 2026-10-14 residential notice https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2109948537043255298.html rechecked (CB2-4-774, grouped facility header). Next: trusted archive lookup and review queue integration, real fixtures and live validation. No production merge.

- 2026-12-21 UTC: verified head 61297cde8a5c9ad24f60c144750dca54f9e07cc2 CI #289, newsroom-os-ci #206 and push #205 passed. Project-scoped archive metadata HTML review accessor 7e9d17d9613e65071389fed813eb37d71c03ab2c; regression cef7a1f50ea4314821496acc0fb88e4267016479. CI observed: [[],[]]. No local execution. Accessor uses stored MIME and verified original bytes, returns review-only records; not yet persisted or wired into monitor. Project authorization remains caller responsibility. Official 2026-11-20 notice https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2123638539919409153.html rechecked via public search, not live connector. Next: persist review records and integrate monitor; real fixtures and live interfaces remain unverified. No production merge.

- 2026-12-21 UTC: verified head bdf8b85ec1206dadba14aa0170d5fbdd9e489d32 CI #292 and newsroom-os-ci #212 passed. Monitor now checks archived HTML before flattened-text ingestion; table records and missing/ambiguous originals remain review-only (7b9648b47192b8964be478cd684a111738160828); regression c34229a9fd06cdd2ab4283bcc856d9eb9b8d3398. CI observed: [{"result":{"workflow_runs":[]}},{"result":{"workflow_runs":[{"id":50892469297,"name":"newsroom-os-ci","status":"queued","conclusion":null,"run_number":215,"jobs_url":"https://api.github.com/repos/gengjudi007-max/codex/actions/runs/50892469297/jobs","logs_url":"https://api.github.com/repos/gengjudi007-max/codex/actions/runs/50892469297/logs","workflow_id":272419922}]}}]. No local execution. Conservative HTML guard may increase manual review; review records returned but not yet persisted. Official 2026-10-28 grouped table notice https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2115058672871788545.html rechecked via public search, not live connector. Next: persistent review records, real fixtures and live interfaces. No production merge.

- 2026-12-22 UTC: verified head 959d498d4d70cb27c4b4c42ceab20c7ee489c9fa CI #295, newsroom-os-ci #218 and push #217 passed. Durable project-scoped review storage c6c398a56d85fce49f67347301abba36c4034cf5; monitor integration 7b54183a4cf14f536b8b4faba8c03ee057cf2d9d; regression a501f48065a0bd7a164da742414494996b36076e. CI observed: [{"result":{"workflow_runs":[]}},{"result":{"workflow_runs":[]}}]. No local execution. Review payloads deduplicated by canonical JSON digest and bound to archived evidence; no editorial approval, project authorization remains caller responsibility. Persistence errors surface as monitor failures. Next: bounded review retrieval CLI, explicit human resolution workflow, real fixtures and live interfaces. Official Xi'an 2026-10-14 notice https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2109948537043255298.html rechecked via public search. OpenAI public quickstart https://platform.openai.com/overview lists gpt-6.3-astra; account entitlement and live API execution remain unverified. No production merge.

- 2026-12-22 UTC: head 7bd96000c5957d7b8792070df0cc748e516e3629 failed CI #297, newsroom-os-ci #224 and push #223. Logs identify test_archived_html_tables_are_review_only (162 other full-suite tests passed in Python 3.9 and 3.12). Root cause: nested header tuples become lists after JSON persistence. Normalize monitor review payload to JSON-native values before storage and return (c2289ded082525d60dbfb89f0331e5bcf5abf196); explicit header shape regression 08b68c9435334d27be0c2caa0546d88cacfbb6ae, retaining persistence equality, deduplication and isolation assertions. CI observed: [{"result":{"workflow_runs":[]}},{"result":{"workflow_runs":[]}}]. No local execution; do not mark fixed until CI passes. Official Xi'an 2026-11-20 notice https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2123638539919409153.html rechecked via public search, not live connector. Next: confirm CI, bounded review retrieval CLI, human resolution, real fixtures and live interfaces. No production merge.
