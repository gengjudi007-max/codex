import hashlib
import unittest
from codex.services.exchange_disclosure_connector import parse_exchange_disclosure

URL = "https://www.cninfo.com.cn/new/disclosure/detail?plate=sse&orgId=9900000000"
BODY = """公司名称：示例股份有限公司
公告标题：关于签订重大合同的公告
公告日期：2026年12月29日
公告编号：2026-088
公告类别：临时公告
"""

def document(text=BODY, url=URL):
    return {"url":url,"text":text,"raw_sha256":hashlib.sha256(text.encode("utf-8")).hexdigest(),"raw_body":text.encode("utf-8")}

class ExchangeDisclosureConnectorTests(unittest.TestCase):
    def test_extracts_fields_and_exact_quotes(self):
        result=parse_exchange_disclosure(document(),project_id="listed-companies")
        self.assertEqual(result["fields"]["issuer"],"示例股份有限公司")
        self.assertEqual(result["fields"]["title"],"关于签订重大合同的公告")
        self.assertEqual(result["fields"]["announcement_date"],"2026-12-29")
        self.assertEqual(result["quotes"]["announcement_date"],"公告日期：2026年12月29日")
        self.assertTrue(result["review_required"]); self.assertFalse(result["publication_authorized"])
        self.assertTrue(result["fingerprint_verified"])
    def test_first_duplicate_and_changed_fingerprints(self):
        first=document(); prior=[{"project_id":"p","url":URL,"raw_sha256":first["raw_sha256"]}]
        changed=document(BODY.replace("2026-088","2026-089"))
        self.assertEqual(parse_exchange_disclosure(first,project_id="p",prior_versions=prior)["version_status"],"duplicate")
        self.assertEqual(parse_exchange_disclosure(changed,project_id="p",prior_versions=prior)["version_status"],"changed")
        self.assertEqual(parse_exchange_disclosure(first,project_id="p")["version_status"],"first_seen")
    def test_project_and_url_history_isolation(self):
        digest=document()["raw_sha256"]
        prior=[{"project_id":"other","url":URL,"raw_sha256":digest},{"project_id":"p","url":"https://www.cninfo.com.cn/other","raw_sha256":digest}]
        self.assertEqual(parse_exchange_disclosure(document(),project_id="p",prior_versions=prior)["version_status"],"first_seen")
    def test_conflicting_issuer_requires_review(self):
        result=parse_exchange_disclosure(document(BODY+"公司名称：另一家公司\n"),project_id="p")
        self.assertNotIn("issuer",result["fields"]); self.assertIn("conflicting_issuer",result["review_items"])
    def test_invalid_date_is_not_invented(self):
        text="公司名称：示例股份有限公司\n公告标题：测试公告\n公告日期：2026年2月30日\n"
        result=parse_exchange_disclosure(document(text),project_id="p")
        self.assertNotIn("announcement_date",result["fields"]); self.assertIn("invalid_announcement_date",result["review_items"])
    def test_rejects_non_official_url_and_bad_fingerprint(self):
        with self.assertRaises(PermissionError): parse_exchange_disclosure(document(url="https://example.com/x"),project_id="p")
        invalid=document(); invalid["raw_sha256"]="bad"
        with self.assertRaises(ValueError): parse_exchange_disclosure(invalid,project_id="p")
    def test_rejects_empty_oversized_text_and_invalid_scope(self):
        with self.assertRaises(ValueError): parse_exchange_disclosure(document(" "),project_id="p")
        with self.assertRaises(ValueError): parse_exchange_disclosure(document("x"*100001),project_id="p")
        with self.assertRaises(ValueError): parse_exchange_disclosure(document(),project_id=" ")
    def test_rejects_raw_bytes_that_do_not_match_fingerprint(self):
        invalid = document()
        invalid["raw_body"] = b"different archived bytes"
        with self.assertRaisesRegex(ValueError, "fingerprint mismatch"):
            parse_exchange_disclosure(invalid, project_id="p")

    def test_missing_raw_bytes_are_explicitly_unverified(self):
        item = document()
        item.pop("raw_body")
        result = parse_exchange_disclosure(item, project_id="p")
        self.assertFalse(result["fingerprint_verified"])
        self.assertIn("raw_fingerprint_not_reverified", result["review_items"])

    def test_rejects_non_bytes_raw_body(self):
        invalid = document()
        invalid["raw_body"] = "not bytes"
        with self.assertRaisesRegex(ValueError, "must be bytes"):
            parse_exchange_disclosure(invalid, project_id="p")

    def test_rejects_bad_prior_fingerprint(self):
        prior=[{"project_id":"p","url":URL,"raw_sha256":"bad"}]
        with self.assertRaises(ValueError): parse_exchange_disclosure(document(),project_id="p",prior_versions=prior)


    def test_verified_original_bytes_do_not_verify_substituted_extracted_text(self):
        item = document()
        item["text"] = BODY.replace("示例股份有限公司", "冒名公司")
        result = parse_exchange_disclosure(item, project_id="listed-companies")
        self.assertTrue(result["fingerprint_verified"])
        self.assertFalse(result["text_matches_raw_bytes"])
        self.assertIn("extracted_text_not_byte_identical_to_original", result["review_items"])
        self.assertTrue(result["review_required"])
        self.assertFalse(result["publication_authorized"])

if __name__ == "__main__": unittest.main()
