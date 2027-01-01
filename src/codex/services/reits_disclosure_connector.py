"""Conservative parser for archived public REIT disclosure extracts.

No network access, financial calculation, or publication authorization is performed.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence

from codex.services.official_document_connector import validate_url

MAX_ARCHIVE_BYTES = 2_000_000
MAX_METRICS = 500
_SHA256 = re.compile(r"[a-f0-9]{64}")


def parse_reits_disclosure(
    archived_bytes: bytes,
    *,
    prior_versions: Sequence[Mapping[str, object]] = (),
) -> dict:
    """Parse a verified JSON archive and retain reported values with evidence.

    Expected JSON fields: fund_code, report_period, source_url, source_text,
    items. Each item requires metric, value, unit and an exact quote occurring
    in the separate source_text field, never merely in its own metadata.
    """
    if not isinstance(archived_bytes, bytes) or not archived_bytes:
        raise ValueError("Archived document must be non-empty bytes")
    if len(archived_bytes) > MAX_ARCHIVE_BYTES:
        raise ValueError("Archived document exceeds the size budget")
    digest = hashlib.sha256(archived_bytes).hexdigest()
    try:
        text = archived_bytes.decode("utf-8")
        document = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Archived REIT disclosure must be valid UTF-8 JSON") from exc
    if not isinstance(document, dict):
        raise ValueError("Archived REIT disclosure must be a JSON object")

    fund_code = document.get("fund_code")
    period = document.get("report_period")
    source_url = document.get("source_url")
    source_text = document.get("source_text")
    items = document.get("items")
    if not isinstance(fund_code, str) or not re.fullmatch(r"[A-Za-z0-9.]{4,20}", fund_code):
        raise ValueError("Invalid REIT fund code")
    if not isinstance(period, str) or not re.fullmatch(r"20\d{2}(?:Q[1-4]|H[12]|FY)", period):
        raise ValueError("Invalid explicit reporting period")
    validate_url(source_url)
    if not isinstance(source_text, str) or not source_text.strip():
        raise ValueError("A separate non-empty source_text evidence field is required")
    if len(source_text.encode("utf-8")) > MAX_ARCHIVE_BYTES:
        raise ValueError("Source text exceeds the size budget")
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_METRICS:
        raise ValueError("Invalid REIT metric count")

    history_by_metric: dict[str, set[str]] = {}
    if not isinstance(prior_versions, Sequence) or isinstance(prior_versions, (str, bytes)):
        raise ValueError("Prior versions must be a sequence")
    for previous in prior_versions:
        if not isinstance(previous, Mapping):
            raise ValueError("Prior version records must be objects")
        if (previous.get("fund_code"), previous.get("report_period"),
                previous.get("source_url")) != (fund_code, period, source_url):
            continue
        old_digest = previous.get("raw_sha256")
        old_metric = previous.get("metric")
        if not isinstance(old_digest, str) or not _SHA256.fullmatch(old_digest):
            raise ValueError("Invalid prior document fingerprint")
        if not isinstance(old_metric, str) or not old_metric.strip():
            raise ValueError("Invalid prior metric identity")
        history_by_metric.setdefault(old_metric.strip(), set()).add(old_digest)

    seen = set()
    records = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("REIT metric item must be an object")
        metric, value, unit, quote = (
            item.get("metric"), item.get("value"), item.get("unit"), item.get("quote")
        )
        if any(not isinstance(v, str) or not v.strip() for v in (metric, value, unit, quote)):
            raise ValueError("Metric, value, unit and quotation must be non-empty strings")
        if len(metric) > 160 or len(value) > 160 or len(unit) > 80 or len(quote) > 2000:
            raise ValueError("REIT metric field exceeds its size budget")
        if quote not in source_text:
            raise ValueError("Metric quotation is not present in the separate source text")
        identity = metric.strip()
        if identity in seen:
            raise ValueError("Duplicate metric requires separate human reconciliation")
        seen.add(identity)
        prior_digests = history_by_metric.get(identity, set())
        version_status = "new" if not prior_digests else (
            "unchanged" if digest in prior_digests else "revised"
        )
        records.append({
            "fund_code": fund_code,
            "report_period": period,
            "metric": identity,
            "value": value.strip(),
            "unit": unit.strip(),
            "value_type": "reported",
            "source_url": source_url,
            "raw_sha256": digest,
            "quote": quote,
            "version_status": version_status,
            "review_required": True,
            "publication_authorized": False,
        })

    return {
        "fund_code": fund_code,
        "report_period": period,
        "source_url": source_url,
        "raw_sha256": digest,
        "records": records,
        "review_required": True,
        "publication_authorized": False,
    }
