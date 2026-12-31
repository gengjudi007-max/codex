"""Bounded, review-only parser for archived Chinese listed-company disclosures.
Retrieval must use the approved official document gateway; no network here.
"""
from __future__ import annotations
import hashlib
import re
from datetime import date
from typing import Iterable
from codex.services.official_document_connector import MAX_TEXT, validate_url

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_DATE = re.compile(r"^(?:(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})|(\d{4})年(\d{1,2})月(\d{1,2})日)$")
_LABELS = {"公司名称":"issuer","发行人":"issuer","上市公司":"issuer","公告标题":"title","标题":"title","公告日期":"announcement_date","发布日期":"announcement_date","公告编号":"announcement_number","公告类别":"category","公告类型":"category"}

def _date_value(value: str) -> str | None:
    match = _DATE.fullmatch(value.strip())
    if not match: return None
    parts = match.groups()
    year, month, day = parts[:3] if parts[0] else parts[3:]
    try: return date(int(year), int(month), int(day)).isoformat()
    except ValueError: return None

def _labelled_fields(text: str) -> tuple[dict, dict, list[str]]:
    values: dict[str, list[tuple[str, str]]] = {}
    for line in text.splitlines():
        match = re.match(r"^([^：:]{1,24})[：:]\s*(\S(?:.*\S)?)\s*$", line.strip())
        if match:
            key = _LABELS.get(match.group(1).strip())
            if key: values.setdefault(key, []).append((match.group(2).strip(), line.strip()))
    fields, quotes, review = {}, {}, []
    for key, entries in values.items():
        if len({value for value, _ in entries}) != 1:
            review.append("conflicting_" + key); continue
        value, quote = entries[0]
        if key == "announcement_date":
            normalized = _date_value(value)
            if normalized is None:
                review.append("invalid_announcement_date"); quotes[key] = quote; continue
            value = normalized
        fields[key] = value; quotes[key] = quote
    return fields, quotes, review

def parse_exchange_disclosure(document: dict, *, project_id: str, prior_versions: Iterable[dict] = ()) -> dict:
    """Parse gateway-archived evidence and compare versions within project+URL scope."""
    if not isinstance(project_id, str) or not project_id.strip() or len(project_id) > 120:
        raise ValueError("A valid project scope is required")
    if not isinstance(document, dict): raise ValueError("Document must be an object")
    url = document.get("url")
    if not isinstance(url, str): raise ValueError("Document URL is required")
    validate_url(url)
    text = document.get("text")
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
        raise ValueError("Document text is empty or oversized")
    fingerprint = document.get("raw_sha256")
    if not isinstance(fingerprint, str) or not _SHA256.fullmatch(fingerprint):
        raise ValueError("A valid original-document SHA-256 is required")
    raw_body = document.get("raw_body")
    fingerprint_verified = False
    text_matches_raw_bytes = None
    if raw_body is not None:
        if not isinstance(raw_body, bytes):
            raise ValueError("Archived raw_body must be bytes")
        if hashlib.sha256(raw_body).hexdigest() != fingerprint:
            raise ValueError("Original-document fingerprint mismatch")
        fingerprint_verified = True
        # A valid digest proves the archived bytes, not that separately supplied
        # extracted text came from those bytes. Only byte-identical text is
        # independently bound here; PDF/HTML extraction remains review-only.
        text_matches_raw_bytes = raw_body == text.encode("utf-8")
    prior = []
    for item in prior_versions:
        if not isinstance(item, dict): raise ValueError("Prior version records must be objects")
        if item.get("project_id") != project_id or item.get("url") != url: continue
        old = item.get("raw_sha256")
        if not isinstance(old, str) or not _SHA256.fullmatch(old):
            raise ValueError("Invalid prior document fingerprint")
        prior.append(old)
    fields, quotes, review = _labelled_fields(text)
    if not fingerprint_verified:
        review.append("raw_fingerprint_not_reverified")
    if text_matches_raw_bytes is False:
        review.append("extracted_text_not_byte_identical_to_original")
    for required in ("issuer", "title", "announcement_date"):
        if required not in fields: review.append("missing_or_unverified_" + required)
    status = "duplicate" if fingerprint in prior else ("changed" if prior else "first_seen")
    return {"project_id":project_id,"source_url":url,"raw_sha256":fingerprint,
            "version_status":status,"prior_fingerprints":sorted(set(prior)),
            "fingerprint_verified":fingerprint_verified,
            "text_matches_raw_bytes":text_matches_raw_bytes,
            "fields":fields,"quotes":quotes,"review_required":True,
            "review_items":sorted(set(review)),"publication_authorized":False}
