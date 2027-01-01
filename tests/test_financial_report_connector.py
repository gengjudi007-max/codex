import hashlib
import json
import unittest

from codex.services.financial_report_connector import parse_financial_report_records


URL = "https://www.cninfo.com.cn/new/disclosure/detail"
HOSTS = {"www.cninfo.com.cn"}


def archive(items=None, period="2026Q3", issuer="示例股份有限公司"):
    return json.dumps({
        "issuer": issuer,
        "report_period": period,
        "items": items or [{
            "metric": "营业收入", "value": "12345.67", "unit": "万元",
            "quote": "报告期内营业收入为12345.67万元。"
        }]
    }, ensure_ascii=False).encode("utf-8")


class FinancialReportConnectorTests(unittest.TestCase):
    def parse(self, raw=None, **kwargs):
        return parse_financial_report_records(
            raw or archive(), source_url=URL, allowed_hosts=HOSTS, **kwargs
        )

    def test_preserves_issuer_period_unit_quote_and_raw_fingerprint(self):
        raw = archive()
        result = self.parse(raw)
        record = result["records"][0]
        self.assertEqual(record["issuer"], "示例股份有限公司")
        self.assertEqual(record["report_period"], "2026Q3")
        self.assertEqual(record["unit"], "万元")
        self.assertIn("营业收入", record["source_quote"])
        self.assertEqual(record["raw_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertTrue(record["review_required"])
        self.assertFalse(result["publication_authorized"])

    def test_does_not_coerce_financial_values(self):
        record = self.parse()["records"][0]
        self.assertEqual(record["value"], "12345.67")
        self.assertIsInstance(record["value"], str)

    def test_classifies_new_unchanged_and_revised_by_source_period_metric(self):
        raw = archive()
        key = f"{URL}|2026Q3|营业收入"
        self.assertEqual(self.parse(raw)["records"][0]["version_status"], "new")
        self.assertEqual(
            self.parse(raw, prior_fingerprints={key: hashlib.sha256(raw).hexdigest()})
            ["records"][0]["version_status"], "unchanged"
        )
        self.assertEqual(
            self.parse(raw, prior_fingerprints={key: "0" * 64})
            ["records"][0]["version_status"], "revised"
        )

    def test_rejects_non_https_and_unapproved_hosts(self):
        with self.assertRaises(ValueError):
            parse_financial_report_records(archive(), source_url="http://www.cninfo.com.cn/a", allowed_hosts=HOSTS)
        with self.assertRaises(ValueError):
            parse_financial_report_records(archive(), source_url="https://cninfo.com.cn.evil.test/a", allowed_hosts=HOSTS)

    def test_rejects_credentials_and_fragments(self):
        with self.assertRaises(ValueError):
            parse_financial_report_records(archive(), source_url="https://user:pass@www.cninfo.com.cn/a", allowed_hosts=HOSTS)
        with self.assertRaises(ValueError):
            parse_financial_report_records(archive(), source_url=URL + "#part", allowed_hosts=HOSTS)

    def test_rejects_invalid_period_and_missing_source_quote(self):
        with self.assertRaises(ValueError):
            self.parse(archive(period="2026"))
        bad = archive([{"metric": "净利润", "value": "1", "unit": "元"}])
        with self.assertRaises(ValueError):
            self.parse(bad)

    def test_rejects_malformed_and_oversized_archives(self):
        with self.assertRaises(ValueError):
            self.parse(b"{")
        with self.assertRaises(ValueError):
            self.parse(b" " * (2 * 1024 * 1024 + 1))

    def test_duplicate_metric_is_flagged_for_review(self):
        item = {"metric": "净利润", "value": "1", "unit": "元", "quote": "净利润1元"}
        result = self.parse(archive([item, item]))
        self.assertEqual(len(result["records"]), 2)
        self.assertEqual(result["records"][1]["ambiguity"], "duplicate_metric_in_document")
        self.assertTrue(all(r["review_required"] for r in result["records"]))


if __name__ == "__main__":
    unittest.main()
