import hashlib
import json
import unittest

from codex.services.reits_disclosure_connector import parse_reits_disclosure


URL = "https://www.sse.com.cn/disclosure/fund/2026-report.json"


def archive(items=None, period="2026Q3", url=URL, source_text="出租率：92.5%"):
    items = items or [{
        "metric": "出租率",
        "value": "92.5",
        "unit": "%",
        "quote": "出租率：92.5%",
    }]
    payload = {
        "fund_code": "508001",
        "report_period": period,
        "source_url": url,
        "source_text": source_text,
        "items": items,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return raw


class ReitsDisclosureParserTests(unittest.TestCase):
    def test_extracts_reported_metric_with_exact_evidence(self):
        raw = archive()
        result = parse_reits_disclosure(raw)
        self.assertEqual(result["records"][0]["metric"], "出租率")
        self.assertEqual(result["records"][0]["value"], "92.5")
        self.assertEqual(result["records"][0]["unit"], "%")
        self.assertEqual(result["records"][0]["value_type"], "reported")
        self.assertEqual(result["records"][0]["quote"], "出租率：92.5%")
        self.assertEqual(result["raw_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertTrue(result["review_required"])
        self.assertFalse(result["publication_authorized"])

    def test_new_unchanged_and_revised_are_metric_scoped(self):
        first = archive()
        digest = hashlib.sha256(first).hexdigest()
        prior = [{
            "fund_code": "508001", "report_period": "2026Q3",
            "source_url": URL, "metric": "出租率", "raw_sha256": digest,
        }]
        self.assertEqual(parse_reits_disclosure(first, prior_versions=prior)["records"][0]["version_status"], "unchanged")
        changed = archive([{"metric": "出租率", "value": "93.0", "unit": "%", "quote": "出租率：93.0%"}], source_text="出租率：93.0%")
        self.assertEqual(parse_reits_disclosure(changed, prior_versions=prior)["records"][0]["version_status"], "revised")
        prior_other_metric = [dict(prior[0], metric="续租率")]
        self.assertEqual(parse_reits_disclosure(first, prior_versions=prior_other_metric)["records"][0]["version_status"], "new")

    def test_reversion_is_compared_with_latest_metric_version(self):
        first = archive()
        second = archive([{"metric": "出租率", "value": "93.0", "unit": "%", "quote": "出租率：93.0%"}], source_text="出租率：93.0%")
        prior = [
            {"fund_code": "508001", "report_period": "2026Q3", "source_url": URL,
             "metric": "出租率", "raw_sha256": hashlib.sha256(first).hexdigest()},
            {"fund_code": "508001", "report_period": "2026Q3", "source_url": URL,
             "metric": "出租率", "raw_sha256": hashlib.sha256(second).hexdigest()},
        ]
        self.assertEqual(parse_reits_disclosure(first, prior_versions=prior)["records"][0]["version_status"], "revised")

    def test_isolates_fund_period_and_source_history(self):
        raw = archive()
        digest = hashlib.sha256(raw).hexdigest()
        prior = [
            {"fund_code": "508002", "report_period": "2026Q3", "source_url": URL, "metric": "出租率", "raw_sha256": digest},
            {"fund_code": "508001", "report_period": "2026Q2", "source_url": URL, "metric": "出租率", "raw_sha256": digest},
            {"fund_code": "508001", "report_period": "2026Q3", "source_url": "https://www.sse.com.cn/other.json", "metric": "出租率", "raw_sha256": digest},
        ]
        self.assertEqual(parse_reits_disclosure(raw, prior_versions=prior)["records"][0]["version_status"], "new")

    def test_rejects_quote_not_present_in_original_archive(self):
        raw = archive([{"metric": "出租率", "value": "92.5", "unit": "%", "quote": "出租率：99%"}])
        with self.assertRaises(ValueError):
            parse_reits_disclosure(raw)

    def test_rejects_missing_separate_source_text(self):
        payload = {
            "fund_code": "508001", "report_period": "2026Q3", "source_url": URL,
            "items": [{"metric": "出租率", "value": "92.5", "unit": "%", "quote": "出租率：92.5%"}],
        }
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        with self.assertRaises(ValueError):
            parse_reits_disclosure(raw)

    def test_rejects_duplicate_metrics(self):
        item = {"metric": "出租率", "value": "92.5", "unit": "%", "quote": "出租率：92.5%"}
        with self.assertRaises(ValueError):
            parse_reits_disclosure(archive([item, item]))

    def test_rejects_numeric_values_and_missing_units(self):
        for item in (
            {"metric": "出租率", "value": 92.5, "unit": "%", "quote": "出租率：92.5%"},
            {"metric": "出租率", "value": "92.5", "unit": "", "quote": "出租率：92.5%"},
        ):
            with self.assertRaises(ValueError):
                parse_reits_disclosure(archive([item]))

    def test_rejects_invalid_period_url_and_fingerprint(self):
        with self.assertRaises(ValueError):
            parse_reits_disclosure(archive(period="2026"))
        with self.assertRaises(PermissionError):
            parse_reits_disclosure(archive(url="https://example.com/a.json"))
        raw = archive()
        prior = [{"fund_code": "508001", "report_period": "2026Q3", "source_url": URL, "metric": "出租率", "raw_sha256": "bad"}]
        with self.assertRaises(ValueError):
            parse_reits_disclosure(raw, prior_versions=prior)

    def test_rejects_malformed_or_oversized_archive(self):
        with self.assertRaises(ValueError):
            parse_reits_disclosure(b"{")
        with self.assertRaises(ValueError):
            parse_reits_disclosure(b"x" * 2_000_001)


if __name__ == "__main__":
    unittest.main()
