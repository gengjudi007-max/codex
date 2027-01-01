import hashlib
import json
import unittest

from codex.services.exchange_disclosure_connector import parse_disclosure_feed

SOURCE = "https://www.cninfo.com.cn/new/disclosure"
NOTICE = "https://static.cninfo.com.cn/finalpage/2027-01-01/example.pdf"


def archived(records, *, source=SOURCE):
    text = json.dumps({"announcements": records}, ensure_ascii=False)
    return {"url": source, "text": text,
            "raw_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}


def record(title="年度报告", url=NOTICE):
    return {"issuer": "示例股份有限公司", "announcement_date": "2027-01-01",
            "title": title, "url": url}


class ExchangeDisclosureConnectorTests(unittest.TestCase):
    def test_preserves_issuer_date_source_and_fingerprints(self):
        result = parse_disclosure_feed(archived([record()]))
        self.assertEqual(len(result), 1)
        item = result[0]
        self.assertEqual(item["issuer"], "示例股份有限公司")
        self.assertEqual(item["announcement_date"], "2027-01-01")
        self.assertEqual(item["source_url"], SOURCE)
        self.assertEqual(item["source_fingerprint"], archived([record()])["raw_sha256"])
        self.assertEqual(len(item["record_fingerprint"]), 64)
        self.assertEqual(item["change_status"], "new")

    def test_duplicate_identity_is_collapsed(self):
        result = parse_disclosure_feed(archived([record(), record()]))
        self.assertEqual(len(result), 1)

    def test_same_identity_changed_title_is_revision(self):
        first = parse_disclosure_feed(archived([record()]))[0]
        second = parse_disclosure_feed(
            archived([record(title="年度报告（修订版）")]),
            previous={first["identity"]: first["record_fingerprint"]},
        )[0]
        self.assertEqual(second["change_status"], "revised")
        self.assertNotEqual(second["record_fingerprint"], first["record_fingerprint"])

    def test_same_record_is_unchanged(self):
        first = parse_disclosure_feed(archived([record()]))[0]
        second = parse_disclosure_feed(
            archived([record()]),
            previous={first["identity"]: first["record_fingerprint"]},
        )[0]
        self.assertEqual(second["change_status"], "unchanged")

    def test_rejects_non_official_notice_url(self):
        with self.assertRaises(PermissionError):
            parse_disclosure_feed(archived([record(url="https://example.org/a.pdf")]))

    def test_rejects_non_official_feed_url(self):
        with self.assertRaises(PermissionError):
            parse_disclosure_feed(archived([record()], source="https://example.org/feed"))

    def test_rejects_malformed_feed_and_missing_fields(self):
        with self.assertRaises(ValueError):
            parse_disclosure_feed({"url": SOURCE, "text": "not-json", "raw_sha256": "a" * 64})
        with self.assertRaises(ValueError):
            parse_disclosure_feed(archived([{"issuer": "缺字段"}]))

    def test_rejects_oversized_feed(self):
        with self.assertRaises(ValueError):
            parse_disclosure_feed(archived([record()] * 501))

    def test_empty_feed_is_valid(self):
        self.assertEqual(parse_disclosure_feed(archived([])), [])


if __name__ == "__main__":
    unittest.main()
