# Structured land-notice table parser

`parse_archived_land_notice_tables()` maps explicit HTML table columns into the existing conservative land-notice field schema.

- Supports explicit parcel IDs, notice metadata supplied by the caller, starting/transaction prices, areas, FAR, public-facility terms and housing-sale conditions.
- Recognizes explicit public-facility headers `配建设施`, `配套设施`, `配套建设`, `公建配套要求`, `公建配套建设要求`, `配套公建` and `公共服务设施` as aliases for the public-facilities field.\n- Recognizes `住房销售条件`, `商品住房销售方式` and `住宅销售方式` as explicit aliases for the housing-sale condition field. Duplicate aliases targeting the same semantic field remain ambiguous and are not silently resolved.
- Preserves the raw-document SHA-256, source URL, decoded row values and parser field quotations.
- Duplicate semantic headers, missing required fields and incomplete metadata remain review items; ambiguity identifiers use the canonical field key (`public_facilities`) for downstream review consistency.
- Every row is marked `review_required`; no parser result authorizes publication or changes the durable land-review queue.
- The parser performs no network access. Callers must obtain the archived bytes through the existing explicitly authorized official-document gateway and pass the verified raw fingerprint.

Run the offline regression suite:

```bash\npython -m pytest tests/test_land_notice_table_parser.py tests/test_land_notice_html.py tests/test_land_notice_parser.py -q\n```
