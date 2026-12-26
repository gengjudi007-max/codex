"""Bounded research loop: explicit URLs, project evidence, no autonomous publication."""
from __future__ import annotations

import json

from codex.services.research_executor import ResearchExecutor
from codex.services.research_planner import ResearchPlanner


class ResearchLoop:
    def __init__(self, gateway, planner=None, max_rounds=3):
        if not isinstance(max_rounds, int) or not 1 <= max_rounds <= 5:
            raise ValueError("Invalid round budget")
        self.gateway = gateway
        self.planner = planner or ResearchPlanner()
        self.max_rounds = max_rounds

    def run(self, topic, evidence=None, *, authorized=False):
        if authorized is not True:
            raise PermissionError("Explicit research authorization required")
        if not isinstance(topic, str) or not topic.strip():
            raise ValueError("Topic required")
        current = list(evidence or [])
        rounds, attempted = [], set()
        seen = set()
        for item in current:
            if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                raise ValueError("Invalid evidence")
            seen.add((str(item.get("source", "")), item["text"]))

        def append(item):
            source = str(item.get("source") or item.get("url") or "")
            record = {"source": source, "date": str(item.get("date") or item.get("source_date") or ""),
                      "text": item["text"]}
            key = (source, record["text"])
            if key in seen or len(current) >= 100:
                return False
            if len(json.dumps({"topic": topic, "evidence": current + [record]},
                              ensure_ascii=False)) > 95000:
                return False
            current.append(record)
            seen.add(key)
            return True

        reason = "round_budget"
        for number in range(1, self.max_rounds + 1):
            before = len(current)
            plan = self.planner.plan({"topic": topic, "evidence": current})
            result = ResearchExecutor(self.gateway).run(plan, current, authorized=True)
            for task in result["tasks"]:
                for match in task["matches"]:
                    append(match)
            fetched = []
            if result["status"] != "retrieval_complete":
                for url in sorted(self.gateway.approved_urls - attempted):
                    if self.gateway.calls >= self.gateway.max_calls:
                        break
                    attempted.add(url)
                    try:
                        documents = self.gateway.execute("fetch_official_document", {"url": url})
                    except Exception as exc:
                        fetched.append({"url": url, "status": "failed", "error_type": type(exc).__name__})
                        continue
                    for document in documents:
                        append(document)
                        fetched.append({"url": url, "status": "retrieved",
                                        "digest": document["digest"]})
                    # Limit each round to one successful additional fetch.
                    if documents:
                        break
            rounds.append({"round": number, "plan": plan, "execution": result,
                           "fetched": fetched, "added_evidence": len(current) - before})
            if len(current) == before:
                reason = "retrieval_complete" if result["status"] == "retrieval_complete" else "no_new_evidence"
                break
            if self.gateway.calls >= self.gateway.max_calls:
                reason = "tool_budget"
                break
        return {"topic": topic, "rounds": rounds, "evidence": current,
                "stop_reason": reason, "tool_audit": list(self.gateway.audit),
                "verification_status": "needs_check", "publication_authorized": False}
