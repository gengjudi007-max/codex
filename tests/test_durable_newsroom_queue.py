"""Regression coverage for durable jobs, source verification and graph rebuild."""
from __future__ import annotations

import hashlib
import io
import json
from contextlib import redirect_stdout, redirect_stderr
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from codex.services.durable_newsroom_queue import DurableNewsroomQueue, JobCheckpoint
from codex.services.evidence import build_evidence, assess_confidence
from codex.services.knowledge_graph_store import rebuild_knowledge_graph
from codex.services.sqlite_store import save_memory_events


class DurableQueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = str(Path(self.tmp.name) / "newsroom.db")
        self.queue = DurableNewsroomQueue(self.db)
        self.payload = {"topic": "测试", "evidence": [{"source": "公告", "text": "示例公告"}]}

    def test_persistence_and_exclusive_claim(self):
        job_id = self.queue.enqueue(self.payload)
        other = DurableNewsroomQueue(self.db)
        job = self.queue.claim()
        self.assertEqual(job["id"], job_id)
        self.assertIsNone(other.claim())
        other.complete(job_id, job["lease_token"], {"status": "needs_human_review"})
        self.assertEqual(self.queue.get(job_id)["status"], "completed")
        self.assertEqual(other.evidence(job_id)[0]["text"], "示例公告")

    def test_expired_lease_cannot_commit(self):
        with patch("codex.services.durable_newsroom_queue.time.time", return_value=100):
            job_id = self.queue.enqueue(self.payload)
            first = self.queue.claim(lease_seconds=1)
        with patch("codex.services.durable_newsroom_queue.time.time", return_value=102):
            second = self.queue.claim()
            self.assertEqual(second["id"], job_id)
            with self.assertRaises(RuntimeError):
                self.queue.complete(job_id, first["lease_token"], {})
            self.queue.complete(job_id, second["lease_token"], {})
        self.assertEqual(self.queue.get(job_id)["attempts"], 2)

    def test_retry_limit(self):
        with patch("codex.services.durable_newsroom_queue.time.time", return_value=100):
            job_id = self.queue.enqueue(self.payload, max_attempts=2)
            job = self.queue.claim()
            self.queue.fail(job_id, job["lease_token"], RuntimeError("sensitive"))
            self.assertIsNone(self.queue.claim())
        with patch("codex.services.durable_newsroom_queue.time.time", return_value=131):
            job = self.queue.claim()
            self.queue.fail(job_id, job["lease_token"], RuntimeError("sensitive"))
        state = self.queue.get(job_id)
        self.assertEqual(state["status"], "failed")
        self.assertEqual(state["error_type"], "RuntimeError")

    def test_invalid_evidence_rolls_back(self):
        with self.assertRaises(ValueError):
            self.queue.enqueue({"topic": "测试", "evidence": [{"text": ""}]})
        self.assertIsNone(self.queue.claim())

    def test_project_history_and_snapshot_deduplication(self):
        first = self.queue.enqueue({**self.payload, "project_id": "land"})
        second = self.queue.enqueue({"topic": "跟踪", "project_id": "land",
            "include_history": True,
            "evidence": [{"source": "新公告", "text": "最新公告"}]})
        self.assertEqual(len(self.queue.project_history("land")), 2)
        self.assertEqual(len(self.queue.evidence(second)), 2)
        self.assertEqual(len(self.queue.project_sources("land")), 2)
        diff = self.queue.compare_evidence(first, second)
        self.assertEqual(len(diff["added"]), 1)
        self.assertEqual(len(diff["unchanged"]), 1)

    def test_history_is_opt_in_and_project_scoped(self):
        self.queue.enqueue({**self.payload, "project_id": "private"})
        job = self.queue.enqueue({**self.payload, "project_id": "public", "include_history": True})
        self.assertEqual(len(self.queue.evidence(job)), 1)

    def test_checkpoint_survives_expired_lease(self):
        with patch("codex.services.durable_newsroom_queue.time.time", return_value=100):
            job_id = self.queue.enqueue(self.payload)
            first = self.queue.claim(lease_seconds=1)
            checkpoint = JobCheckpoint(self.queue, job_id, first["lease_token"])
            checkpoint.save("fingerprint", {"text": "saved"})
        with patch("codex.services.durable_newsroom_queue.time.time", return_value=102):
            second = self.queue.claim()
            resumed = JobCheckpoint(self.queue, job_id, second["lease_token"])
            self.assertEqual(resumed.load("fingerprint"), {"text": "saved"})
            with self.assertRaises(RuntimeError):
                checkpoint.save("other", {"text": "stale"})

    def test_graph_rebuild_from_memory(self):
        save_memory_events([{"id": "event1", "title": "示例", "city": "北京",
                             "risks": ["流动性"]}], self.db)
        result = rebuild_knowledge_graph(self.db)
        self.assertEqual(result["summary"]["node_types"]["event"], 1)
        self.assertEqual(result["summary"]["node_types"]["risk"], 1)


class LandReviewDecisionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = str(Path(tmp.name) / "land.db")
        self.queue = DurableNewsroomQueue(self.db)
        self.body = b"official notice fixture"
        self.url = "https://zygh.xa.gov.cn/example.html"
        self.raw_hash = hashlib.sha256(self.body).hexdigest()
        self.document = {"url": self.url, "raw_sha256": self.raw_hash,
                         "raw_body": self.body, "text": self.body.decode(),
                         "retrieved_at": "2026-12-28T00:00:00Z", "mime_type": "text/plain"}
        doc = self.queue.store_official_document("land", self.document)
        self.review = {"url": self.url, "raw_sha256": self.raw_hash,
                       "evidence_digest": doc["digest"], "issues": ["missing:parcel_id"]}
        self.review_id = self.queue.store_land_review("land", self.review)

    def resolve(self, **overrides):
        options = {"decision": "follow_up", "reviewer": "editor", "reason": "Need source",
                   "authorized": True}
        options.update(overrides)
        return self.queue.resolve_land_review("land", self.review_id, **options)

    def test_decision_audit_persists_and_original_unchanged(self):
        self.assertEqual(self.queue.land_review_items("land")[0]["status"], "pending")
        record = self.resolve()
        self.assertTrue(record["inserted"])
        self.assertFalse(record["publication_authorized"])
        reopened = DurableNewsroomQueue(self.db)
        item = reopened.land_review_items("land")[0]
        self.assertEqual(item["review_sha256"], self.review_id)
        self.assertEqual(item["decision"], "follow_up")
        self.assertEqual(item["review"], self.review)
        self.assertEqual(reopened.land_reviews("land"), [self.review])
        self.assertEqual(reopened.official_raw_document("land", self.url, self.raw_hash), self.body)
        self.assertFalse(item["publication_authorized"])

    def test_existing_database_migrates_without_losing_review(self):
        # Simulate an existing installation without the new audit table.
        with self.queue._connect() as conn:
            conn.execute("DROP TABLE astra_land_review_decisions")
        reopened = DurableNewsroomQueue(self.db)
        self.assertEqual(reopened.land_reviews("land"), [self.review])
        self.assertEqual(reopened.land_review_items("land")[0]["status"], "pending")
        self.assertTrue(self.resolve()["inserted"])

    def test_identical_retry_is_idempotent_and_conflict_rejected(self):
        first = self.resolve()
        second = self.resolve()
        self.assertFalse(second["inserted"])
        self.assertEqual(first["decided_at"], second["decided_at"])
        with self.assertRaisesRegex(ValueError, "immutable"):
            self.resolve(decision="reviewed")
        self.assertEqual(self.queue.land_review_items("land")[0]["decision"], "follow_up")

    def test_review_cli_is_explicit_and_backward_compatible(self):
        from codex.cli import main
        path = Path(self.db).parent / "decision.json"
        path.write_text(json.dumps({"review_sha256": self.review_id,
                                    "decision": "dismissed", "reviewer": "editor",
                                    "reason": "Duplicate evidence"}), encoding="utf-8")
        base = ["codex", "land-resolve", str(path), "--project", "land", "--db", self.db]
        with patch("sys.argv", base), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                main()
        out = io.StringIO()
        with patch("sys.argv", base + ["--authorize-local"]), redirect_stdout(out):
            main()
        self.assertFalse(json.loads(out.getvalue())["publication_authorized"])
        base = ["codex", "land-reviews", "--project", "land", "--db", self.db,
                "--authorize-local"]
        for flags in ([], ["--include-decisions"]):
            out = io.StringIO()
            with patch("sys.argv", base + flags), redirect_stdout(out):
                main()
            row = json.loads(out.getvalue())["reviews"][0]
            if flags:
                self.assertEqual(row["decision"], "dismissed")
                self.assertFalse(row["publication_authorized"])
            else:
                self.assertEqual(row, self.review)

    def test_reviewer_and_reason_are_canonicalized_in_audit_record(self):
        record = self.resolve(reviewer="  editor  ", reason="  Confirmed source review  ")
        self.assertEqual(record["reviewer"], "editor")
        self.assertEqual(record["reason"], "Confirmed source review")
        reopened = DurableNewsroomQueue(self.db)
        item = reopened.land_review_items("land")[0]
        self.assertEqual(item["reviewer"], "editor")
        self.assertEqual(item["reason"], "Confirmed source review")
        replay = reopened.resolve_land_review(
            "land", self.review_id, decision="follow_up", reviewer="editor",
            reason="Confirmed source review", authorized=True)
        self.assertFalse(replay["inserted"])

    def test_whitespace_only_reviewer_is_rejected_without_decision(self):
        with self.assertRaises(ValueError):
            self.resolve(reviewer=" \t\n ")
        item = self.queue.land_review_items("land")[0]
        self.assertEqual(item["status"], "pending")
        self.assertIsNone(item["decision"])

    def test_authorization_input_and_project_isolation(self):
        with self.assertRaises(PermissionError):
            self.resolve(authorized=False)
        with self.assertRaises(ValueError):
            self.resolve(decision="publish")
        with self.assertRaises(ValueError):
            self.resolve(reason=" ")
        with self.assertRaises(ValueError):
            self.queue.resolve_land_review("other", self.review_id, decision="reviewed",
                                           reviewer="editor", reason="test", authorized=True)
        self.assertEqual(self.queue.land_review_items("other"), [])
        other_doc = self.queue.store_official_document("other", self.document)
        other_id = self.queue.store_land_review(
            "other", {**self.review, "evidence_digest": other_doc["digest"]})
        self.assertEqual(self.review_id, other_id)
        self.resolve()
        self.assertEqual(self.queue.land_review_items("other")[0]["status"], "pending")


class EvidenceTests(unittest.TestCase):
    def test_url_does_not_verify_claim(self):
        evidence = build_evidence({"title": "测试", "url": "https://www.gov.cn/",
                                   "source": "政府"}, {"materials": ["原始公告"]})
        self.assertEqual(evidence[0]["status"], "needs_check")
        result = assess_confidence(evidence, has_metrics=True, has_original_url=True)
        self.assertNotEqual(result["verification_status"], "verified")

    def test_missing_material_does_not_increase_confidence(self):
        evidence = build_evidence({"title": "测试", "url": "https://www.gov.cn/"})
        a = assess_confidence(evidence)
        b = assess_confidence(evidence, required_materials=["公告"])
        self.assertEqual(a["confidence"], b["confidence"])


if __name__ == "__main__":
    unittest.main()

