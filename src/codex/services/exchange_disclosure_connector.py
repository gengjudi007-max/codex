"""Strict, read-only normalization for official exchange disclosure payloads.

The adapter consumes an already retrieved response and never performs network
access. Callers must archive the original announcement bytes and provide their
SHA-256 fingerprint; normalization does not authenticate a source or authorize
publication.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Iterable

from codex.services.official_document_connector import validate_url

MAX_RECORDS = 500
HEX_DIGEST = re.compile(r"[0-9a-f]{64}")
CODE = re.compile(r"[0-9A-Za-z.]{2,20}")


def _required_text(value, field: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError("Invalid " + field)
    return value.strip()


def _announcement_date(value: str) -> str:
    raw = _required_text(value, "announcement date", 32)
    chinese = re.fullmatch(r"(\d{4})年(\d{1,2})月(\d{1,2})日", raw)
    try:
        return date(*map(int, chinese.groups())).isoformat() if chinese else date.fromisoformat(raw).isoformat()
    except ValueError as exc:
        raise ValueError("Invalid announcement date") from exc


class ExchangeDisclosureConnector:
    """Normalize official disclosure API records into provenance-bound items."""

    def normalize(self, payload: dict, *, source_url: str,
                  prior: Iterable[dict] = ()) -> dict:
        source_url = validate_url(source_url)
        if not isinstance(payload, dict):
            raise ValueError("Disclosure payload must be an object")
        records = payload.get("announcements", payload.get("data"))
        if not isinstance(records, list) or len(records) > MAX_RECORDS:
            raise ValueError("Invalid disclosure record collection")

        previous = {}
        for item in prior:
            if not isinstance(item, dict):
                raise ValueError("Invalid prior disclosure snapshot")
            key = self._identity(item)
            digest = item.get("document_sha256")
            if not isinstance(digest, str) or not HEX_DIGEST.fullmatch(digest):
                raise ValueError("Invalid prior document fingerprint")
            previous[key] = digest

        normalized, seen, duplicates, changed = [], {}, [], []
        for raw in records:
            if not isinstance(raw, dict):
                raise ValueError("Malformed disclosure record")
            issuer = _required_text(raw.get("issuer"), "issuer", 160)
            code = _required_text(raw.get("code"), "issuer code", 20)
            if not CODE.fullmatch(code):
                raise ValueError("Invalid issuer code")
            title = _required_text(raw.get("title"), "title", 500)
            announced = _announcement_date(raw.get("announcement_date"))
            document_url = validate_url(raw.get("document_url"))
            digest = raw.get("document_sha256")
            if not isinstance(digest, str) or not HEX_DIGEST.fullmatch(digest):
                raise ValueError("Invalid original-document fingerprint")
            item = {
                "issuer": issuer, "issuer_code": code, "title": title,
                "announcement_date": announced, "source_url": source_url,
                "document_url": document_url, "document_sha256": digest,
                "verification_status": "needs_check",
                "publication_authorized": False,
            }
            key = self._identity(item)
            if key in seen:
                if seen[key] == digest:
                    duplicates.append(item)
                    continue
                item["version_status"] = "changed"
                changed.append(item)
                normalized.append(item)
                seen[key] = digest
                continue
            seen[key] = digest
            old_digest = previous.get(key)
            if old_digest is None:
                item["version_status"] = "new"
            elif old_digest == digest:
                item["version_status"] = "unchanged"
            else:
                item["version_status"] = "changed"
                changed.append(item)
            normalized.append(item)
        return {
            "announcements": normalized,
            "duplicate_count": len(duplicates),
            "duplicates": duplicates,
            "changed": changed,
            "source_url": source_url,
            "live_connectivity_verified": False,
            "publication_authorized": False,
        }

    @staticmethod
    def _identity(item: dict) -> tuple:
        return (item.get("issuer_code"), item.get("announcement_date"),
                item.get("title"), item.get("document_url"))
