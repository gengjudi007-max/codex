import hashlib
import unittest

from codex.services.reits_disclosure_connector import (
    compare_reits_document_versions, parse_reits_disclosure, validate_official_reits_url,
)


class ReitsDisclosureConnectorTests(unittest.TestCase):
    def parse(self, text):
        body = text.encode("utf-8")
        return parse_reits_disclosure(body, fund_code="508000", reporting_period="2026年三季度",
            source_url="https://www.sse.com.cn/disclosure/fund/notice.pdf",
            expected_sha256=hashlib.sha256(body).hexdigest())

    def test_extracts_reported_metrics_with_units_and_evidence(self):
        result = self.parse("出租率：92.5%\n租金收入：1.26亿元\n可供出租面积：12.5万平方米")
        self.assertEqual(result["status"], "review_required")
        self.assertFalse(result["publication_authorized"])
        by_key = {item["metric"]: item for item in result["metrics"]}
        self.assertEqual(by_key["occupancy_rate"]["reported_value"], "92.5")
        self.assertEqual(by_key["occupancy_rate"]["unit"], "%")
        self.assertEqual(by_key["rental_income"]["unit"], "亿元")
        self.assertEqual(by_key["gross_floor_area"]["unit"], "万平方米")
        self.assertIn("出租率：92.5%", by_key["occupancy_rate"]["quotation"])
        self.assertEqual(by_key["rental_income"]["value_type"], "reported")

    def test_missing_values_are_not_invented(self):
        self.assertEqual(self.parse("本报告披露运营情况良好。")["metrics"], [])

    def test_duplicate_metric_is_review_item(self):
        result = self.parse("出租率：92%\n出租率：93%")
        self.assertEqual(len(result["metrics"]), 2)
        self.assertEqual(result["metrics"][1]["issue"], "duplicate_metric")

    def test_fingerprint_mismatch_is_rejected(self):
        body = "出租率：92%".encode()
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            parse_reits_disclosure(body, fund_code="508000", reporting_period="2026Q3",
                source_url="https://www.sse.com.cn/a.pdf", expected_sha256="0" * 64)

    def test_non_official_or_unsafe_urls_are_rejected(self):
        for url in ("http://www.sse.com.cn/a.pdf", "https://sse.com.cn.evil.example/a.pdf",
                    "https://user@sse.com.cn/a.pdf", "https://127.0.0.1/a.pdf"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_official_reits_url(url)

    def test_malformed_url_authority_and_port_are_rejected_consistently(self):
        for url in ("https://www.sse.com.cn:invalid/a.pdf", "https://www.sse.com.cn:99999/a.pdf",
                    "https://[::1/a.pdf"):
            with self.subTest(url=url), self.assertRaisesRegex(ValueError, "invalid source URL authority or port"):
                validate_official_reits_url(url)

    def test_invalid_utf8_is_rejected(self):
        body = b"\xff"
        with self.assertRaises(UnicodeDecodeError):
            parse_reits_disclosure(body, fund_code="508000", reporting_period="2026Q3",
                source_url="https://www.sse.com.cn/a.pdf", expected_sha256=hashlib.sha256(body).hexdigest())

    def test_version_comparison(self):
        a, b = "a" * 64, "b" * 64
        self.assertEqual(compare_reits_document_versions(None, a), "new")
        self.assertEqual(compare_reits_document_versions(a, a), "unchanged")
        self.assertEqual(compare_reits_document_versions(a, b), "changed")
        with self.assertRaises(ValueError):
            compare_reits_document_versions(None, "bad")


if __name__ == "__main__":
    unittest.main()
