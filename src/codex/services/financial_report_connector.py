"""Evidence-preserving parser for already archived financial-report metric JSON.

This module performs no network access and never authorizes publication.
"""
from __future__ import annotations

import hashlib
import json
import re
from urllib.parse import urlsplit

MAX_ARCHIVE_BYTES = 2 * 1024 * 1024
_PERIOD = re.compile(r"^(?:20\d{2})(?:Q[1-4]|年度|年报|中报|半年报|一季报|三季报)$")


def parse_financial_report_records(
    raw: bytes,
    *,
    source_url: str,
    allowed_hosts: set[str] | frozenset[str],
    prior_fingerprints: dict[str, str] | None = None,
    max_bytes: int = MAX_ARCHIVE_BYTES,
) -> dict:
    """Parse an archived report extract into review-only, source-backed metrics.

    Expected JSON shape:
      {"issuer": "...", "report_period": "2026Q3", "items": [
        {"metric": "...", "value": "...", "unit": "...", "quote": "..."}
      ]}
    Values are preserved as strings; no numeric coercion or financial calculation
    is attempted. Fingerprint keys are source_url|period|metric.
    """
    if not isinstance(raw, bytes):
        raise TypeError("raw must be bytes")
    if not raw or len(raw) > min(max_bytes, MAX_ARCHIVE_BYTES):
        raise ValueError("archive is empty or exceeds the configured byte limit")
    parsed = urlsplit(source_url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
        or parsed.hostname.lower() not in {h.lower() for h in allowed_hosts}
    ):
        raise ValueError("source URL is not an approved credential-free HTTPS URL")
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("archive must be valid UTF-8 JSON") from exc
    if not isinstance(document, dict):
        raise ValueError("report document must be an object")
    issuer = document.get("issuer")
    period = document.get("report_period")
    items = document.get("items")
    if not isinstance(issuer, str) or not issuer.strip():
        raise ValueError("issuer is required")
    if not isinstance(period, str) or not _PERIOD.fullmatch(period):
        raise ValueError("report_period must be an explicit supported period")
    if not isinstance(items, list) or not items or len(items) > 500:
        raise ValueError("items must contain 1 to 500 metrics")
    digest = hashlib.sha256(raw).hexdigest()
    prior = prior_fingerprints or {}
    seen: set[str] = set()
    records = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("each metric item must be an object")
        metric, value, unit, quote = (
            item.get("metric"), item.get("value"), item.get("unit"), item.get("quote")
        )
        if not all(isinstance(v, str) and v.strip() for v in (metric, value, unit, quote)):
            raise ValueError("metric, value, unit and source quote are required")
        metric = metric.strip()
        key = f"{source_url}|{period}|{metric}"
        duplicate = key in seen
        seen.add(key)
        previous = prior.get(key)
        status = "new" if previous is None else ("unchanged" if previous == digest else "revised")
        records.append({
            "issuer": issuer.strip(),
            "report_period": period,
            "metric": metric,
            "value": value.strip(),
            "unit": unit.strip(),
            "source_url": source_url,
            "raw_sha256": digest,
            "source_quote": quote.strip(),
            "version_status": status,
            "review_required": True,
            "publication_authorized": False,
            "ambiguity": "duplicate_metric_in_document" if duplicate else None,
        })
    return {
        "issuer": issuer.strip(),
        "report_period": period,
        "source_url": source_url,
        "raw_sha256": digest,
        "records": records,
        "publication_authorized": False,
    }
