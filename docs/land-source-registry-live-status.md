# Land source registry: fail-closed aggregate status

## Change

The seven-city registry loader now validates the top-level
`live_connectivity_verified` field as a JSON boolean. It also rejects a
registry that claims complete live connectivity while any configured source
has `live_verified=false`.

This prevents a malformed string such as `"false"` from being treated as a
truthy status and prevents an aggregate green status from masking an
unverified city/source. The existing source-level flags remain the evidence
boundary; this change does not mark any source as live verified or perform
network access.

## Regression coverage

Added tests for:
- non-boolean aggregate status;
- aggregate live status with one or more unverified sources.

Required command: `python -m pytest tests/test_land_source_registry.py -q`.

## Provenance and limits

Fixed base: `11b5828082da4e4c519a3c423ca512fd0eafb19c` (integration head
recorded in the delivery checklist on 2026-12-31).

Code commit: `33af20263e8e4b1ad50a3d28f03b645390a9c364`.
Test commit: `5f98cc6226da76fda03b4c5cc0d2a05fbdbdf1ee`.

Tests have not been executed in this automation environment. GitHub Actions
must run on the Draft PR before acceptance. No live connectivity, model API,
or production readiness is claimed.
