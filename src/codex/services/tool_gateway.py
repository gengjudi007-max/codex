"""Read-only, project-scoped research tool gateway.

External document retrieval is limited to operator-approved exact URLs.
"""
from __future__ import annotations

import hashlib
from typing import Any


class ToolGateway:
    def __init__(self, queue, project_id: str, *, max_calls: int = 12, approved_urls=(), connector=None):
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("A project scope is required")
        if not 1 <= max_calls <= 24:
            raise ValueError("Invalid tool budget")
        self.queue = queue
        self.project_id = project_id
        self.max_calls = max_calls
        self.calls = 0
        self.audit = []
        from codex.services.official_document_connector import validate_url
        self.approved_urls = frozenset(validate_url(url) for url in approved_urls)
        if len(self.approved_urls) > 24:
            raise ValueError("Too many approved URLs")
        self.connector = connector

    def execute(self, name: str, arguments: dict[str, Any]) -> list[dict[str, Any]]:
        if name == "fetch_official_document":
            return self._fetch_document(arguments)
        if name != "search_project_evidence":
            raise PermissionError("Tool is not authorized")
        if not isinstance(arguments, dict) or set(arguments) != {"query"}:
            raise ValueError("Only a query is accepted")
        query = arguments["query"]
        if not isinstance(query, str) or not query.strip() or len(query) > 2000:
            raise ValueError("Invalid query")
        if self.calls >= self.max_calls:
            raise RuntimeError("Tool budget exhausted")
        self.calls += 1
        # Retrieve a bounded project-only candidate set and rank literal matches.
        # This is lexical search, not a semantic relevance or authenticity check.
        rows = self.queue.project_sources(self.project_id, limit=100)
        terms = [x.casefold() for x in query.split() if x.strip()]
        ranked = []
        for row in rows:
            haystack = (row["source"] + " " + row["text"]).casefold()
            score = sum(haystack.count(term) for term in terms)
            if score and len(row["text"]) <= 30000:
                ranked.append((score, row))
        ranked.sort(key=lambda item: (-item[0], item[1]["digest"]))
        results = [item[1] for item in ranked[:5]]
        self.audit.append({"tool": name, "query_digest": hashlib.sha256(
            query.encode("utf-8")).hexdigest(), "count": len(results),
            "digests": [row["digest"] for row in results]})
        return results

    def _fetch_document(self, arguments):
        if not isinstance(arguments, dict) or set(arguments) != {"url"}:
            raise ValueError("Only a document URL is accepted")
        url = arguments["url"]
        if not isinstance(url, str) or url not in self.approved_urls:
            raise PermissionError("Exact document URL is not authorized")
        if self.calls >= self.max_calls:
            raise RuntimeError("Tool budget exhausted")
        self.calls += 1
        try:
            if self.connector is None:
                from codex.services.official_document_connector import OfficialDocumentConnector
                self.connector = OfficialDocumentConnector()
            document = self.connector.fetch(url, authorized=True)
            if document["url"] != url:
                raise ValueError("Connector returned a different document URL")
            saved = self.queue.store_official_document(self.project_id, document)
        except Exception as exc:
            self.audit.append({"tool": "fetch_official_document", "url": url,
                               "status": "failed", "error_type": type(exc).__name__})
            raise
        self.audit.append({"tool": "fetch_official_document", "url": url,
                           "status": "retrieved", "digest": saved["digest"],
                           "raw_sha256": saved["raw_sha256"]})
        # Original bytes remain in the project archive, never in model context
        # or the JSON CLI result.
        return [{**{k: v for k, v in document.items() if k != "raw_body"}, **saved}]

