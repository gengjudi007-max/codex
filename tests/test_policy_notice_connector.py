import unittest

from codex.services.policy_notice_connector import parse_policy_notice


URL = "https://www.gov.cn/zhengce/2026-12/31/content_1234567.htm"
DIGEST = "a" * 64
TEXT = """标题：关于规范住房租赁市场的通知
发布机构：住房和城乡建设部
发布日期：2026年12月31日
施行日期：2027-02-01
文号：建房〔2026〕99号
政策状态：现行有效"""


class PolicyNoticeParserTests(unittest.TestCase):
    def test_extracts_explicit_metadata_and_quotes(self):
        result = parse_policy_notice(TEXT, URL, DIGEST)
        self.assertEqual(result["status"], "candidate")
        self.assertEqual(result["notice"]["publication_date"], "2026-12-31")
        self.assertEqual(result["notice"]["effective_date"], "2027-02-01")
        self.assertEqual(result["notice"]["policy_status"], "active")
        self.assertEqual(result["quotes"]["issuing_body"], "发布机构：住房和城乡建设部")
        self.assertFalse(result["publication_authorized"])

    def test_repeated_equivalent_labels_preserve_every_exact_quote(self):
        text = TEXT + "\n文件名称：关于规范住房租赁市场的通知\n发文机关：住房和城乡建设部"
        result = parse_policy_notice(text, URL, DIGEST)
        self.assertEqual(result["status"], "candidate")
        self.assertEqual(result["quotes"]["title"], [
            "标题：关于规范住房租赁市场的通知",
            "文件名称：关于规范住房租赁市场的通知",
        ])
        self.assertEqual(result["quotes"]["issuing_body"], [
            "发布机构：住房和城乡建设部",
            "发文机关：住房和城乡建设部",
        ])

    def test_missing_effective_date_is_not_inferred(self):
        result = parse_policy_notice("\n".join(TEXT.splitlines()[:3]), URL, DIGEST)
        self.assertIsNone(result["notice"]["effective_date"])
        self.assertEqual(result["status"], "candidate")
        self.assertEqual(result["notice"]["policy_status"], "unconfirmed")

    def test_conflicting_and_invalid_dates_require_review(self):
        text = TEXT + "\n发布日期：2026年2月30日"
        result = parse_policy_notice(text, URL, DIGEST)
        self.assertEqual(result["status"], "review_required")
        self.assertIn("conflicting:publication_date", result["issues"])
        self.assertIsNone(result["notice"]["publication_date"])

    def test_explicit_withdrawal_and_correction_are_retained(self):
        for label, expected in (("废止", "withdrawn"), ("更正", "corrected")):
            result = parse_policy_notice(TEXT.replace("现行有效", label), URL, DIGEST)
            self.assertEqual(result["notice"]["policy_status"], expected)

    def test_unapproved_source_and_bad_fingerprint_rejected(self):
        with self.assertRaises(PermissionError):
            parse_policy_notice(TEXT, "https://example.com/policy", DIGEST)
        with self.assertRaises(ValueError):
            parse_policy_notice(TEXT, URL, "not-a-digest")

    def test_oversized_or_empty_text_rejected(self):
        with self.assertRaises(ValueError):
            parse_policy_notice(" ", URL, DIGEST)
        with self.assertRaises(ValueError):
            parse_policy_notice("x" * 100001, URL, DIGEST)


    def test_equivalent_date_formats_are_normalized_without_losing_exact_quotes(self):
        text = TEXT + "\n发布时间：2026-12-31\n生效日期：2027年2月1日"
        result = parse_policy_notice(text, URL, DIGEST)
        self.assertEqual(result["status"], "candidate")
        self.assertEqual(result["notice"]["publication_date"], "2026-12-31")
        self.assertEqual(result["notice"]["effective_date"], "2027-02-01")
        self.assertEqual(result["quotes"]["publication_date"], [
            "发布日期：2026年12月31日",
            "发布时间：2026-12-31",
        ])
        self.assertEqual(result["quotes"]["effective_date"], [
            "施行日期：2027-02-01",
            "生效日期：2027年2月1日",
        ])


if __name__ == "__main__":
    unittest.main()
