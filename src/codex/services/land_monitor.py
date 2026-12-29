"""Incremental, evidence-linked land notice monitoring of approved documents.

A run covers only its supplied URLs, never the entire city market. Parser
candidates and failures remain review items, not verified market events.
"""
from __future__ import annotations

import json
from urllib.parse import urlsplit

from codex.services.land_notice_parser import parse_land_notice, parse_labelled_parcel_blocks
from codex.services.land_notice_registry import LandNoticeRegistry
from codex.services.tool_gateway import ToolGateway

CITY_HOSTS = {
    "北京": ("ghzrzyw.beijing.gov.cn", "ggzyfw.beijing.gov.cn"),
    "上海": ("ghzyj.sh.gov.cn", "biz.ghzyj.sh.gov.cn"),
    "广州": ("ghzyj.gz.gov.cn", "www.gzns.gov.cn", "www.conghua.gov.cn"),
    "深圳": ("pnr.sz.gov.cn", "www.lg.gov.cn"),
    "杭州": ("www.hhtz.gov.cn", "zfgb.hangzhou.gov.cn"),
    "成都": (),  # awaiting official HTTPS endpoint verification
    "西安": ("zygh.xa.gov.cn",),
}


def run_land_monitor(queue, project_id, sources, *, authorized=False,
                     baseline=False, connector=None):
    """Fetch explicitly approved city/URL pairs and retain incremental candidates.

    Baseline is an explicit operator flag, not evidence of complete city coverage.
    An unchanged structured notice with another document fingerprint remains in
    history but does not produce another alert.
    """
    if authorized is not True:
        raise PermissionError("Explicit land monitoring authorization required")
    if not isinstance(sources, list) or not 1 <= len(sources) <= 24:
        raise ValueError("Supply between 1 and 24 city/URL pairs")
    approved = {}
    for source in sources:
        if not isinstance(source, dict) or set(source) != {"city", "url"}:
            raise ValueError("Each source must contain city and url")
        city, url = source["city"], source["url"]
        if (not isinstance(city, str) or city not in CITY_HOSTS
                or not isinstance(url, str)
                or urlsplit(url).hostname not in CITY_HOSTS[city]):
            raise PermissionError("URL is not an approved city source")
        if url in approved and approved[url] != city:
            raise ValueError("Ambiguous source city")
        approved[url] = city
    gateway = ToolGateway(queue, project_id, max_calls=len(approved),
                          approved_urls=approved, connector=connector)
    registry = LandNoticeRegistry(queue, project_id)
    candidates, reviews, failures, unchanged = [], [], [], []
    def retain_review(review):
        # Match the durable JSON representation (including nested header spans).
        review = json.loads(json.dumps(review, ensure_ascii=False, allow_nan=False))
        queue.store_land_review(project_id, review)
        reviews.append(review)

    for url, city in approved.items():
        try:
            document = gateway.execute("fetch_official_document", {"url": url})[0]
            # HTML must be inspected from its archived original before flattened
            # text can become a parcel candidate. Ambiguous tables stay in review.
            if document["mime_type"].split(";")[0].strip().lower() == "text/html":
                provenance = {"city": city, "url": url,
                              "evidence_digest": document["digest"],
                              "raw_sha256": document["raw_sha256"]}
                try:
                    tables = queue.official_html_table_review(
                        project_id, url, document["raw_sha256"])
                except (KeyError, ValueError) as exc:
                    retain_review({**provenance, "issues": ["html_review_required"],
                                    "error_type": type(exc).__name__, "quotes": []})
                    continue
                if tables:
                    retain_review({**provenance, "issues": ["html_table_review_required"],
                                    "tables": tables, "quotes": []})
                    continue
            parsed = parse_land_notice(document["text"], document["digest"])
            parcels = [parsed]
            # Repeated identical identifiers can otherwise merge separate blocks.
            # Count explicit identifier lines, including aliases, before accepting.
            if sum(1 for line in document["text"].splitlines()
                   if line.strip().split("：", 1)[0].split(":", 1)[0].strip()
                   in ("地块编号", "宗地编号", "地籍编号")
                   and ("：" in line or ":" in line)) > 1:
                parcels = parse_labelled_parcel_blocks(document["text"], document["digest"])["parcels"]
            provenance = {"city": city, "url": url, "evidence_digest": document["digest"],
                          "raw_sha256": document["raw_sha256"]}
            for parsed in parcels:
                notice = parsed["notice"]
                if notice.get("city") != city:
                    parsed["issues"].append("city_mismatch")
                if parsed["issues"]:
                    retain_review({**provenance, "issues": parsed["issues"],
                                    "quotes": parsed["quotes"]})
                    continue
                history = registry.history(city, notice["parcel_id"])
                same = [row for row in history if all(
                    row[key] == notice[key] for key in ("notice_date", "event_type", "fields"))]
                saved = registry.ingest(notice)
                if same or not saved["inserted"]:
                    unchanged.append({**provenance, "parcel_id": notice["parcel_id"]})
                    continue
                comparisons = registry.compare(city, notice["parcel_id"])["comparisons"]
                candidates.append({**saved, **provenance, "quotes": parsed["quotes"],
                                   "comparisons": [item for item in comparisons
                                                   if saved["digest"] in (item["before"], item["after"])],
                                   "baseline": bool(baseline)})
        except Exception as exc:
            failures.append({"city": city, "url": url, "error_type": type(exc).__name__})
    return {"status": "partial" if reviews or failures else "supplied_urls_processed",
            "coverage": "approved_urls_only", "baseline": bool(baseline),
            "candidates": candidates, "reviews": reviews, "failures": failures,
            "unchanged": unchanged, "tool_audit": gateway.audit,
            "verification_status": "needs_check", "publication_authorized": False}
