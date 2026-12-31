import unittest

from codex.services.exchange_disclosure_connector import ExchangeDisclosureConnector

INDEX = "https://www.cninfo.com.cn/new/disclosure"
DOC = "https://static.cninfo.com.cn/finalpage/2026-12-30/1234567890.PDF"
DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


def record(**changes):
    value = {
        "issuer": "示例股份有限公司",
        "code": "000001",
        "title": "关于重大事项的公告",
        "announcement_date": "2026年12月30日",
        "document_url": DOC,
        "document_sha256": DIGEST_A,
    }
    value.update(changes)
    return value


class ExchangeDisclosureTests(unittest.TestCase):
    def setUp(self):
        self.adapter = ExchangeDisclosureConnector()

    def test_normalizes_official_record_with_provenance(self):
        result = self.adapter.normalize({"announcements": [record()]}, source_url=INDEX)
        item = result["announcements"][0]
        self.assertEqual(item["announcement_date"], "2026-12-30")
        self.assertEqual(item["source_url"], INDEX)
        self.assertEqual(item["document_sha256"], DIGEST_A)
        self.assertEqual(item["version_status"], "new")
        self.assertFalse(item["publication_authorized"])
        self.assertFalse(result["live_connectivity_verified"])

    def test_duplicate_records_are_deduplicated(self):
        result = self.adapter.normalize({"data": [record(), record()]}, source_url=INDEX)
        self.assertEqual(len(result["announcements"]), 1)
        self.assertEqual(result["duplicate_count"], 1)

    def test_changed_document_is_retained_as_new_version(self):
        prior = self.adapter.normalize({"data": [record()]}, source_url=INDEX)["announcements"]
        result = self.adapter.normalize(
            {"data": [record(document_sha256=DIGEST_B)]}, source_url=INDEX, prior=prior)
        self.assertEqual(result["announcements"][0]["version_status"], "changed")
        self.assertEqual(result["changed"][0]["document_sha256"], DIGEST_B)

    def test_changed_duplicate_in_same_batch_is_not_discarded(self):
        result = self.adapter.normalize(
            {"data": [record(), record(document_sha256=DIGEST_B)]}, source_url=INDEX)
        self.assertEqual(len(result["announcements"]), 2)
        self.assertEqual(result["announcements"][1]["version_status"], "changed")
        self.assertEqual(len(result["changed"]), 1)
        self.assertEqual(result["duplicate_count"], 0)

    def test_unchanged_document_is_identified(self):
        prior = self.adapter.normalize({"data": [record()]}, source_url=INDEX)["announcements"]
        result = self.adapter.normalize({"data": [record()]}, source_url=INDEX, prior=prior)
        self.assertEqual(result["announcements"][0]["version_status"], "unchanged")

    def test_rejects_unapproved_hosts_and_malformed_payloads(self):
        with self.assertRaises(PermissionError):
            self.adapter.normalize({"data": [record(document_url="https://example.com/a.pdf")]},
                                   source_url=INDEX)
        for payload in ([], {"data": "not-a-list"}, {"data": [None]}, {"data": [record(document_sha256="bad")]}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.adapter.normalize(payload, source_url=INDEX)

    def test_rejects_invalid_dates_and_record_budget(self):
        with self.assertRaises(ValueError):
            self.adapter.normalize({"data": [record(announcement_date="2026-02-30")]},
                                   source_url=INDEX)
        with self.assertRaises(ValueError):
            self.adapter.normalize({"data": [record()] * 501}, source_url=INDEX)

    def test_prior_snapshot_must_have_valid_fingerprint(self):
        with self.assertRaises(ValueError):
            self.adapter.normalize({"data": []}, source_url=INDEX,
                                   prior=[{"issuer_code": "000001", "document_sha256": "bad"}])


if __name__ == "__main__":
    unittest.main()
