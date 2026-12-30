"""Durable local queue and evidence snapshots for Astra newsroom jobs."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from codex.services.sqlite_store import DEFAULT_DB_PATH, init_db

SCHEMA = """
CREATE TABLE IF NOT EXISTS astra_jobs (
    id TEXT PRIMARY KEY, payload TEXT NOT NULL, status TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL,
    available_at REAL NOT NULL, lease_until REAL, lease_token TEXT,
    result TEXT, error_type TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_astra_jobs_ready ON astra_jobs(status, available_at);
CREATE TABLE IF NOT EXISTS astra_evidence (
    digest TEXT PRIMARY KEY, source TEXT NOT NULL, source_date TEXT NOT NULL,
    text TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS astra_stage_checkpoints (
    job_id TEXT NOT NULL REFERENCES astra_jobs(id),
    fingerprint TEXT NOT NULL,
    result TEXT NOT NULL,
    created_at REAL NOT NULL,
    PRIMARY KEY(job_id, fingerprint)
);
CREATE TABLE IF NOT EXISTS astra_projects (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS astra_project_jobs (
    project_id TEXT NOT NULL REFERENCES astra_projects(id),
    job_id TEXT NOT NULL UNIQUE REFERENCES astra_jobs(id),
    PRIMARY KEY(project_id, job_id)
);
CREATE TABLE IF NOT EXISTS astra_official_documents (
    project_id TEXT NOT NULL REFERENCES astra_projects(id),
    url TEXT NOT NULL, raw_sha256 TEXT NOT NULL,
    digest TEXT NOT NULL REFERENCES astra_evidence(digest),
    retrieved_at TEXT NOT NULL, mime_type TEXT NOT NULL,
    PRIMARY KEY(project_id,url,raw_sha256)
);
CREATE TABLE IF NOT EXISTS astra_official_raw (
    project_id TEXT NOT NULL, url TEXT NOT NULL, raw_sha256 TEXT NOT NULL,
    body BLOB NOT NULL,
    PRIMARY KEY(project_id,url,raw_sha256),
    FOREIGN KEY(project_id,url,raw_sha256)
        REFERENCES astra_official_documents(project_id,url,raw_sha256)
);
CREATE TABLE IF NOT EXISTS astra_land_reviews (
    project_id TEXT NOT NULL, url TEXT NOT NULL, raw_sha256 TEXT NOT NULL,
    review_sha256 TEXT NOT NULL, payload TEXT NOT NULL, created_at REAL NOT NULL,
    PRIMARY KEY(project_id,url,raw_sha256,review_sha256),
    FOREIGN KEY(project_id,url,raw_sha256)
        REFERENCES astra_official_documents(project_id,url,raw_sha256)
);
CREATE TABLE IF NOT EXISTS astra_land_review_decisions (
    project_id TEXT NOT NULL, url TEXT NOT NULL, raw_sha256 TEXT NOT NULL,
    review_sha256 TEXT NOT NULL, decision TEXT NOT NULL,
    reviewer TEXT NOT NULL, reason TEXT NOT NULL, created_at REAL NOT NULL,
    PRIMARY KEY(project_id,url,raw_sha256,review_sha256),
    FOREIGN KEY(project_id,url,raw_sha256,review_sha256)
        REFERENCES astra_land_reviews(project_id,url,raw_sha256,review_sha256)
);
CREATE TABLE IF NOT EXISTS astra_job_evidence (
    job_id TEXT NOT NULL REFERENCES astra_jobs(id),
    ordinal INTEGER NOT NULL,
    digest TEXT NOT NULL REFERENCES astra_evidence(digest),
    PRIMARY KEY(job_id, ordinal)
);
"""


def encode(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


class DurableNewsroomQueue:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = str(Path(db_path).expanduser())
        init_db(self.db_path)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            with conn:
                yield conn
        finally:
            conn.close()

    def enqueue(self, payload: dict[str, Any], max_attempts: int = 3) -> str:
        if not isinstance(payload, dict) or not isinstance(payload.get("topic") or payload.get("message"), str):
            raise ValueError("A newsroom topic is required")
        if not 1 <= max_attempts <= 5:
            raise ValueError("max_attempts must be 1 through 5")
        sources = payload.get("evidence")
        if not isinstance(sources, list) or not sources:
            raise ValueError("Evidence is required")
        project = payload.get("project_id")
        if project is not None and (not isinstance(project, str) or not project.strip() or len(project) > 120):
            raise ValueError("Invalid project_id")
        # Freeze historical context at submission so retries use identical inputs.
        payload = dict(payload)
        if project and payload.get("include_history") is True:
            combined = list(sources)
            def source_key(item):
                return encode({"source": str(item.get("source", "")),
                               "date": str(item.get("date", "")), "text": item.get("text")})
            seen = {source_key(item) for item in sources if isinstance(item, dict)}
            for item in self.project_sources(project, limit=20):
                historical = {"source": item["source"], "date": item["source_date"],
                              "text": item["text"], "historical": True}
                key = source_key(historical)
                if key in seen:
                    continue
                candidate = {**payload, "evidence": combined + [historical]}
                if len(encode(candidate)) > 100000:
                    continue
                combined.append(historical)
                seen.add(key)
            sources = combined
            payload["evidence"] = sources
        serialized = encode(payload)
        if len(serialized) > 120000:
            raise ValueError("Payload too large")
        job_id, now = uuid.uuid4().hex, time.time()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO astra_jobs(id,payload,status,max_attempts,available_at,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                (job_id, serialized, "queued", max_attempts, now, now, now),
            )
            if project:
                conn.execute("INSERT OR IGNORE INTO astra_projects VALUES(?,?,?)",
                             (project, str(payload.get("project_title") or project), now))
                conn.execute("INSERT INTO astra_project_jobs VALUES(?,?)", (project, job_id))
            for ordinal, item in enumerate(sources, 1):
                if not isinstance(item, dict) or not isinstance(item.get("text"), str) or not item["text"].strip():
                    raise ValueError("Each source needs nonempty text")
                normalized = {"source": str(item.get("source", "")),
                              "date": str(item.get("date", "")), "text": item["text"]}
                digest = hashlib.sha256(encode(normalized).encode("utf-8")).hexdigest()
                conn.execute("INSERT OR IGNORE INTO astra_evidence VALUES(?,?,?,?,?)",
                             (digest, normalized["source"], normalized["date"], normalized["text"], now))
                conn.execute("INSERT INTO astra_job_evidence VALUES(?,?,?)", (job_id, ordinal, digest))
        return job_id

    def claim(self, lease_seconds: int = 7200):
        if not 1 <= lease_seconds <= 86400:
            raise ValueError("Invalid lease duration")
        now = time.time()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                """UPDATE astra_jobs SET status=CASE WHEN attempts>=max_attempts THEN 'failed' ELSE 'queued' END,
                   lease_token=NULL, lease_until=NULL, available_at=?, updated_at=?, error_type='LeaseExpired'
                   WHERE status='running' AND lease_until<=?""", (now, now, now))
            row = conn.execute(
                "SELECT * FROM astra_jobs WHERE status='queued' AND available_at<=? ORDER BY created_at,id LIMIT 1",
                (now,)).fetchone()
            if row is None:
                return None
            token = uuid.uuid4().hex
            conn.execute(
                "UPDATE astra_jobs SET status='running',attempts=attempts+1,lease_token=?,lease_until=?,updated_at=? WHERE id=?",
                (token, now+lease_seconds, now, row["id"]))
            return {"id": row["id"], "payload": json.loads(row["payload"]), "lease_token": token}

    def complete(self, job_id: str, token: str, result: dict[str, Any]):
        now = time.time()
        with self._connect() as conn:
            cur = conn.execute(
                """UPDATE astra_jobs SET status='completed',result=?,error_type=NULL,lease_token=NULL,lease_until=NULL,updated_at=?
                   WHERE id=? AND status='running' AND lease_token=? AND lease_until>?""",
                (encode(result), now, job_id, token, now))
            if cur.rowcount != 1:
                raise RuntimeError("Job lease lost")

    def fail(self, job_id: str, token: str, error: Exception):
        now = time.time()
        with self._connect() as conn:
            cur = conn.execute(
                """UPDATE astra_jobs SET status=CASE WHEN attempts>=max_attempts THEN 'failed' ELSE 'queued' END,
                   error_type=?,available_at=?+30*attempts,lease_token=NULL,lease_until=NULL,updated_at=?
                   WHERE id=? AND status='running' AND lease_token=? AND lease_until>?""",
                (type(error).__name__, now, now, job_id, token, now))
            if cur.rowcount != 1:
                raise RuntimeError("Job lease lost")

    def get(self, job_id: str):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id,status,attempts,max_attempts,result,error_type,created_at,updated_at FROM astra_jobs WHERE id=?",
                (job_id,)).fetchone()
            if row is None:
                raise KeyError(job_id)
            result = dict(row)
            result["result"] = json.loads(result["result"]) if result["result"] else None
            return result

    def evidence(self, job_id: str):
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT j.ordinal,e.digest,e.source,e.source_date,e.text FROM astra_job_evidence j
                   JOIN astra_evidence e ON e.digest=j.digest WHERE j.job_id=? ORDER BY j.ordinal""",
                (job_id,)).fetchall()
            return [{"id": f"S{row['ordinal']}", **dict(row)} for row in rows]

    def project_history(self, project_id: str, limit: int = 20):
        if not 1 <= limit <= 100:
            raise ValueError("Invalid limit")
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT j.id,j.status,j.created_at,j.updated_at,j.result
                   FROM astra_project_jobs p JOIN astra_jobs j ON p.job_id=j.id
                   WHERE p.project_id=? ORDER BY j.created_at DESC,j.id LIMIT ?""",
                (project_id, limit)).fetchall()
            return [{"job_id": row["id"], "status": row["status"],
                     "created_at": row["created_at"], "updated_at": row["updated_at"],
                     "editorial_status": (json.loads(row["result"]).get("status") if row["result"] else None)}
                    for row in rows]

    def store_official_document(self, project_id: str, document: dict[str, Any]):
        from codex.services.official_document_connector import validate_url, MAX_BYTES
        import re
        url = validate_url(document["url"])
        raw_hash = document["raw_sha256"]
        if not isinstance(raw_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", raw_hash):
            raise ValueError("Invalid document fingerprint")
        if not isinstance(project_id, str) or not project_id.strip() or len(project_id) > 120:
            raise ValueError("Invalid project")
        if not isinstance(document["text"], str) or not document["text"].strip() or len(document["text"]) > 100000:
            raise ValueError("Invalid document text")
        body = document.get("raw_body")
        if body is not None and (not isinstance(body, bytes) or not body
                                 or len(body) > MAX_BYTES
                                 or hashlib.sha256(body).hexdigest() != raw_hash):
            raise ValueError("Raw document integrity check failed")
        normalized = {"source": url, "date": str(document.get("date", "")), "text": document["text"]}
        digest = hashlib.sha256(encode(normalized).encode("utf-8")).hexdigest()
        now = time.time()
        with self._connect() as conn:
            conn.execute("INSERT OR IGNORE INTO astra_projects VALUES(?,?,?)", (project_id, project_id, now))
            conn.execute("INSERT OR IGNORE INTO astra_evidence VALUES(?,?,?,?,?)",
                         (digest, url, normalized["date"], normalized["text"], now))
            conn.execute("INSERT OR IGNORE INTO astra_official_documents VALUES(?,?,?,?,?,?)",
                         (project_id, url, raw_hash, digest, document["retrieved_at"], document["mime_type"]))
            stored = conn.execute(
                "SELECT * FROM astra_official_documents WHERE project_id=? AND url=? AND raw_sha256=?",
                (project_id, url, raw_hash)).fetchone()
            if stored["digest"] != digest:
                raise ValueError("Document fingerprint conflicts with stored extraction")
            if body is not None:
                conn.execute("INSERT OR IGNORE INTO astra_official_raw VALUES(?,?,?,?)",
                             (project_id, url, raw_hash, body))
            archived = conn.execute(
                "SELECT 1 FROM astra_official_raw WHERE project_id=? AND url=? AND raw_sha256=?",
                (project_id, url, raw_hash)).fetchone() is not None
        return {**dict(stored), "raw_archived": archived, "verification_status": "needs_check"}

    def official_raw_document(self, project_id: str, url: str, raw_sha256: str) -> bytes:
        """Retrieve a project-scoped original and verify its integrity."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT body FROM astra_official_raw WHERE project_id=? AND url=? AND raw_sha256=?",
                (project_id, url, raw_sha256)).fetchone()
        if row is None:
            raise KeyError("Archived original unavailable")
        body = bytes(row["body"])
        if hashlib.sha256(body).hexdigest() != raw_sha256:
            raise ValueError("Archived original integrity check failed")
        return body

    def official_html_table_review(self, project_id: str, url: str, raw_sha256: str) -> list:
        """Extract review-only tables using project-scoped archived metadata."""
        from codex.services.land_notice_html import extract_archived_html_tables

        with self._connect() as conn:
            row = conn.execute(
                "SELECT mime_type FROM astra_official_documents WHERE project_id=? AND url=? AND raw_sha256=?",
                (project_id, url, raw_sha256)).fetchone()
        if row is None:
            raise KeyError("Archived document metadata unavailable")
        body = self.official_raw_document(project_id, url, raw_sha256)
        return extract_archived_html_tables(
            body, expected_sha256=raw_sha256, source_url=url,
            content_type=row["mime_type"])

    def store_land_review(self, project_id: str, review: dict[str, Any]):
        """Persist a review candidate, never an editorial approval."""
        payload = encode(review)
        fingerprint = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT digest FROM astra_official_documents WHERE project_id=? AND url=? AND raw_sha256=?",
                (project_id, review["url"], review["raw_sha256"])).fetchone()
            if row is None or row["digest"] != review["evidence_digest"]:
                raise ValueError("Review evidence does not match project archive")
            conn.execute("INSERT OR IGNORE INTO astra_land_reviews VALUES(?,?,?,?,?,?)",
                         (project_id, review["url"], review["raw_sha256"], fingerprint,
                          payload, time.time()))
        return fingerprint

    def land_reviews(self, project_id: str, limit: int = 100):
        if not 1 <= limit <= 1000:
            raise ValueError("Invalid limit")
        with self._connect() as conn:
            return [json.loads(row["payload"]) for row in conn.execute(
                "SELECT payload FROM astra_land_reviews WHERE project_id=? ORDER BY created_at DESC,review_sha256 LIMIT ?",
                (project_id, limit)).fetchall()]

    def land_review_items(self, project_id: str, limit: int = 100):
        """Return exact review identities and their immutable local decisions."""
        if not 1 <= limit <= 1000:
            raise ValueError("Invalid limit")
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT r.url,r.raw_sha256,r.review_sha256,r.payload,r.created_at,
                          d.decision,d.reviewer,d.reason,d.created_at AS decided_at
                   FROM astra_land_reviews r LEFT JOIN astra_land_review_decisions d
                   ON r.project_id=d.project_id AND r.url=d.url
                       AND r.raw_sha256=d.raw_sha256 AND r.review_sha256=d.review_sha256
                   WHERE r.project_id=? ORDER BY r.created_at DESC,r.review_sha256 LIMIT ?""",
                (project_id, limit)).fetchall()
        return [{**{k: row[k] for k in ("url", "raw_sha256", "review_sha256", "created_at",
                                       "decision", "reviewer", "reason", "decided_at")},
                 "review": json.loads(row["payload"]),
                 "status": "pending" if row["decision"] is None else "recorded",
                 "publication_authorized": False} for row in rows]

    def resolve_land_review(self, project_id: str, review_sha256: str, *,
                            decision: str, reviewer: str, reason: str,
                            authorized: bool = False):
        """Record one explicitly authorized local disposition, never publication.

        Replaying the identical decision is idempotent. A conflicting decision
        requires a separate future correction workflow, not an overwrite.
        """
        import re

        if authorized is not True:
            raise PermissionError("Explicit local review authorization required")
        if not isinstance(project_id, str) or not project_id.strip() or len(project_id) > 120:
            raise ValueError("Invalid project")
        if not isinstance(review_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", review_sha256):
            raise ValueError("Invalid review fingerprint")
        if decision not in ("reviewed", "dismissed", "follow_up"):
            raise ValueError("Invalid review decision")
        if not isinstance(reviewer, str) or not reviewer.strip() or len(reviewer) > 120:
            raise ValueError("Invalid reviewer")
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 4000:
            raise ValueError("A bounded review reason is required")
        # Canonicalize audit identity and rationale before persistence so
        # whitespace-only differences cannot create confusing audit records.
        reviewer = reviewer.strip()
        reason = reason.strip()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            reviews = conn.execute(
                """SELECT url,raw_sha256,payload FROM astra_land_reviews
                   WHERE project_id=? AND review_sha256=? LIMIT 2""",
                (project_id, review_sha256)).fetchall()
            if len(reviews) != 1:
                raise ValueError("Review missing or ambiguous in this project")
            row = reviews[0]
            if hashlib.sha256(row["payload"].encode("utf-8")).hexdigest() != review_sha256:
                raise ValueError("Review fingerprint mismatch")
            key = (project_id, row["url"], row["raw_sha256"], review_sha256)
            existing = conn.execute(
                """SELECT decision,reviewer,reason,created_at
                   FROM astra_land_review_decisions
                   WHERE project_id=? AND url=? AND raw_sha256=? AND review_sha256=?""",
                key).fetchone()
            if existing is not None:
                if (existing["decision"], existing["reviewer"], existing["reason"]) != (
                        decision, reviewer, reason):
                    raise ValueError("Review already has a different immutable decision")
                created = existing["created_at"]
                inserted = False
            else:
                created = time.time()
                conn.execute(
                    "INSERT INTO astra_land_review_decisions VALUES(?,?,?,?,?,?,?,?)",
                    (*key, decision, reviewer, reason, created))
                inserted = True
        return {"project_id": project_id, "review_sha256": review_sha256,
                "url": row["url"], "raw_sha256": row["raw_sha256"],
                "decision": decision, "reviewer": reviewer, "reason": reason,
                "decided_at": created, "inserted": inserted,
                "verification_status": "needs_check", "publication_authorized": False}

    def official_documents(self, project_id: str, limit: int = 100):
        if not 1 <= limit <= 1000:
            raise ValueError("Invalid limit")
        with self._connect() as conn:
            return [dict(row) for row in conn.execute(
                """SELECT d.*,e.text,e.source_date FROM astra_official_documents d
                   JOIN astra_evidence e ON e.digest=d.digest WHERE d.project_id=?
                   ORDER BY d.retrieved_at DESC,d.url,d.raw_sha256 LIMIT ?""",
                (project_id, limit)).fetchall()]

    def project_sources(self, project_id: str, limit: int = 100):
        if not 1 <= limit <= 1000:
            raise ValueError("Invalid limit")
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT DISTINCT e.digest,e.source,e.source_date,e.text,e.created_at
                   FROM astra_project_jobs p JOIN astra_job_evidence j ON p.job_id=j.job_id
                   JOIN astra_evidence e ON e.digest=j.digest WHERE p.project_id=?
                   UNION SELECT e.digest,e.source,e.source_date,e.text,e.created_at
                   FROM astra_official_documents d JOIN astra_evidence e ON e.digest=d.digest
                   WHERE d.project_id=?
                   ORDER BY 5 DESC,1 LIMIT ?""",
                (project_id, project_id, limit)).fetchall()
            return [dict(row) for row in rows]

    def compare_evidence(self, previous_job: str, current_job: str):
        self.get(previous_job)
        self.get(current_job)
        old = {row["digest"]: row for row in self.evidence(previous_job)}
        new = {row["digest"]: row for row in self.evidence(current_job)}
        return {"added": sorted(new.keys() - old.keys()),
                "removed": sorted(old.keys() - new.keys()),
                "unchanged": sorted(old.keys() & new.keys())}

    def run_once(self, workflow=None):
        job = self.claim()
        if job is None:
            return {"status": "idle"}
        try:
            if workflow is None:
                from codex.services.newsroom_agents import NewsroomAgents
                workflow = NewsroomAgents(checkpoint=JobCheckpoint(self, job["id"], job["lease_token"]))
            result = workflow.run(job["payload"])
        except Exception as exc:
            self.fail(job["id"], job["lease_token"], exc)
        else:
            self.complete(job["id"], job["lease_token"], result)
        return self.get(job["id"])


class JobCheckpoint:
    """Persist completed stages only while the worker owns the active lease."""

    def __init__(self, queue: DurableNewsroomQueue, job_id: str, token: str):
        self.queue, self.job_id, self.token = queue, job_id, token

    def _assert_lease(self, conn):
        row = conn.execute(
            """SELECT 1 FROM astra_jobs WHERE id=? AND status='running'
               AND lease_token=? AND lease_until>?""",
            (self.job_id, self.token, time.time())).fetchone()
        if row is None:
            raise RuntimeError("Job lease lost")

    def load(self, fingerprint: str):
        with self.queue._connect() as conn:
            self._assert_lease(conn)
            row = conn.execute(
                "SELECT result FROM astra_stage_checkpoints WHERE job_id=? AND fingerprint=?",
                (self.job_id, fingerprint)).fetchone()
            return json.loads(row["result"]) if row else None

    def save(self, fingerprint: str, result: dict[str, Any]):
        with self.queue._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._assert_lease(conn)
            conn.execute("INSERT OR IGNORE INTO astra_stage_checkpoints VALUES(?,?,?,?)",
                         (self.job_id, fingerprint, encode(result), time.time()))


