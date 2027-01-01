"""Bounded parser for archived official Chinese listed-company disclosure feeds.

This module parses already-retrieved JSON feed documents. It performs no network
access; retrieval and exact-URL authorization remain the responsibility of the
existing ToolGateway and OfficialDocumentConnector.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping

from codex.services.official_document_connector import validate_url


def _text(value: Any, field: str, limit: int) -> str:
    if not isinstance(value, str):
        raise ValueError("Invalid disclosure field: " + field)
    value = value.strip()
    if not value or len(value) > limit:
        raise ValueError("Invalid disclosure field: " + field)
    return value


def parse_disclosure_feed(
    document: Mapping[str, Any],
    *,
    previous: Mapping[str, str] | None = None,
) -> list[dict[str, str]]:
    """Parse a JSON feed archived by the official-document gateway.

    Expected JSON shape: {"announcements": [{"issuer", "announcement_date",
    "title", "url"}, ...]}. Each record retains the archived feed URL and raw
    SHA-256. Duplicate identities in one feed are collapsed; a changed record
    with the same issuer/date/URL is labelled revised when a prior fingerprint
    is supplied. This is extraction, not issuer identity verification.
    """
    if not isinstance(document, Mapping):
        raise ValueError("Archived feed document is required")
    source_url = validate_url(_text(document.get("url"), "source_url", 2048))
    source_fingerprint = _text(document.get("raw_sha256"), "raw_sha256", 64).lower()
    if len(source_fingerprint) != 64 or any(c not in "0123456789abcdef" for c in source_fingerprint):
        raise ValueError("Invalid source fingerprint")
    raw_text = _text(document.get("text"), "text", 100_000)
    try:
        payload = json.loads(raw_text)
    except (TypeError, ValueError) as exc:
        raise ValueError("Disclosure feed is not valid JSON") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("announcements"), list):
        raise ValueError("Disclosure feed must contain an announcements array")
    items = payload["announcements"]
    if len(items) > 500:
        raise ValueError("Disclosure feed record budget exceeded")

    prior = previous or {}
    if not isinstance(prior, Mapping):
        raise ValueError("Previous fingerprint map must be a mapping")
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Disclosure record must be an object")
        issuer = _text(item.get("issuer"), "issuer", 200)
        announcement_date = _text(item.get("announcement_date"), "announcement_date", 32)
        title = _text(item.get("title"), "title", 500)
        url = validate_url(_text(item.get("url"), "url", 2048))
        canonical = json.dumps(
            {"issuer": issuer, "announcement_date": announcement_date,
             "title": title, "url": url},
            ensure_ascii=False, sort_keys=True, separators=(",", ":"),
        )
        fingerprint = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        identity = hashlib.sha256(
            (issuer + "\\0" + announcement_date + "\\0" + url).encode("utf-8")
        ).hexdigest()
        if identity in seen:
            continue
        seen.add(identity)
        old = prior.get(identity)
        status = "new" if old is None else ("unchanged" if old == fingerprint else "revised")
        results.append({
            "issuer": issuer,
            "announcement_date": announcement_date,
            "title": title,
            "url": url,
            "source_url": source_url,
            "source_fingerprint": source_fingerprint,
            "record_fingerprint": fingerprint,
            "identity": identity,
            "change_status": status,
        })
    return results
