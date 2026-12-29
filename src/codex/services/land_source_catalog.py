"""Validated catalogue of official land-notice source references.

The catalogue is configuration, not live-coverage evidence. Only cities with
an implemented bounded discovery adapter may be returned as enabled sources.
No network access occurs in this module.
"""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

REQUIRED_CITIES = ("北京", "上海", "广州", "深圳", "杭州", "成都", "西安")
DISCOVERY_CITIES = frozenset({"广州", "西安"})
SOURCE_STATES = frozenset({
    "reference_only",
    "offline_parser_tested_live_unverified",
    "candidate_needs_endpoint_validation",
})
SOURCE_KINDS = frozenset({"listing_index", "notice_reference", "document_reference", "listing_candidate"})


def _validate_https_url(value: object) -> str:
    if not isinstance(value, str) or len(value) > 2048 or any(c.isspace() for c in value):
        raise ValueError("Source URL must be a bounded HTTPS URL")
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.port not in (None, 443) or parsed.fragment):
        raise ValueError("Source URL must use HTTPS without credentials, custom ports or fragments")
    return value


def validate_catalog(payload: object) -> dict:
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValueError("Unsupported land source catalogue schema")
    cities = payload.get("cities")
    if not isinstance(cities, list) or len(cities) != len(REQUIRED_CITIES):
        raise ValueError("Catalogue must contain exactly seven priority cities")
    names = [entry.get("city") if isinstance(entry, dict) else None for entry in cities]
    if len(set(names)) != len(REQUIRED_CITIES) or set(names) != set(REQUIRED_CITIES):
        raise ValueError("Catalogue city set is incomplete or duplicated")
    for entry in cities:
        sources = entry.get("sources")
        if not isinstance(sources, list) or not sources:
            raise ValueError("Each city must have at least one source reference")
        ids = []
        for source in sources:
            if not isinstance(source, dict):
                raise ValueError("Source entries must be objects")
            source_id = source.get("id")
            if not isinstance(source_id, str) or not source_id.strip():
                raise ValueError("Source ID is required")
            ids.append(source_id)
            _validate_https_url(source.get("url"))
            if source.get("kind") not in SOURCE_KINDS or source.get("state") not in SOURCE_STATES:
                raise ValueError("Unsupported source kind or state")
            if type(source.get("discovery_supported")) is not bool or type(source.get("live_verified")) is not bool:
                raise ValueError("Source capability flags must be booleans")
            if not isinstance(source.get("coverage"), str) or not source["coverage"].strip():
                raise ValueError("Source coverage note is required")
            city = entry["city"]
            if source["discovery_supported"] and city not in DISCOVERY_CITIES:
                raise ValueError("Discovery is not implemented for this city")
            if source["discovery_supported"] and source["state"] != "offline_parser_tested_live_unverified":
                raise ValueError("Enabled discovery must disclose offline-only validation")
            if source["live_verified"]:
                raise ValueError("Live source verification requires a separate recorded validation workflow")
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate source ID within city")
    return payload


def load_land_source_catalog(path: str | Path | None = None) -> dict:
    """Load and validate the repository catalogue, returning parsed JSON."""
    if path is None:
        path = Path(__file__).resolve().parents[3] / "config" / "land-city-sources.json"
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Unable to read land source catalogue") from exc
    return validate_catalog(payload)


def list_discovery_sources(city: str | None = None, path: str | Path | None = None) -> list[dict]:
    """Return only explicitly enabled discovery references, never candidate URLs."""
    catalogue = load_land_source_catalog(path)
    if city is not None and city not in REQUIRED_CITIES:
        raise ValueError("Unknown priority city")
    results = []
    for entry in catalogue["cities"]:
        if city is not None and entry["city"] != city:
            continue
        for source in entry["sources"]:
            if source["discovery_supported"]:
                results.append({"city": entry["city"], **source})
    return results
