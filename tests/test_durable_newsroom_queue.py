"""Regression coverage for durable jobs, source verification and graph rebuild."""
from __future__ import annotations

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
