# 2027-01-01 UTC — REIT source quotation evidence repair

- Fixed integration base: `11b5828082da4e4c519a3c423ca512fd0eafb19c` (Draft PR #8 head).
- The first PR #73 CI run #847 (ID `53173092760`) failed in the Smoke Tests step. The dedicated REIT test file had 7 passed and 1 failed: `test_rejects_quote_not_present_in_original_archive`. The assertion exposed a real evidence-integrity defect: the parser searched the complete JSON envelope, allowing a quote to match its own metadata field.
- The PR #73 branch already contained a partial correction requiring `source_text` and checking quotations against it, but lacked a regression for missing source text and the documentation did not fully state the provenance boundary. The integration owner added the missing regression and clarified that the JSON-envelope SHA-256 is not a substitute for upstream original-document provenance.
- Additional test commit: `421ce148da6f21ea4135e69be3692fbd7b6455d4`.
- Documentation commit: `26499a1f8745f1a04f192d0bd212c7a69c7fa8c2`.
- Validation: GitHub Actions must rerun after these commits. The earlier failure remains recorded; the correction is not accepted until the new dedicated REIT test step and full integration-branch matrix pass.
- No local trusted checkout, live exchange retrieval, model API call, credentials, private data, integration/main mutation, merge, deployment or publication.
- Next: inspect PR #73 Actions after the updated head; inspect and resolve any new failure logs before acceptance.
