# 2027-01-01 — REIT quotation evidence repair

- Fixed base: `f0c118cfee5fad149cffcc97865ab2a094e54132`, the current REIT parser PR #73 delivery-record head, based on Draft PR #8 integration head `11b5828082da4e4c519a3c423ca512fd0eafb19c`.
- GitHub Actions run #847 (ID `53173092760`) for PR #73 failed in `Run Smoke Tests`. The dedicated REIT parser test suite had 7 passed and 1 failed: `test_rejects_quote_not_present_in_original_archive`. Root cause: the parser checked a quote against the complete JSON envelope, so a quote could validate against its own metadata field.
- Repaired the evidence boundary: each archived JSON extract must now contain a separate non-empty `source_text` field; each metric quotation must occur verbatim in that field. A quote appearing only in its own metric metadata is rejected. The source text is size-bounded, and all results remain review-required and publication-unauthorized.
- Added regression coverage for quote mismatch and missing `source_text`; updated operator documentation to distinguish the JSON-envelope SHA-256 from upstream original-document provenance.
- Commits: parser `537025caaae82199c0da5f505ea6d807ef1396c4`; tests `4d491854fc56e11d7c76ded6e65a64a590b422ac`; docs `783f2b5cacc751b365229a6754882aa44c8be62b`.
- Validation: no local trusted checkout is available in this run. A new PR is required to trigger CI. Do not mark the repair accepted until the dedicated REIT test suite and Python 3.9/3.12 matrix pass.
- Safety: no network retrieval, secrets, private data, main/integration branch mutation, merge, deployment or publication.
- Next: open a Draft PR targeting `upgrade/newsroom-os-3-astra`; inspect its dedicated and full CI; then review the REIT parser's upstream archive provenance contract before integration.
