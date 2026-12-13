"""Read-only, project-scoped research tool gateway.

No model-supplied file paths, URLs, SQL, or executable commands are accepted.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any


class ToolGateway:
    def __init__(self, queue, project_id: str, *, max_calls: int = 12):
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("A project scope is required")
        if not 1 <= max_calls <= 24:
            raise ValueError("Invalid tool budget")
        self.queue = queue
        self.project_id = project_id
        self.max_calls = max_calls
        self.calls = 0
        self.audit = []

    def execute(self, name: str, arguments: dict[str, Any]) -> list[dict[str, Any]]:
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
