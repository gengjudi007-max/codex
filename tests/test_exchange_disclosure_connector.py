import hashlib
import unittest

from codex.services.exchange_disclosure_connector import parse_exchange_disclosure


URL = "https://www.cninfo.com.cn/new/disclosure/detail?stockCode=000001"
BODY = """公司名称：平安银行股份有限公司
证券代码：000001
公告日期：2026年12月29日
公告标题：关于关联交易的公告
公告编号：临2026-001
公告类别：临时公告
"""


def document(text=BODY, url=URL):
    raw = text.encode("utf-8")
    return {"url": url, "text": text, "raw_sha256": hashlib.sha256(raw).hexdigest()}


class ExchangeDisclosureConnectorTests(unittest.TestCase):
    def test_extracts_explicit_metadata_and_exact_quotes(self):
        result = parse_exchange_disclosure(document(), project_id="issuer-000001")
        self.assertEqual(result["fields"]["issuer"], "平安银行股份有限公司")
        self.assertEqual(result["fields"]["security_code"], "000001")
        self.assertEqual(result["fields"]["announcement_date"], "2026-12-29")
        self.assertEqual(result["fields"]["title"], "关于关联交易的公告")
        self.assertEqual(result["quotes"]["announcement_date"], "公告日期：2026年12月29日")
        self.assertTrue(result["review_required"])
        self.assertFalse(result["publication_authorized"])

    def test_accepts_iso_date_and_alternate_labels(self):
        text = "上市公司：示例股份\n股票代码：600000\n披露日期：2026-12-28\n文件标题：年度报告摘要\n"
        result = parse_exchange_disclosure(document(text), project_id="p")
        self.assertEqual(result["fields"]["announcement_date"], "2026-12-28")
        self.assertEqual(result["fields"]["security_code"], "600000")
        self.assertEqual(result["fields"]["title"], "年度报告摘要")

    def test_tracks_first_duplicate_and_changed_fingerprints(self):
        first = document()
        changed = document(BODY.replace("临2026-001", "临2026-002"))
        prior = [{"project_id": "p", "url": URL, "raw_sha256": first["raw_sha256"]}]
        self.assertEqual(parse_exchange_disclosure(first, project_id="p")["version_status"], "first_seen")
        self.assertEqual(parse_exchange_disclosure(first, project_id="p", prior_versions=prior)["version_status"], "duplicate")
        self.assertEqual(parse_exchange_disclosure(changed, project_id="p", prior_versions=prior)["version_status"], "changed")

    def test_prior_versions_are_isolated_by_project_and_url(self):
        digest = document()["raw_sha256"]
        prior = [
            {"project_id": "other", "url": URL, "raw_sha256": digest},
            {"project_id": "p", "url": "https://www.cninfo.com.cn/other", "raw_sha256": digest},
        ]
        self.assertEqual(parse_exchange_disclosure(document(), project_id="p", prior_versions=prior)["version_status"], "first_seen")

    def test_preserves_all_equivalent_source_lines(self):
        text = BODY + "发行人：平安银行股份有限公司\\n"
        result = parse_exchange_disclosure(document(text), project_id="p")
        self.assertEqual(
            result["quotes"]["issuer"],
            ["公司名称：平安银行股份有限公司", "发行人：平安银行股份有限公司"],
        )
        self.assertEqual(result["fields"]["issuer"], "平安银行股份有限公司")
        self.assertTrue(result["review_required"])
        self.assertFalse(result["publication_authorized"])

    def test_conflicting_metadata_is_not_first_value_wins(self):
        result = parse_exchange_disclosure(document(BODY + "公司名称：另一家公司\n"), project_id="p")
        self.assertNotIn("issuer", result["fields"])
        self.assertIn("conflicting_issuer", result["review_items"])
        self.assertEqual(len(result["quotes"]["issuer"]), 2)

    def test_invalid_or_missing_dates_are_not_invented(self):
        text = "公司名称：示例公司\n证券代码：600000\n公告日期：2026年2月30日\n公告标题：测试公告\n"
        result = parse_exchange_disclosure(document(text), project_id="p")
        self.assertNotIn("announcement_date", result["fields"])
        self.assertIn("invalid_announcement_date", result["review_items"])

    def test_rejects_unapproved_url_and_malformed_document(self):
        with self.assertRaises(PermissionError):
            parse_exchange_disclosure(document(url="https://example.com/disclosure"), project_id="p")
        invalid = document()
        invalid["raw_sha256"] = "bad"
        with self.assertRaises(ValueError):
            parse_exchange_disclosure(invalid, project_id="p")
        invalid = document()
        invalid["text"] = " "
        with self.assertRaises(ValueError):
            parse_exchange_disclosure(invalid, project_id="p")

    def test_rejects_malformed_prior_fingerprint_in_matching_scope(self):
        prior = [{"project_id": "p", "url": URL, "raw_sha256": "bad"}]
        with self.assertRaises(ValueError):
            parse_exchange_disclosure(document(), project_id="p", prior_versions=prior)


if __name__ == "__main__":
    unittest.main()
