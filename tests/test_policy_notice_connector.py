import hashlib
import unittest

from codex.services.policy_notice_connector import parse_policy_notice

URL = "https://www.gov.cn/zhengce/2026-12/20/content_1234567.htm"
BODY = """文件标题：关于住房租赁管理的通知
发布机关：住房城乡建设部
发布日期：2026年12月20日
实施日期：2027年1月1日
文号：建规〔2026〕12号
公告类型：正式发布
"""

def document(text=BODY, url=URL):
    raw = text.encode("utf-8")
    return {"url": url, "text": text, "raw_sha256": hashlib.sha256(raw).hexdigest()}

class PolicyNoticeConnectorTests(unittest.TestCase):
    def test_extracts_explicit_metadata_and_source_quotes(self):
        result = parse_policy_notice(document(), project_id="housing")
        self.assertEqual(result["fields"]["issuer"], "住房城乡建设部")
        self.assertEqual(result["fields"]["publication_date"], "2026-12-20")
        self.assertEqual(result["fields"]["effective_date"], "2027-01-01")
        self.assertEqual(result["fields"]["document_action"], "original")
        self.assertEqual(result["quotes"]["effective_date"], "实施日期：2027年1月1日")
        self.assertTrue(result["review_required"])
        self.assertFalse(result["publication_authorized"])

    def test_marks_correction_and_withdrawal_only_from_explicit_type_label(self):
        self.assertEqual(parse_policy_notice(document(BODY.replace("正式发布", "更正")), project_id="p")["fields"]["document_action"], "correction")
        self.assertEqual(parse_policy_notice(document(BODY.replace("正式发布", "废止")), project_id="p")["fields"]["document_action"], "withdrawal")

    def test_tracks_first_duplicate_and_changed_fingerprints(self):
        first = document()
        prior = [{"project_id": "p", "url": URL, "raw_sha256": first["raw_sha256"]}]
        changed = document(BODY.replace("12号", "13号"))
        self.assertEqual(parse_policy_notice(first, project_id="p", prior_versions=prior)["version_status"], "duplicate")
        self.assertEqual(parse_policy_notice(changed, project_id="p", prior_versions=prior)["version_status"], "changed")
        self.assertEqual(parse_policy_notice(first, project_id="p")["version_status"], "first_seen")

    def test_prior_versions_are_isolated_by_project_and_url(self):
        other_project = [{"project_id": "other", "url": URL, "raw_sha256": document()["raw_sha256"]}]
        other_url = [{"project_id": "p", "url": "https://www.gov.cn/other.htm", "raw_sha256": document()["raw_sha256"]}]
        self.assertEqual(parse_policy_notice(document(), project_id="p", prior_versions=other_project)["version_status"], "first_seen")
        self.assertEqual(parse_policy_notice(document(), project_id="p", prior_versions=other_url)["version_status"], "first_seen")

    def test_conflicting_fields_are_review_only_not_first_value_wins(self):
        result = parse_policy_notice(document(BODY + "发布机关：国务院\n"), project_id="p")
        self.assertNotIn("issuer", result["fields"])
        self.assertIn("conflicting_issuer", result["review_items"])

    def test_missing_and_invalid_dates_are_not_invented(self):
        result = parse_policy_notice(document("发布机关：国务院\n发布日期：2026年2月30日\n实施日期：待定\n"), project_id="p")
        self.assertNotIn("publication_date", result["fields"])
        self.assertNotIn("effective_date", result["fields"])
        self.assertIn("invalid_publication_date", result["review_items"])
        self.assertIn("invalid_effective_date", result["review_items"])

    def test_rejects_unapproved_url_malformed_fingerprint_and_empty_text(self):
        with self.assertRaises(PermissionError):
            parse_policy_notice(document(url="https://example.com/policy"), project_id="p")
        invalid = document(); invalid["raw_sha256"] = "not-a-digest"
        with self.assertRaises(ValueError): parse_policy_notice(invalid, project_id="p")
        invalid = document(); invalid["text"] = " "
        with self.assertRaises(ValueError): parse_policy_notice(invalid, project_id="p")

    def test_rejects_malformed_prior_fingerprint_in_matching_scope(self):
        prior = [{"project_id": "p", "url": URL, "raw_sha256": "bad"}]
        with self.assertRaises(ValueError): parse_policy_notice(document(), project_id="p", prior_versions=prior)


    def test_preserves_all_equivalent_alias_quotations(self):
        text = BODY.replace("发布机关：住房城乡建设部", "发布机关：住房城乡建设部\\n发文机关：住房城乡建设部")
        result = parse_policy_notice(document(text), project_id="p")
        self.assertEqual(result["fields"]["issuer"], "住房城乡建设部")
        self.assertEqual(result["quotes"]["issuer"], [
            "发布机关：住房城乡建设部",
            "发文机关：住房城乡建设部",
        ])

    def test_preserves_all_conflicting_quotations_for_manual_review(self):
        text = BODY + "发文机关：国务院\\n"
        result = parse_policy_notice(document(text), project_id="p")
        self.assertNotIn("issuer", result["fields"])
        self.assertIn("conflicting_issuer", result["review_items"])
        self.assertEqual(result["quotes"]["issuer"], [
            "发布机关：住房城乡建设部",
            "发文机关：国务院",
        ])

if __name__ == "__main__":
    unittest.main()
