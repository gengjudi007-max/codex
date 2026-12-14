import unittest
from codex.services.land_notice_parser import parse_land_notice

TEXT = """城市：北京
宗地编号：TEST-001
公告日期：2026-12-01
公告类型：条件变更
起始总价：22亿元
公建配套：代建及回购
销售条件：现房销售"""

class LandParserTests(unittest.TestCase):
    def test_extract_source_wording(self):
        result = parse_land_notice(TEXT, "a" * 64)
        self.assertEqual(result["status"], "candidate")
        self.assertEqual(result["notice"]["parcel_id"], "TEST-001")
        self.assertEqual(result["notice"]["fields"]["starting_price"], "22亿元")
        self.assertEqual(result["notice"]["fields"]["public_facilities"], "代建及回购")
        self.assertEqual(result["quotes"]["sales_conditions"], "销售条件：现房销售")
        self.assertEqual(result["verification_status"], "needs_check")

    def test_conflicts_are_not_guessed(self):
        result = parse_land_notice(TEXT + "\n地块编号：TEST-002", "a" * 64)
        self.assertEqual(result["status"], "review_required")
        self.assertIn("conflicting:parcel_id", result["issues"])
        self.assertNotIn("parcel_id", result["notice"])

    def test_invalid_date_and_missing_fields(self):
        result = parse_land_notice("发布日期：2026-02-30", "a" * 64)
        self.assertIn("invalid:notice_date", result["issues"])
        self.assertIn("missing:city", result["issues"])

    def test_invalid_evidence_digest(self):
        with self.assertRaises(ValueError):
            parse_land_notice(TEXT, "invalid")
