# Structured land-notice table parser

`parse_archived_land_notice_tables()` maps explicit HTML table columns into the conservative land-notice schema.

- Public-facility aliases: `配建设施`, `配套设施`, `配套建设`, `公建配套要求`, `公建配套建设要求`, `配套公建`, `公共服务设施`.
- Housing-sale aliases: `商品住房销售条件`, `销售条件`, `住房销售条件`, `商品住房销售方式`, `住宅销售方式`.
- Duplicate headers mapping to the same semantic field remain ambiguous and are flagged for review; the parser does not choose one silently.
- Original-document SHA-256, source URL, decoded row values and field quotations are preserved.
- Every parcel remains `review_required`; parsing never authorizes publication.
- The parser performs no network access. Callers must obtain archived bytes through the explicitly authorized official-document gateway.

Run the regression suite:

```bash
python -m pytest tests/test_land_notice_table_parser.py tests/test_land_notice_html.py tests/test_land_notice_parser.py -q
```

