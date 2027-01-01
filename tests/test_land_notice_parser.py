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

    def test_chinese_date_and_aliases(self):
        result = parse_land_notice(TEXT.replace("2026-12-01", "2026年12月1日")
                                   .replace("销售条件", "商品住房销售条件")
                                   + "\n宗地面积：1000平方米", "a" * 64)
        self.assertEqual(result["status"], "candidate")
        self.assertEqual(result["notice"]["notice_date"], "2026-12-01")
        self.assertEqual(result["quotes"]["notice_date"], "公告日期：2026年12月1日")
        self.assertEqual(result["notice"]["fields"]["land_area"], "1000平方米")
        self.assertEqual(result["notice"]["fields"]["sales_conditions"], "现房销售")

    def test_invalid_chinese_date(self):
        result = parse_land_notice(TEXT.replace("2026-12-01", "2026年2月30日"), "a" * 64)
        self.assertIn("invalid:notice_date", result["issues"])

    def test_xian_explicit_labels_and_price_unit(self):
        result = parse_land_notice(TEXT.replace("宗地编号", "地籍编号")
                                   .replace("起始总价：22亿元", "挂牌起始价（万元）：220000")
                                   + "\n出让面积：1000平方米", "a" * 64)
        self.assertEqual(result["status"], "candidate")
        self.assertEqual(result["notice"]["parcel_id"], "TEST-001")
        self.assertEqual(result["notice"]["fields"]["starting_price"], "220000万元")
        self.assertEqual(result["quotes"]["starting_price"], "挂牌起始价（万元）：220000")
        self.assertEqual(result["notice"]["fields"]["land_area"], "1000平方米")


    def test_independent_parcel_blocks(self):
        from codex.services.land_notice_parser import parse_labelled_parcel_blocks
        second = TEXT.replace("TEST-001", "TEST-002").replace("代建及回购", "无偿移交")
        result = parse_labelled_parcel_blocks(TEXT + "\n\n" + second, "a" * 64)
        self.assertEqual(result["status"], "candidate")
        self.assertEqual([p["notice"]["fields"]["public_facilities"] for p in result["parcels"]],
                         ["代建及回购", "无偿移交"])
        self.assertFalse(result["publication_authorized"])

    def test_duplicate_and_incomplete_blocks_require_review(self):
        from codex.services.land_notice_parser import parse_labelled_parcel_blocks
        result = parse_labelled_parcel_blocks(TEXT + "\n\n" + TEXT, "a" * 64)
        self.assertEqual(result["status"], "review_required")
        self.assertTrue(all("duplicate:parcel_id" in p["issues"] for p in result["parcels"]))
        result = parse_labelled_parcel_blocks(TEXT + "\n\n宗地编号：TEST-002", "a" * 64)
        self.assertIn("missing:notice_date", result["parcels"][1]["issues"])
        self.assertEqual(result["status"], "review_required")


    def test_grouped_table_header_spans(self):
        from codex.services.land_notice_parser import parse_grouped_table_rows
        headers = [[("地籍编号", 2, 1), ("规划条件", 1, 2),
                    ("挂牌起始价（万元）", 2, 1)],
                   [("容积率", 1, 1), ("配建设施", 1, 1)]]
        rows = [["TEST-1", "2.0", "无偿移交", "100"],
                ["TEST-2", "3.0", "代建回购", "200"]]
        result = parse_grouped_table_rows(headers, rows)
        self.assertEqual(result[0]["配建设施"], "无偿移交")
        self.assertEqual(result[1]["地籍编号"], "TEST-2")
        self.assertEqual(result[1]["挂牌起始价（万元）"], "200")
        with self.assertRaises(ValueError):
            parse_grouped_table_rows(headers, [rows[0][:-1]])

    def test_grouped_table_rejects_ambiguous_headers(self):
        from codex.services.land_notice_parser import parse_grouped_table_rows
        for headers in [
            [[("重复", 1, 2)]],
            [[("编号", 3, 1)]],
            [[("编号", 2, 1), ("条件", 1, 2)], [("容积率", 1, 1)]],
        ]:
            with self.assertRaises(ValueError):
                parse_grouped_table_rows(headers, [])

    def test_official_table_field_aliases_preserve_exact_quotes(self):
        text = TEXT.replace("公建配套：代建及回购", "配建设施：社区服务中心无偿移交")
        text = text.replace("销售条件：现房销售", "商品住房销售条件：现房销售")
        result = parse_land_notice(text, "b" * 64)
        self.assertEqual(result["status"], "candidate")
        self.assertEqual(result["notice"]["fields"]["public_facilities"], "社区服务中心无偿移交")
        self.assertEqual(result["quotes"]["public_facilities"], "配建设施：社区服务中心无偿移交")
        self.assertEqual(result["notice"]["fields"]["sales_conditions"], "现房销售")
        self.assertEqual(result["quotes"]["sales_conditions"], "商品住房销售条件：现房销售")

    def test_conflicting_facility_aliases_require_review(self):
        text = TEXT + "\\n配建设施：社区服务中心无偿移交"
        result = parse_land_notice(text, "c" * 64)
        self.assertEqual(result["status"], "review_required")
        self.assertIn("conflicting:public_facilities", result["issues"])
        self.assertNotIn("public_facilities", result["notice"]["fields"])
