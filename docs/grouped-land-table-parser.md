# Grouped land-notice table parsing

## Scope

The parser helper `parse_grouped_table_rows` converts an explicitly supplied HTML-table header grid into row dictionaries. Header cells are represented as `(text, rowspan, colspan)` triples. It preserves the full parent-to-leaf header path, so repeated leaf labels under different groups (for example, separate land-area and floor-area columns) remain distinct.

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
