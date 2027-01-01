"""Validated, non-executing registry for official seven-city land sources.

The registry is a source directory, not proof of live reachability. Only cities
with a purpose-built discovery adapter are marked for bounded automated discovery.
All retrieval still requires the existing explicit authorization and gateway.
"""
from __future__ import annotations

import json
import ipaddress
from pathlib import Path
from urllib.parse import urlsplit

REQUIRED_CITIES = ("北京", "上海", "广州", "深圳", "杭州", "成都", "西安")
ALLOWED_KINDS = {"listing_index", "notice_reference", "procurement_portal_candidate"}
ADAPTER_CITIES = {"guangzhou": "广州", "xian": "西安"}
# One exact official Hangzhou notice URL needs a query-string identifier. It is
# reference-only: the registry has no adapter and never fetches this URL.
HANGZHOU_REFERENCE_HOST = "www.zjzrzyjy.com"
HANGZHOU_REFERENCE_QUERY = "detailId=2133449512147091456&type=true"


def load_land_source_registry(path: str | Path | None = None) -> dict:
    """Load and validate the checked-in registry without performing network I/O."""
    registry_path = Path(path) if path is not None else (
        Path(__file__).resolve().parents[3] / "config" / "land_official_sources.json"
    )
    try:
        data = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Unable to read land source registry") from exc

    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError("Unsupported land source registry schema")
    cities = data.get("cities")
    if not isinstance(cities, list) or len(cities) != len(REQUIRED_CITIES):
        raise ValueError("Registry must contain exactly seven city records")

    names = [item.get("city") if isinstance(item, dict) else None for item in cities]
    if len(set(names)) != len(names) or set(names) != set(REQUIRED_CITIES):
        raise ValueError("Registry city coverage is incomplete or duplicated")

    seen_urls = set()
    for city in cities:
        sources = city.get("sources")
        if not isinstance(sources, list) or not sources:
            raise ValueError("Each city must have at least one source")
        for source in sources:
            if not isinstance(source, dict):
                raise ValueError("Invalid source record")
            url_text, host = source.get("url"), source.get("host")
            kind = source.get("kind")
            adapter = source.get("adapter")
            automated = source.get("automated_discovery")
            live_verified = source.get("live_verified")
            if not isinstance(url_text, str) or not isinstance(host, str):
                raise ValueError("Source URL and host are required")
            if kind not in ALLOWED_KINDS:
                raise ValueError("Unsupported source kind")
            if not isinstance(automated, bool) or not isinstance(live_verified, bool):
                raise ValueError("Source verification flags must be booleans")

            parsed = urlsplit(url_text)
            try:
                ipaddress.ip_address(parsed.hostname or "")
                is_ip = True
            except ValueError:
                is_ip = False
            exact_hangzhou_reference = (
                city["city"] == "杭州"
                and kind == "notice_reference"
                and host == HANGZHOU_REFERENCE_HOST
                and parsed.query == HANGZHOU_REFERENCE_QUERY
                and adapter is None
                and automated is False
                and live_verified is False
            )
            if (parsed.scheme != "https" or parsed.hostname != host or is_ip
                    or parsed.username is not None or parsed.password is not None
                    or parsed.port not in (None, 443)
                    or (bool(parsed.query) and not exact_hangzhou_reference)
                    or parsed.fragment or not parsed.path.startswith("/")
                    or "\\" in url_text
                    or any(ord(char) < 32 for char in url_text)):
                raise ValueError("Source must be a canonical HTTPS URL on its declared host")
            if url_text in seen_urls:
                raise ValueError("Duplicate source URL")
            seen_urls.add(url_text)

            if adapter is None:
                if automated:
                    raise ValueError("Automated discovery requires a supported adapter")
            elif (not isinstance(adapter, str) or adapter not in ADAPTER_CITIES
                  or ADAPTER_CITIES[adapter] != city["city"]
                  or kind != "listing_index" or not automated):
                raise ValueError("Adapter is not approved for this city/source")

    return data


def list_land_sources(city: str | None = None) -> dict:
    """Return configured official source records without performing network I/O."""
    if city is not None and city not in REQUIRED_CITIES:
        raise ValueError("Unsupported city filter")
    data = load_land_source_registry()
    selected = [item for item in data["cities"] if city is None or item["city"] == city]
    all_sources = [source for item in selected for source in item["sources"]]
    return {
        "cities": selected,
        "live_connectivity_verified": bool(data.get("live_connectivity_verified"))
        and bool(all_sources) and all(source["live_verified"] for source in all_sources),
        "network_access_performed": False,
        "verification_status": "needs_check",
        "publication_authorized": False,
    }
