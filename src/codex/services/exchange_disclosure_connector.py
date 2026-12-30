"""Review-only parser for archived Chinese listed-company disclosures.

This module consumes documents already fetched and archived through the approved
official-document gateway. It never performs network access or authorizes publication.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Iterable

from codex.services.official_document_connector import MAX_TEXT, validate_url

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_DATE = re.compile(
    r"^(?:(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})|(\d{4})年(\d{1,2})月(\d{1,2})日)$"
)
_LABELS = {
    "公司名称": "issuer",
    "发行人": "issuer",
    "上市公司": "issuer",
    "证券简称": "issuer",
    "证券代码": "security_code",
    "股票代码": "security_code",
    "发布日期": "announcement_date",
    "公告日期": "announcement_date",
    "披露日期": "announcement_date",
    "公告标题": "title",
    "文件标题": "title",
    "标题": "title",
    "公告编号": "document_number",
    "公告类别": "category",
    "公告类型": "category",
}


def _normalize_date(value: str) -> str | None:
    match = _DATE.fullmatch(value.strip())
    if not match:
        return None
    groups = match.groups()
    year, month, day = groups[:3] if groups[0] else groups[3:]
    try:
        return date(int(year), int(month), int(day)).isoformat()
    except ValueError:
        return None


def _extract_fields(text: str) -> tuple[dict, dict, list[str]]:
    candidates: dict[str, list[tuple[str, str]]] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        match = re.match(r"^([^：:]{1,24})[：:]\\s*(\\S(?:.*\\S)?)\\s*$", line)
        if not match:
            continue
        label, value = match.groups()
        key = _LABELS.get(label.strip())
        if key:
            candidates.setdefault(key, []).append((value.strip(), line))

    fields, quotes, review = {}, {}, []
    for key, entries in candidates.items():
        source_quotes = [quote for _, quote in entries]
        if len({value for value, _ in entries}) != 1:
            review.append("conflicting_" + key)
            quotes[key] = source_quotes
            continue
        value = entries[0][0]
        if key == "announcement_date":
            normalized = _normalize_date(value)
            if normalized is None:
                review.append("invalid_announcement_date")
                quotes[key] = source_quotes[0] if len(source_quotes) == 1 else source_quotes
                continue
            fields[key] = normalized
        else:
            fields[key] = value
        # Preserve every source line when equivalent labels repeat; do not silently
        # discard provenance merely because the normalized values happen to match.
        quotes[key] = source_quotes[0] if len(source_quotes) == 1 else source_quotes
    return fields, quotes, review


def parse_exchange_disclosure(
    document: dict,
    *,
    project_id: str,
    prior_versions: Iterable[dict] = (),
) -> dict:
    """Parse an archived disclosure and compare versions within exact project+URL scope."""
    if not isinstance(project_id, str) or not project_id.strip() or len(project_id) > 120:
        raise ValueError("A valid project scope is required")
    if not isinstance(document, dict):
        raise ValueError("Document must be an object")
    url = document.get("url")
    if not isinstance(url, str):
        raise ValueError("Document URL is required")
    validate_url(url)
    text = document.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
        raise ValueError("Document text is empty or oversized")
    fingerprint = document.get("raw_sha256")
    if not isinstance(fingerprint, str) or not _SHA256.fullmatch(fingerprint):
        raise ValueError("A valid original-document SHA-256 is required")

    prior = []
    for item in prior_versions:
        if not isinstance(item, dict):
            raise ValueError("Prior version records must be objects")
        if item.get("project_id") != project_id or item.get("url") != url:
            continue
        old = item.get("raw_sha256")
        if not isinstance(old, str) or not _SHA256.fullmatch(old):
            raise ValueError("Invalid prior document fingerprint")
        prior.append(old)

    fields, quotes, review = _extract_fields(text)
    for required in ("issuer", "announcement_date", "title"):
        if required not in fields:
            review.append("missing_" + required)
    if "security_code" not in fields:
        review.append("missing_security_code")

    if fingerprint in prior:
        version_status = "duplicate"
    elif prior:
        version_status = "changed"
    else:
        version_status = "first_seen"

    return {
        "project_id": project_id,
        "source_url": url,
        "raw_sha256": fingerprint,
        "version_status": version_status,
        "prior_fingerprints": sorted(set(prior)),
        "fields": fields,
        "quotes": quotes,
        "review_required": True,
        "review_items": sorted(set(review)),
        "publication_authorized": False,
    }
