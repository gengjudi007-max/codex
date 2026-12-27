"""Bounded discovery from a configured official land notice index.

Index links are untrusted input. Only fixed known index pages and canonical
same-host article paths may be fetched; no model-supplied URL expansion.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from codex.services.land_monitor import run_land_monitor
from codex.services.official_document_connector import MAX_BYTES, decode_official_text, validate_url
from codex.services.tool_gateway import ToolGateway

GUANGZHOU_INDEX = "https://ghzyj.gz.gov.cn/ywpd/tdgl/tdjysc/crgg/"
ARTICLE_PATH = re.compile(r"/ywpd/tdgl/tdjysc/crgg/content/post_[0-9]{1,20}\.html")


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.anchor = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            if self.anchor is not None:
                # Nested anchors are malformed; discard both candidates.
                self.anchor = None
                return
            # Ambiguous duplicate attributes must not authorize a detail fetch.
            names = [name for name, _ in attrs]
            if names.count("href") != 1 or names.count("title") > 1:
                self.anchor = None
                return
            attrs = dict(attrs)
            self.anchor = (attrs.get("href") or "", attrs.get("title") or "", [])

    def handle_startendtag(self, tag, attrs):
        # HTML anchors are not void elements; malformed self-closing anchors
        # must not authorize discovery or capture subsequent text.
        if tag == "a":
            self.anchor = None
        else:
            super().handle_startendtag(tag, attrs)

    def handle_data(self, data):
        if self.anchor is not None:
            self.anchor[2].append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor is not None:
            self.links.append(self.anchor)
            self.anchor = None


XIAN_INDEX = "https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/1.html"
XIAN_ARTICLE_PATH = re.compile(r"/ywpd/tdcrgg/zpgcrgg/[0-9]{16,20}\.html")


def parse_xian_index(html: str, index_url: str) -> list[dict]:
    return _parse_index(html, index_url, {XIAN_INDEX}, "zygh.xa.gov.cn", XIAN_ARTICLE_PATH, "西安")


def parse_guangzhou_index(html: str, index_url: str) -> list[dict]:
    allowed_indexes = {GUANGZHOU_INDEX} | {
        GUANGZHOU_INDEX + f"index_{i}.html" for i in range(2, 6)}
    return _parse_index(html, index_url, allowed_indexes, "ghzyj.gz.gov.cn", ARTICLE_PATH, "广州")


def _parse_index(html, index_url, allowed_indexes, host, article_path, city):
    if index_url not in allowed_indexes:
        raise PermissionError("Unknown official index")
    if not isinstance(html, str) or len(html) > MAX_BYTES:
        raise ValueError("Invalid index content")
    parser = _Links()
    parser.feed(html)
    results = {}
    for href, title, parts in parser.links:
        if not href or any(c.isspace() or ord(c) < 32 for c in href) or "\\" in href:
            continue
        try:
            absolute = validate_url(urljoin(index_url, href))
            url = urlsplit(absolute)
        except (ValueError, PermissionError):
            continue
        if (url.netloc != host or url.query or url.fragment
                or not article_path.fullmatch(url.path)):
            continue
        label = " ".join((title or "".join(parts)).split())
        if not label or len(label) > 500:
            continue
        results.setdefault(absolute, {"city": city, "url": absolute,
                                      "title": label, "index_url": index_url})
    return list(results.values())


def discover_guangzhou(queue, project_id, *, authorized=False, pages=2,
                       fetch_details=False, max_details=24, detail_offset=0, connector=None):
    if authorized is not True:
        raise PermissionError("Explicit official index authorization required")
    if type(pages) is not int or not 1 <= pages <= 5:
        raise ValueError("Page budget must be 1–5")
    if type(max_details) is not int or not 1 <= max_details <= 24:
        raise ValueError("Detail budget must be 1–24")
    if type(detail_offset) is not int or not 0 <= detail_offset <= 1000:
        raise ValueError("Invalid detail offset")
    urls = [GUANGZHOU_INDEX] + [GUANGZHOU_INDEX + f"index_{i}.html"
                               for i in range(2, pages + 1)]
    return _discover(queue, project_id, urls, parse_guangzhou_index,
                     "configured_guangzhou_index_pages_only", fetch_details,
                     max_details, detail_offset, connector)


def discover_xian(queue, project_id, *, authorized=False, fetch_details=False,
                  max_details=24, detail_offset=0, connector=None):
    if authorized is not True:
        raise PermissionError("Explicit official index authorization required")
    if type(max_details) is not int or not 1 <= max_details <= 24:
        raise ValueError("Detail budget must be 1–24")
    if type(detail_offset) is not int or not 0 <= detail_offset <= 1000:
        raise ValueError("Invalid detail offset")
    return _discover(queue, project_id, [XIAN_INDEX], parse_xian_index,
                     "configured_xian_index_page_only", fetch_details,
                     max_details, detail_offset, connector)


def _discover(queue, project_id, urls, parser, coverage, fetch_details,
              max_details, detail_offset, connector):
    gateway = ToolGateway(queue, project_id, max_calls=len(urls),
                          approved_urls=urls, connector=connector)
    candidates, failures, snapshots = {}, [], []
    for url in urls:
        try:
            doc = gateway.execute("fetch_official_document", {"url": url})[0]
            if doc["mime_type"] != "text/html":
                raise ValueError("Index is not HTML")
            body = queue.official_raw_document(project_id, url, doc["raw_sha256"])
            html = decode_official_text(body)
            links = parser(html, url)
            if not links:
                raise ValueError("No matching official article links")
            snapshots.append({"url": url, "digest": doc["digest"],
                              "raw_sha256": doc["raw_sha256"], "count": len(links)})
            for link in links:
                candidates.setdefault(link["url"], {
                    **link, "index_evidence_digest": doc["digest"],
                    "index_raw_sha256": doc["raw_sha256"]})
        except Exception as exc:
            failures.append({"url": url, "error_type": type(exc).__name__})
    selected = list(candidates.values())
    details = None
    batch = selected[detail_offset:detail_offset + max_details]
    if fetch_details and batch:
        details = run_land_monitor(queue, project_id,
            [{"city": item["city"], "url": item["url"]} for item in batch],
            authorized=True, connector=connector)
    # Offset skips candidates; it does not prove earlier batches were processed.
    # Report both sides of the current window as unprocessed in this invocation.
    deferred = len(selected) - len(batch) if fetch_details else len(selected)
    skipped_before = min(detail_offset, len(selected)) if fetch_details else 0
    next_offset = detail_offset + len(batch) if fetch_details and batch and detail_offset + len(batch) < len(selected) else None
    partial = bool(failures or deferred or (details and details["status"] == "partial"))
    return {"status": "partial" if partial else "index_pages_processed",
            "coverage": coverage,
            "candidates": selected, "index_snapshots": snapshots, "failures": failures,
            "details": details, "deferred_details": deferred, "detail_offset": detail_offset,
            "skipped_before": skipped_before, "next_detail_offset": next_offset,
            "tool_audit": gateway.audit, "verification_status": "needs_check",
            "publication_authorized": False}
