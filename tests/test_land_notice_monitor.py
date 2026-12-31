import hashlib
import io
import json
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path

from codex.services.durable_newsroom_queue import DurableNewsroomQueue
from codex.services.land_monitor import run_land_monitor

URL = "https://ghzrzyw.beijing.gov.cn/test"
TEXT = """城市：北京
地块编号：TEST-01
公告日期：2026-12-01
公告类型：挂牌
销售条件：现房销售
公建配套：无偿移交"""


class Connector:
    def __init__(self):
        self.text = TEXT
        self.fail = False

    def fetch(self, url, *, authorized=False):
        assert authorized
        if self.fail:
            raise RuntimeError("offline")
        return {"url": url, "source": url, "text": self.text, "date": "",
                "raw_sha256": hashlib.sha256(self.text.encode()).hexdigest(),
                "retrieved_at": "2026-12-02T00:00:00Z", "mime_type": "text/plain"}


class MonitorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.queue = DurableNewsroomQueue(str(Path(tmp.name) / "land.db"))
        self.connector = Connector()

    def run_monitor(self, **kwargs):
        return run_land_monitor(self.queue, "land", [{"city": "北京", "url": URL}],
                                authorized=True, connector=self.connector, **kwargs)

    def test_incremental_and_persistent(self):
        first = self.run_monitor(baseline=True)
        self.assertEqual(len(first["candidates"]), 1)
        self.assertTrue(first["candidates"][0]["baseline"])
        self.assertEqual(first["candidates"][0]["url"], URL)
        second = self.run_monitor()
        self.assertEqual(second["candidates"], [])
        self.assertEqual(len(second["unchanged"]), 1)
        self.connector.text += "\n其他信息：新增页脚"
        self.assertEqual(self.run_monitor()["candidates"], [])
        self.connector.text = TEXT.replace("2026-12-01", "2026-12-02").replace(
            "挂牌", "条件变更").replace("无偿移交", "代建及回购")
        third = self.run_monitor()
        self.assertEqual(len(third["candidates"]), 1)
        changes = third["candidates"][0]["comparisons"]
        self.assertTrue(any(c["changes"].get("public_facilities", {}).get("after")
                            == "代建及回购" for c in changes))
        self.assertFalse(third["publication_authorized"])

    def test_independent_parcels_and_repeat(self):
        self.connector.text = TEXT + "\n\n" + TEXT.replace("TEST-01", "TEST-02").replace("无偿移交", "代建及回购")
        result = self.run_monitor()
        self.assertEqual(len(result["candidates"]), 2)
        self.assertEqual(result["reviews"], [])
        self.assertEqual(len(self.run_monitor()["unchanged"]), 2)
        self.assertFalse(result["publication_authorized"])

    def test_incomplete_second_parcel_requires_review(self):
        self.connector.text = TEXT + "\n\n地块编号：TEST-02"
        result = self.run_monitor()
        self.assertEqual(len(result["candidates"]), 1)
        self.assertEqual(len(result["reviews"]), 1)
        self.assertIn("missing:city", result["reviews"][0]["issues"])
        self.assertEqual(result["status"], "partial")

    def test_duplicate_identifier_requires_review(self):
        self.connector.text = TEXT + "\n\n" + TEXT.replace("地块编号", "地籍编号")
        result = self.run_monitor()
        self.assertEqual(result["candidates"], [])
        self.assertEqual(len(result["reviews"]), 2)
        self.assertTrue(all("duplicate:parcel_id" in item["issues"]
                            for item in result["reviews"]))
        self.assertEqual(result["status"], "partial")
        self.assertFalse(result["publication_authorized"])

    def test_archived_html_tables_are_review_only(self):
        body = b"<table><tr><th>ID</th></tr><tr><td>A1</td></tr></table>"
        original = self.connector.fetch

        def fetch(url, *, authorized=False):
            return dict(original(url, authorized=authorized), raw_body=body,
                        raw_sha256=hashlib.sha256(body).hexdigest(),
                        mime_type="text/html")

        self.connector.fetch = fetch
        result = self.run_monitor()
        self.assertEqual(result["candidates"], [])
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["reviews"][0]["issues"], ["html_table_review_required"])
        self.assertEqual(result["reviews"][0]["tables"][0]["raw_sha256"],
                         hashlib.sha256(body).hexdigest())
        self.assertFalse(result["publication_authorized"])
        self.assertEqual(result["reviews"][0]["tables"][0]["headers"], [[["ID", 1, 1]]])
        self.assertEqual(self.queue.land_reviews("land"), result["reviews"])
        self.run_monitor()
        reopened = DurableNewsroomQueue(self.queue.db_path)
        self.assertEqual(reopened.land_reviews("land"), result["reviews"])
        self.assertEqual(reopened.land_reviews("other"), [])
        with self.assertRaises(ValueError):
            reopened.store_land_review("other", result["reviews"][0])

    def test_review_cli_scope_and_bounds(self):
        from codex.cli import main
        self.connector.text = TEXT + "\n\n地块编号：TEST-02"
        expected = self.run_monitor()["reviews"]
        self.assertTrue(expected)
        base = ["codex", "land-reviews", "--db", str(self.queue.db_path)]
        for project, reviews in (("land", expected), ("other", [])):
            output = io.StringIO()
            with patch("sys.argv", base + ["--project", project, "--limit", "1",
                                           "--authorize-local"]), redirect_stdout(output):
                main()
            result = json.loads(output.getvalue())
            self.assertEqual(result["reviews"], reviews[:1])
            self.assertFalse(result["publication_authorized"])
            self.assertEqual(result["verification_status"], "needs_check")
        for extra in ([], ["--authorize-local", "--limit", "0"],
                      ["--authorize-local", "--limit", "1001"]):
            with patch("sys.argv", base + ["--project", "land"] + extra), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    main()

    def test_html_without_original_requires_review(self):
        original = self.connector.fetch

        def fetch(url, *, authorized=False):
            return dict(original(url, authorized=authorized), mime_type="text/html")

        self.connector.fetch = fetch
        result = self.run_monitor()
        self.assertEqual(result["candidates"], [])
        self.assertEqual(result["reviews"][0]["issues"], ["html_review_required"])
        self.assertEqual(result["failures"], [])

    def test_review_and_failure(self):
        self.connector.text = TEXT.replace("北京", "上海")
        result = self.run_monitor()
        self.assertEqual(result["candidates"], [])
        self.assertIn("city_mismatch", result["reviews"][0]["issues"])
        self.connector.fail = True
        result = self.run_monitor()
        self.assertEqual(result["status"], "partial")
        self.assertEqual(len(result["failures"]), 1)

    def test_reject_mismatched_host_and_unauthorized(self):
        for city, url in (("上海", URL), ("北京", "https://ghzrzyw.beijing.gov.cn.evil.test/"),
                          ("成都", "https://www.gov.cn/")):
            with self.assertRaises(PermissionError):
                run_land_monitor(self.queue, "land", [{"city": city, "url": url}],
                                 authorized=True, connector=self.connector)
        with self.assertRaises(PermissionError):
            run_land_monitor(self.queue, "land", [{"city": "北京", "url": URL}])

    
    def test_changed_original_with_same_structured_notice_is_retained_once(self):
        first = self.run_monitor(baseline=True)
        self.assertEqual(len(first["candidates"]), 1)

        # A page-chrome-only revision is distinct evidence, not a new land event.
        self.connector.text = TEXT + "\\n来源页面页脚：更新后的版权信息"
        second = self.run_monitor()
        self.assertEqual(second["candidates"], [])
        self.assertEqual(len(second["unchanged"]), 1)

        from codex.services.land_notice_registry import LandNoticeRegistry
        registry = LandNoticeRegistry(self.queue, "land")
        history = registry.history("北京", "TEST-01")
        self.assertEqual(len(history), 2)
        self.assertNotEqual(history[0]["evidence_digest"], history[1]["evidence_digest"])
        self.assertEqual(history[0]["notice_date"], history[1]["notice_date"])
        self.assertEqual(history[0]["event_type"], history[1]["event_type"])
        self.assertEqual(history[0]["fields"], history[1]["fields"])
        self.assertEqual(registry.compare("北京", "TEST-01")["comparisons"], [])

        # Replaying the same original is idempotent.
        self.run_monitor()
        self.assertEqual(len(registry.history("北京", "TEST-01")), 2)
