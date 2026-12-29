"""Execute an explicitly authorized local research plan.

Retrieval completion is not a verification of claims. Missing evidence blocks
dependent tasks. External tools are intentionally unavailable in this version.
"""
from __future__ import annotations

from typing import Any

from codex.services.research_planner import validate_plan
from codex.services.tool_gateway import ToolGateway


class ResearchExecutor:
    def __init__(self, gateway: ToolGateway):
        self.gateway = gateway

    def run(self, plan: dict[str, Any], evidence=None, *, authorized: bool = False):
        if authorized is not True:
            raise PermissionError("Explicit local research authorization is required")
        evidence = [] if evidence is None else evidence
        if not isinstance(evidence, list) or len(evidence) > 100:
            raise ValueError("Invalid evidence")
        source_map = {}
        for i, record in enumerate(evidence, 1):
            if not isinstance(record, dict) or not isinstance(record.get("text"), str) or not record["text"].strip():
                raise ValueError("Invalid evidence record")
            source_map[f"S{i}"] = record
        validated = validate_plan(plan, set(source_map))
        records = []
        states = {}
        for task in validated["tasks"]:
            tid = task["id"]
            if any(states[d] != "retrieved" for d in task["depends_on"]):
                status, rows = "blocked_dependency", []
            elif self.gateway.calls >= self.gateway.max_calls:
                status, rows = "blocked_budget", []
            else:
                rows = self.gateway.execute("search_project_evidence", {"query": task["question"]})
                status = "retrieved" if rows else "needs_external_evidence"
            states[tid] = status
            records.append({**task, "status": status, "matches": rows,
                            "provided_evidence": [source_map[s] for s in task["evidence_ids"]]})
        return {"objective": validated["objective"], "tasks": records,
                "status": "retrieval_complete" if all(s == "retrieved" for s in states.values())
                else "evidence_gaps", "tool_audit": list(self.gateway.audit),
                "publication_authorized": False}
