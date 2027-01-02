"""Land notice version registry with explicit evidence and chronological comparisons.

Structured fields must be supplied from reviewed source material. This module
does not infer land facts from unstructured text or claim verification.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import date
from contextlib import closing
from pathlib import Path

EVENT_TYPES = frozenset({"挂牌", "条件变更", "成交", "流拍", "中止", "撤回", "终止", "恢复出让"})
FIELDS = ("status", "starting_price", "transaction_price", "land_area", "floor_area",
          "far", "public_facilities", "sales_conditions", "land_use", "buyer", "transaction_date")
SCHEMA = """
CREATE TABLE IF NOT EXISTS land_notice_versions (
    digest TEXT PRIMARY KEY, city TEXT NOT NULL, parcel_id TEXT NOT NULL,
    notice_date TEXT NOT NULL, event_type TEXT NOT NULL,
    evidence_digest TEXT NOT NULL REFERENCES astra_evidence(digest),
    fields_json TEXT NOT NULL, project_id TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES astra_projects(id)
);
CREATE INDEX IF NOT EXISTS idx_land_parcel ON land_notice_versions(city,parcel_id,notice_date);
"""


class LandNoticeRegistry:
    def __init__(self, queue, project_id: str):
        if not isinstance(project_id, str) or not project_id.strip():
            raise ValueError("Project scope required")
        self.queue = queue
        self.project_id = project_id
        with queue._connect() as conn:
            conn.executescript(SCHEMA)

    def ingest(self, notice):
        city, parcel = notice.get("city"), notice.get("parcel_id")
        if any(not isinstance(x, str) or not x.strip() or len(x) > 200 for x in (city, parcel)):
            raise ValueError("City and parcel identifier required")
        city, parcel = city.strip(), parcel.strip()
        day = date.fromisoformat(notice["notice_date"]).isoformat()
        event = notice["event_type"]
        if event not in EVENT_TYPES:
            raise ValueError("Unsupported land event")
        fields = notice.get("fields", {})
        if not isinstance(fields, dict) or set(fields) - set(FIELDS):
            raise ValueError("Invalid land fields")
        if any(not isinstance(v, str) or not v.strip() or len(v) > 20000 for v in fields.values()):
            raise ValueError("Fields must retain source wording and units")
        evidence = notice["evidence_digest"]
        record = {"project_id": self.project_id, "city": city, "parcel_id": parcel,
                  "notice_date": day, "event_type": event, "evidence_digest": evidence, "fields": fields}
        encoded = json.dumps(record, ensure_ascii=False, sort_keys=True)
        digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        with self.queue._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            source = conn.execute(
                """SELECT 1 FROM astra_official_documents WHERE project_id=? AND digest=?
                   UNION SELECT 1 FROM astra_project_jobs p JOIN astra_job_evidence j
                   ON p.job_id=j.job_id WHERE p.project_id=? AND j.digest=? LIMIT 1""",
                (self.project_id, evidence, self.project_id, evidence)).fetchone()
            if source is None:
                raise ValueError("Evidence not available in this project")
            cursor = conn.execute("INSERT OR IGNORE INTO land_notice_versions VALUES(?,?,?,?,?,?,?,?)",
                                  (digest, city, parcel, day, event, evidence,
                                   json.dumps(fields, ensure_ascii=False, sort_keys=True), self.project_id))
            inserted = cursor.rowcount == 1
        return {"digest": digest, "inserted": inserted, "verification_status": "needs_check", **record}

    def history(self, city, parcel_id):
        with self.queue._connect() as conn:
            rows = conn.execute(
                """SELECT * FROM land_notice_versions WHERE project_id=? AND city=? AND parcel_id=?
                   ORDER BY notice_date,digest""", (self.project_id, city, parcel_id)).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["fields"] = json.loads(item.pop("fields_json"))
            item["verification_status"] = "needs_check"
            result.append(item)
        return result

    def compare(self, city, parcel_id):
        history = self.history(city, parcel_id)
        comparisons = []
        # Keep every evidence-linked version in history, but compare unique
        # structured notices only. Multiple different notices on one day
        # have no established order, including relative to adjacent days.
        unique = {}
        for row in history:
            key = (row["notice_date"], row["event_type"], json.dumps(row["fields"], sort_keys=True))
            unique.setdefault(key, row)
        ordered = list(unique.values())
        counts = {}
        for row in ordered:
            counts[row["notice_date"]] = counts.get(row["notice_date"], 0) + 1
        for before, after in zip(ordered, ordered[1:]):
            if (counts[before["notice_date"]] > 1 or counts[after["notice_date"]] > 1):
                comparisons.append({"before": before["digest"], "after": after["digest"],
                                    "status": "same_day_order_unknown", "changes": {}})
                continue
            changes = {key: {"before": before["fields"][key], "after": after["fields"][key]}
                       for key in before["fields"].keys() & after["fields"].keys()
                       if before["fields"][key] != after["fields"][key]}
            comparisons.append({"before": before["digest"], "after": after["digest"],
                                "event_before": before["event_type"], "event_after": after["event_type"],
                                "status": "candidate_changes", "changes": changes,
                                "not_disclosed_before": sorted(after["fields"].keys() - before["fields"].keys()),
                                "not_disclosed_after": sorted(before["fields"].keys() - after["fields"].keys())})
        return {"city": city, "parcel_id": parcel_id, "history": history,
                "comparisons": comparisons, "verification_status": "needs_check"}

