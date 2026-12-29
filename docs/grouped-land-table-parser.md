# Grouped land-notice table parsing

## Scope

The parser helper `parse_grouped_table_rows` converts an explicitly supplied HTML-table header grid into row dictionaries. Header cells are represented as `(text, rowspan, colspan)` triples. It preserves parent-to-leaf header paths when leaf labels repeat under different groups (for example, separate land-area columns), while keeping unique leaf labels unchanged for backward compatibility.

The helper rejects malformed spans, overlapping or incomplete grids, duplicate header paths, mismatched row widths, non-text cell values, and inputs outside its fixed row/column budgets. It does not fetch URLs, identify parcels, infer units, or establish the authenticity of a table.

## Evidence and editorial boundary

Callers must retain the archived source document, URL, retrieval timestamp and raw SHA-256 fingerprint separately. A successfully flattened table is a structural extraction result, not a verified land event. It must remain attached to its source evidence and pass parcel-level mapping and human review before use in reporting. No publication permission is created by parsing.

## Regression coverage

Run:

```bash
python -m pytest tests/test_land_notice_parser.py -q
```

The tests cover repeated leaf labels under distinct parent groups, rowspan handling, ambiguous headers, overlapping/incomplete spans, malformed types and extraction budgets.

## Known limitation

The helper is not yet wired into archived HTML table extraction or the land-monitor ingestion path. Current HTML tables remain review-only. Integration requires a source-specific fixture and proof that each extracted row maps to a parcel without inheriting unrelated metadata.


## 2026-12-29 engineering record

- Fixed integration baseline: `e7855f74438507fe9461ae13b47e651f332357f9`.
- Implementation branch: `eng/codex/grouped-land-table-parser`.
- Latest implementation commit: `3f701f6301175d7a3f08f36bc87ec7ef2176ab4a`.
- Draft integration PR: [#9](https://github.com/gengjudi007-max/codex/pull/9).
- Added parent-qualified labels only where repeated leaf names would otherwise collide, retained existing unique leaf keys for compatibility, and extended defensive validation and parser regression coverage.
- GitHub Actions push run #288 and PR run #289 were queued at the time of this record. No local test execution was available; acceptance remains pending until both required checks complete successfully.
- The parser remains a structural helper only. HTML table extraction is still review-only and not connected to parcel ingestion.


### CI correction history

- Initial PR CI runs #288 (push) and #289 (pull request) completed with failure. The regression log identified a backward-compatibility break: unique leaf keys such as `容积率` had been changed to parent-qualified names, breaking the existing review-only HTML extraction contract.
- Corrected the implementation to keep unique leaf labels unchanged and add parent qualification only when repeated leaf labels would otherwise collide. Updated the existing tests and this document.
- The corrected branch head is `3f701f6301175d7a3f08f36bc87ec7ef2176ab4a`. GitHub reports no status checks for this SHA yet; the prior failed runs are not evidence about the corrected code. A fresh CI run is still required before acceptance or merge.
