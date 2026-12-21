import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from codex.services.durable_newsroom_queue import DurableNewsroomQueue
from codex.services.official_document_connector import OfficialDocumentConnector
from codex.services.tool_gateway import ToolGateway

URL = "https://www.gov.cn/example"
BODY = "原始资料".encode("utf-8")


class Response:
    status_code = 200
    headers = {"Content-Type": "text/plain; charset=utf-8"}
    encoding = "utf-8"

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def iter_content(self, chunk_size):
        yield BODY


class Session:
    def get(self, url, **kwargs):
        assert url == URL
        assert kwargs["allow_redirects"] is False
        return Response()


class RawArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = str(Path(tmp.name) / "archive.db")
        self.queue = DurableNewsroomQueue(self.path)

    def test_original_archive_reopens_and_is_project_scoped(self):
        connector = OfficialDocumentConnector(Session())
        gateway = ToolGateway(self.queue, "test", approved_urls=[URL], connector=connector)
        result = gateway.execute("fetch_official_document", {"url": URL})[0]
        self.assertTrue(result["raw_archived"])
        self.assertNotIn("raw_body", result)
        json.dumps(result)
        reopened = DurableNewsroomQueue(self.path)
        self.assertEqual(reopened.official_raw_document("test", URL, result["raw_sha256"]), BODY)
        with self.assertRaises(KeyError):
            reopened.official_raw_document("other", URL, result["raw_sha256"])

    def test_integrity_mismatch_is_rejected(self):
        document = OfficialDocumentConnector(Session()).fetch(URL, authorized=True)
        document["raw_body"] = b"tampered"
        with self.assertRaises(ValueError):
            self.queue.store_official_document("test", document)
        self.assertEqual(self.queue.official_documents("test"), [])

    def test_legacy_fingerprint_only_does_not_claim_archived(self):
        document = OfficialDocumentConnector(Session()).fetch(URL, authorized=True)
        del document["raw_body"]
        saved = self.queue.store_official_document("test", document)
        self.assertFalse(saved["raw_archived"])
        with self.assertRaises(KeyError):
            self.queue.official_raw_document("test", URL, hashlib.sha256(BODY).hexdigest())

    def test_html_review_uses_archived_project_and_mime(self):
        url = "https://zygh.xa.gov.cn/example.html"
        body = b"<table><tr><th>ID</th></tr><tr><td>A1</td></tr></table>"
        digest = hashlib.sha256(body).hexdigest()
        document = {"url": url, "raw_sha256": digest, "raw_body": body,
                    "text": "ID A1", "retrieved_at": "2026-12-21",
                    "mime_type": "text/html"}
        self.queue.store_official_document("land", document)
        reopened = DurableNewsroomQueue(self.path)
        records = reopened.official_html_table_review("land", url, digest)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["raw_sha256"], digest)
        self.assertFalse(records[0]["publication_authorized"])
        with self.assertRaises(KeyError):
            reopened.official_html_table_review("other", url, digest)
        self.queue.store_official_document("pdf", dict(document, mime_type="application/pdf"))
        with self.assertRaises(ValueError):
            reopened.official_html_table_review("pdf", url, digest)
        self.queue.store_official_document("legacy", {k: v for k, v in document.items() if k != "raw_body"})
        with self.assertRaises(KeyError):
            reopened.official_html_table_review("legacy", url, digest)
