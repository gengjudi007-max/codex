# Structured land-notice table parser

`parse_archived_land_notice_tables()` maps explicit HTML table columns into the existing conservative land-notice field schema.

- Supports explicit parcel IDs, notice metadata supplied by the caller, starting/transaction prices, areas, FAR, public-facility terms and housing-sale conditions.
- Recognizes `配建设施`, `配套设施` and `配套建设` as aliases for the public-facilities field.
- Recognizes explicit `起始价（万元）`, `挂牌起始价（万元）`, `成交价（万元）` and `成交总价（万元）` labels. Values are unit-tagged only when they are plain numbers or correctly thousands-grouped numbers (for example `125,000`); the displayed number is preserved. Existing unit suffixes are not duplicated, and malformed comma grouping is not normalized.
- Preserves the raw-document SHA-256, source URL, decoded row values and parser field quotations.
- Duplicate semantic headers, missing required fields and incomplete metadata remain review items; ambiguity identifiers use the canonical field key (`public_facilities`) for downstream review consistency.
- Every row is marked `review_required`; no parser result authorizes publication or changes the durable land-review queue.
- The parser performs no network access. Callers must obtain the archived bytes through the existing explicitly authorized official-document gateway and pass the verified raw fingerprint.

Run the offline regression suite:

```bash
python -m pytest tests/test_land_notice_table_parser.py tests/test_land_notice_html.py tests/test_land_notice_parser.py -q
```
