# Structured land-notice table parser

`parse_archived_land_notice_tables()` maps explicit HTML table columns into the existing conservative land-notice field schema.

- Supports explicit parcel IDs, notice metadata supplied by the caller, starting/transaction prices, areas, FAR, land-use labels, public-facility terms and housing-sale conditions.\n- Recognizes `土地用途`, `用地性质` and `土地性质` as aliases for `land_use`; conflicting values are removed and retained as review issues.
- Recognizes `配建设施`, `配套设施` and `配套建设` as aliases for the public-facilities field.
- Preserves the raw-document SHA-256, source URL, decoded row values and parser field quotations.
- Duplicate semantic headers, missing required fields and incomplete metadata remain review items; ambiguity identifiers use canonical field keys (`public_facilities`, `land_use`) for downstream review consistency.
- Every row is marked `review_required`; no parser result authorizes publication or changes the durable land-review queue.
- The parser performs no network access. Callers must obtain the archived bytes through the existing explicitly authorized official-document gateway and pass the verified raw fingerprint.

Run the offline regression suite:

```bash\npython -m pytest tests/test_land_notice_table_parser.py tests/test_land_notice_html.py tests/test_land_notice_parser.py -q\n```
