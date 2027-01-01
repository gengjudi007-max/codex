# Land notice parser alias increment — 2027-01-01

- Fixed baseline: `upgrade/newsroom-os-3-astra` at `11b5828082da4e4c519a3c423ca512fd0eafb19c`.
- Independent branch: `eng/codex/land-parser-facility-aliases-20270101`.
- Change: accept explicitly labelled `配建设施`, `公共配套设施`, and `公共服务设施` as public-facility fields; accept explicitly labelled housing sales mode/requirement aliases as sales-condition fields.
- Evidence policy: preserve the exact source label and quotation; conflicting aliases remain review-required and are never resolved by inference.
- Tests added: positive extraction/quotation preservation and conflicting facility aliases.
- Validation: awaiting dedicated GitHub Actions; no local checkout execution is claimed.
- Scope boundary: parser normalization only. This does not claim HTML/PDF extraction, live official-source connectivity, automatic legal interpretation, or publication authorization.
- Safety: no secrets, private reporting materials, local database, network retrieval, merge, or deployment.
- Next: run `python -m pytest tests/test_land_notice_parser.py -q` in CI and integrate only after passing.
