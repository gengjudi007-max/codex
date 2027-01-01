import hashlib
import tempfile
import unittest
from pathlib import Path
from codex.services.durable_newsroom_queue import DurableNewsroomQueue
from codex.services.land_notice_registry import LandNoticeRegistry


class LandRegistryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.queue = DurableNewsroomQueue(str(Path(tmp.name) / "land.db"))
        self.registry = LandNoticeRegistry(self.queue, "land")

    def notice(self, day, fields, event="挂牌", city="北京"):
        body = str((day, fields, event, city))
        saved = self.queue.store_official_document("land", {
            "url": "https://www.gov.cn/example",
            "raw_sha256": hashlib.sha256(body.encode()).hexdigest(),
            "text": body, "date": day,
            "retrieved_at": day + "T00:00:00Z", "mime_type": "text/plain",
        })
        return {"city": city, "parcel_id": "TEST-001", "notice_date": day,
                "event_type": event, "evidence_digest": saved["digest"], "fields": fields}

    def test_history_and_deduplication(self):
        old = self.notice("2026-10-01", {"public_facilities": "无偿移交", "sales_conditions": "预售", "far": "2.5"})
        new = self.notice("2026-11-01", {"public_facilities": "代建回购", "sales_conditions": "现房销售"}, "条件变更")
        self.assertTrue(self.registry.ingest(new)["inserted"])
        self.assertTrue(self.registry.ingest(old)["inserted"])
        self.assertFalse(self.registry.ingest(old)["inserted"])
        result = LandNoticeRegistry(self.queue, "land").compare("北京", "TEST-001")
        self.assertEqual(len(result["history"]), 2)
        change = result["comparisons"][0]
        self.assertEqual(change["changes"]["public_facilities"], {"before": "无偿移交", "after": "代建回购"})
        self.assertEqual(change["changes"]["sales_conditions"]["after"], "现房销售")
        self.assertEqual(change["not_disclosed_after"], ["far"])

    def test_project_and_city_isolation(self):
        notice = self.notice("2026-10-01", {"far": "2.5"})
        self.registry.ingest(notice)
        other = LandNoticeRegistry(self.queue, "other")
        with self.assertRaises(ValueError):
            other.ingest(notice)
        self.assertEqual(other.history("北京", "TEST-001"), [])
        self.assertEqual(self.registry.history("上海", "TEST-001"), [])

    def test_same_day_order_unknown(self):
        for value in ("2.5", "3.0"):
            self.registry.ingest(self.notice("2026-10-01", {"far": value}))
        change = self.registry.compare("北京", "TEST-001")["comparisons"][0]
        self.assertEqual(change["status"], "same_day_order_unknown")
        self.assertEqual(change["changes"], {})

    def test_invalid_fields_and_events(self):
        notice = self.notice("2026-10-01", {"far": "2.5"})
        for patch in ({"fields": {"unknown": "x"}}, {"event_type": "unknown"},
                      {"notice_date": "2026-02-30"}, {"parcel_id": ""},
                      {"evidence_digest": "missing"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.registry.ingest({**notice, **patch})
        self.assertEqual(self.registry.history("北京", "TEST-001"), [])

    def test_evidence_versions_survive_database_reopen_without_false_change(self):
        fields = {"public_facilities": "无偿移交", "sales_conditions": "现房销售"}
        first = self.notice("2026-10-01", fields)
        self.assertTrue(self.registry.ingest(first)["inserted"])

        body = b"recovered official notice copy"
        archived = self.queue.store_official_document("land", {
            "url": "https://www.gov.cn/recovered-copy",
            "raw_sha256": hashlib.sha256(body).hexdigest(),
            "text": body.decode(), "date": "2026-10-02",
            "retrieved_at": "2026-10-02T00:00:00Z", "mime_type": "text/plain",
        })
        self.assertTrue(self.registry.ingest(
            {**first, "evidence_digest": archived["digest"]})["inserted"])

        # Re-open the same SQLite database to exercise durable evidence history.
        reopened = DurableNewsroomQueue(self.queue.db_path)
        registry = LandNoticeRegistry(reopened, "land")
        history = registry.history("北京", "TEST-001")
        self.assertEqual(len(history), 2)
        self.assertEqual(
            {row["evidence_digest"] for row in history},
            {first["evidence_digest"], archived["digest"]},
        )
        self.assertEqual(registry.compare("北京", "TEST-001")["comparisons"], [])

        revised = self.notice("2026-11-01", {
            "public_facilities": "代建及回购", "sales_conditions": "现房销售"
        }, "条件变更")
        self.assertTrue(registry.ingest(revised)["inserted"])
        comparisons = registry.compare("北京", "TEST-001")["comparisons"]
        self.assertEqual(len(comparisons), 1)
        self.assertEqual(
            comparisons[0]["changes"]["public_facilities"],
            {"before": "无偿移交", "after": "代建及回购"},
        )

    def test_distinct_source_versions_with_identical_notice_do_not_create_false_change(self):
        fields = {"public_facilities": "无偿移交", "sales_conditions": "现房销售"}
        first = self.notice("2026-10-01", fields)
        self.assertTrue(self.registry.ingest(first)["inserted"])

        # A second official document has different raw bytes and URL, but the
        # same parcel/date/event/structured facts. Keep both evidence versions
        # without generating a false parcel-condition change.
        body = b"second official page copy; same structured notice"
        archived = self.queue.store_official_document("land", {
            "url": "https://www.gov.cn/second-copy",
            "raw_sha256": hashlib.sha256(body).hexdigest(),
            "text": body.decode(), "date": "2026-10-01",
            "retrieved_at": "2026-10-02T00:00:00Z", "mime_type": "text/plain",
        })
        duplicate = {**first, "evidence_digest": archived["digest"]}
        self.assertTrue(self.registry.ingest(duplicate)["inserted"])

        history = self.registry.history("北京", "TEST-001")
        self.assertEqual(len(history), 2)
        self.assertEqual({row["evidence_digest"] for row in history},
                         {first["evidence_digest"], archived["digest"]})
        self.assertEqual(self.registry.compare("北京", "TEST-001")["comparisons"], [])

        revised = self.notice("2026-11-01", {
            "public_facilities": "代建及回购", "sales_conditions": "现房销售"}, "条件变更")
        self.assertTrue(self.registry.ingest(revised)["inserted"])
        comparisons = self.registry.compare("北京", "TEST-001")["comparisons"]
        self.assertEqual(len(comparisons), 1)
        self.assertEqual(comparisons[0]["changes"]["public_facilities"],
                         {"before": "无偿移交", "after": "代建及回购"})
        self.assertEqual(comparisons[0]["status"], "candidate_changes")
