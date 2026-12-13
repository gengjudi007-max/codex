import hashlib
import tempfile
import unittest
from pathlib import Path

from codex.services.durable_newsroom_queue import DurableNewsroomQueue
from codex.services.official_document_connector import validate_url, OfficialDocumentConnector
from codex.services.tool_gateway import ToolGateway
from codex.services.research_loop import ResearchLoop

URL = "https://www.gov.cn/example"


class FakeConnector:
    def fetch(self, url, *, authorized=False):
        assert authorized
        return {"url": url, "source": url, "text": "土地公告", "date": "",
                "raw_sha256": hashlib.sha256(b"example").hexdigest(),
                "retrieved_at": "2026-12-13T00:00:00Z", "mime_type": "text/plain"}


class ResearchSecurityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.queue = DurableNewsroomQueue(str(Path(tmp.name) / "test.db"))
        self.gateway = ToolGateway(self.queue, "land", approved_urls=[URL],
                                   connector=FakeConnector(), max_calls=6)

    def test_url_allowlist(self):
        self.assertEqual(validate_url(URL), URL)
        for url in ("http://www.gov.cn/example", "https://gov.cn.example.org/",
                    "https://localhost/", "https://127.0.0.1/",
                    "https://user@www.gov.cn/", "https://www.gov.cn:8080/"):
            with self.subTest(url=url), self.assertRaises((ValueError, PermissionError)):
                validate_url(url)

    def test_connector_requires_authorization(self):
        with self.assertRaises(PermissionError):
            OfficialDocumentConnector().fetch(URL)

    def test_exact_url_and_unknown_tool(self):
        with self.assertRaises(PermissionError):
            self.gateway.execute("fetch_official_document", {"url": URL + "/other"})
        with self.assertRaises(PermissionError):
            self.gateway.execute("shell", {"command": "echo test"})
        self.assertEqual(self.gateway.calls, 0)

    def test_provenance_and_project_isolation(self):
        first = self.gateway.execute("fetch_official_document", {"url": URL})[0]
        second = self.gateway.execute("fetch_official_document", {"url": URL})[0]
        self.assertEqual(first["digest"], second["digest"])
        self.assertEqual(len(self.queue.official_documents("land")), 1)
        self.assertEqual(self.queue.official_documents("other"), [])
        self.assertEqual(len(self.queue.project_sources("land")), 1)
        self.assertEqual(self.queue.project_sources("other"), [])
        self.assertEqual(first["verification_status"], "needs_check")

    def test_budget(self):
        gateway = ToolGateway(self.queue, "land", max_calls=1)
        gateway.execute("search_project_evidence", {"query": "公告"})
        with self.assertRaises(RuntimeError):
            gateway.execute("search_project_evidence", {"query": "公告"})

    def test_research_loop(self):
        class Planner:
            def plan(self, payload):
                return {"objective": "土地研究", "tasks": [
                    {"id": "T1", "question": "土地公告", "source_type": "land_notice",
                     "priority": "high", "depends_on": [], "evidence_ids": [],
                     "deliverable": "公告"}]}
        loop = ResearchLoop(self.gateway, planner=Planner())
        with self.assertRaises(PermissionError):
            loop.run("土地")
        result = loop.run("土地", authorized=True)
        self.assertEqual(len(result["rounds"]), 2)
        self.assertEqual(len(result["evidence"]), 1)
        self.assertFalse(result["publication_authorized"])
        self.assertEqual(result["stop_reason"], "retrieval_complete")


if __name__ == "__main__":
    unittest.main()
