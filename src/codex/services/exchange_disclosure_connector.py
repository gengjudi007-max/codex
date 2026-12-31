"""Offline normalization for gateway-fetched Chinese exchange disclosures.

This module never performs network requests. Callers must obtain original bytes
through the approved source gateway and pass the verified source URL and bytes.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date
from urllib.parse import urlsplit

ALLOWED_HOSTS = {
    "cninfo": {"www.cninfo.com.cn"},
    "sse": {"www.sse.com.cn"},
    "szse": {"www.szse.cn"},
    "bse": {"www.bse.cn"},
}
MAX_RECORDS = 1000
MAX_DOCUMENT_BYTES = 20 * 1024 * 1024
DATE_RE = re.compile(r"^\\d{4}-\\d{2}-\\d{2}$")
FINGERPRINT_KEY_RE = re.compile(r"^(cninfo|sse|szse|bse):[A-Za-z0-9._-]{1,32}:[A-Za-z0-9._-]{1,100}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _valid_source_url(exchange: str, url: str) -> bool:
    hosts = ALLOWED_HOSTS.get(exchange)
    if not hosts or not isinstance(url, str):
        return False
    try:
        parsed = urlsplit(url)
        return (
            parsed.scheme == "https"
            and parsed.hostname in hosts
            and parsed.username is None
            and parsed.password is None
            and parsed.port in (None, 443)
            and bool(parsed.path)
            and not parsed.fragment
        )
    except ValueError:
        return False


def _validate_previous_fingerprints(exchange: str, fingerprints: object) -> dict[str, str]:
    if fingerprints is None:
        return {}
    if not isinstance(fingerprints, dict):
        raise ValueError("Invalid previous fingerprint index")
    for key, digest in fingerprints.items():
        if (not isinstance(key, str) or not FINGERPRINT_KEY_RE.fullmatch(key)
                or not key.startswith(exchange + ":")
                or not isinstance(digest, str) or not SHA256_RE.fullmatch(digest)):
            raise ValueError("Previous fingerprint index must contain valid same-exchange keys and SHA-256 digests")
    return fingerprints


def normalize_exchange_disclosures(
    records: list[dict],
    *,
    exchange: str,
    previous_fingerprints: dict[str, str] | None = None,
) -> dict:
    """Normalize bounded metadata plus original document bytes into review items.

    A stable key requires issuer_code and announcement_id. Missing or ambiguous
    metadata is returned as a review item; it is never silently discarded.
    Fingerprints always cover the original bytes, not extracted text.
    """
    if exchange not in ALLOWED_HOSTS:
        raise ValueError("Unsupported exchange")
    if not isinstance(records, list) or len(records) > MAX_RECORDS:
        raise ValueError("Disclosure batch exceeds record budget")
    previous = _validate_previous_fingerprints(exchange, previous_fingerprints)

    items, reviews, seen = [], [], set()
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            reviews.append({"index": index, "issues": ["invalid:record"]})
            continue
        issuer = record.get("issuer")
        issuer_code = record.get("issuer_code")
        announcement_id = record.get("announcement_id")
        title = record.get("title")
        published_at = record.get("published_at")
        source_url = record.get("source_url")
        raw_document = record.get("raw_document")
        issues = []
        if not isinstance(issuer, str) or not issuer.strip():
            issues.append("missing:issuer")
        if not isinstance(issuer_code, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,32}", issuer_code):
            issues.append("invalid:issuer_code")
        if not isinstance(announcement_id, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", announcement_id):
            issues.append("invalid:announcement_id")
        if not isinstance(title, str) or not title.strip() or len(title) > 500:
            issues.append("invalid:title")
        if not isinstance(published_at, str) or not DATE_RE.fullmatch(published_at):
            issues.append("invalid:published_at")
        else:
            try:
                date.fromisoformat(published_at)
            except ValueError:
                issues.append("invalid:published_at")
        if not _valid_source_url(exchange, source_url):
            issues.append("unapproved:source_url")
        if not isinstance(raw_document, bytes) or not raw_document or len(raw_document) > MAX_DOCUMENT_BYTES:
            issues.append("invalid:original_document")
        if issues:
            reviews.append({"index": index, "issues": issues})
            continue

        key = exchange + ":" + issuer_code + ":" + announcement_id
        if key in seen:
            reviews.append({"index": index, "key": key, "issues": ["duplicate:batch_key"]})
            continue
        seen.add(key)
        digest = hashlib.sha256(raw_document).hexdigest()
        old_digest = previous.get(key)
        status = "new" if old_digest is None else ("unchanged" if old_digest == digest else "revised")
        items.append({
            "key": key,
            "exchange": exchange,
            "issuer": issuer.strip(),
            "issuer_code": issuer_code,
            "announcement_id": announcement_id,
            "title": title.strip(),
            "published_at": published_at,
            "source_url": source_url,
            "original_sha256": digest,
            "previous_sha256": old_digest,
            "change_status": status,
            "review_required": True,
            "publication_authorized": False,
        })
    return {
        "items": items,
        "reviews": reviews,
        "status": "partial" if reviews else "ok",
        "publication_authorized": False,
        "network_accessed": False,
    }
