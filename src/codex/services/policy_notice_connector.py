"""Conservative parser for versioned official policy notices.

The adapter parses already archived, gateway-approved documents only. It never
fetches URLs, infers missing dates, or grants publication approval.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Iterable

from codex.services.official_document_connector import MAX_TEXT, validate_url

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_DATE = re.compile(r"^(?:(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})|(\d{4})年(\d{1,2})月(\d{1,2})日)$")
_LABELS = {
    "发布机关": "issuer", "发文机关": "issuer", "制定机关": "issuer",
    "发布日期": "publication_date", "公布日期": "publication_date", "成文日期": "publication_date",
    "实施日期": "effective_date", "生效日期": "effective_date", "施行日期": "effective_date",
    "文号": "document_number", "文件标题": "title", "标题": "title",
    "公告类型": "document_action", "文件类型": "document_action",
}
_ACTIONS = {"原文": "original", "正式发布": "original", "更正": "correction", "勘误": "correction", "修订": "amendment", "修改": "amendment", "废止": "withdrawal", "撤销": "withdrawal", "停止执行": "withdrawal"}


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
        match = re.match(r"^([^：:]{1,24})[：:]\s*(\S(?:.*\S)?)\s*$", line)
        if not match:
            continue
        label, value = match.groups()
        key = _LABELS.get(label.strip())
        if key:
            candidates.setdefault(key, []).append((value.strip(), line))
    fields, quotes, review = {}, {}, []
    for key, entries in candidates.items():
        # Preserve every exact source line, including equivalent aliases and
        # conflicting values. A scalar is retained for the single-line case
        # for backwards compatibility with existing consumers.
        source_quotes = [quote for _, quote in entries]
        quote_value = source_quotes[0] if len(source_quotes) == 1 else source_quotes
        quotes[key] = quote_value
        if len({value for value, _ in entries}) != 1:
            review.append("conflicting_" + key)
            continue
        value = entries[0][0]
        if key in {"publication_date", "effective_date"}:
            normalized = _normalize_date(value)
            if normalized is None:
                review.append("invalid_" + key)
                continue
            fields[key] = normalized
        elif key == "document_action":
            action = _ACTIONS.get(value)
            if action is None:
                review.append("unrecognized_document_action")
                continue
            fields[key] = action
        else:
            fields[key] = value
    return fields, quotes, review


def parse_policy_notice(document: dict, *, project_id: str, prior_versions: Iterable[dict] = ()) -> dict:
    """Parse an archived notice and compare fingerprints within its project+URL scope."""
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
    if "issuer" not in fields:
        review.append("missing_issuer")
    if "publication_date" not in fields:
        review.append("missing_publication_date")
    if "effective_date" not in fields:
        review.append("missing_or_unverified_effective_date")
    if "document_action" not in fields:
        review.append("missing_or_unverified_document_action")
    version_status = "duplicate" if fingerprint in prior else ("changed" if prior else "first_seen")
    return {"project_id": project_id, "source_url": url, "raw_sha256": fingerprint,
            "version_status": version_status, "prior_fingerprints": sorted(set(prior)),
            "fields": fields, "quotes": quotes, "review_required": True,
            "review_items": sorted(set(review)), "publication_authorized": False}
