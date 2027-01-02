import hashlib
import unittest

from codex.services.land_notice_table_parser import parse_archived_land_notice_tables


class LandNoticeTableParserTests(unittest.TestCase):
    def test_maps_facilities_and_housing_sales_conditions_per_parcel(self):
        html = (
            "<table><tr><th rowspan='2'>宗地编号</th><th colspan='2'>出让要求</th>"
            "<th rowspan='2'>挂牌起始价（万元）</th></tr>"
            "<tr><th>配建设施</th><th>商品住房销售条件</th></tr>"
            "<tr><td>京-001</td><td>代建并回购</td><td>现房销售</td><td>120000</td></tr>"
            "<tr><td>京-002</td><td>无偿移交</td><td>现房销售</td><td>98000</td></tr>"
            "</table>"
        ).encode("utf-8")
        digest = hashlib.sha256(html).hexdigest()
        result = parse_archived_land_notice_tables(
            html, expected_sha256=digest,
            source_url="https://ghzrzyw.beijing.gov.cn/notice.html",
            city="北京", notice_date="2026-12-20", event_type="条件变更",
        )
        self.assertEqual(result["table_count"], 1)
        self.assertEqual(len(result["parcels"]), 2)
        first, second = result["parcels"]
        self.assertEqual(first["notice"]["parcel_id"], "京-001")
        self.assertEqual(first["notice"]["fields"]["public_facilities"], "代建并回购")
        self.assertEqual(first["notice"]["fields"]["sales_conditions"], "现房销售")
        self.assertEqual(first["notice"]["fields"]["starting_price"], "120000万元")
        self.assertEqual(second["notice"]["fields"]["public_facilities"], "无偿移交")
        self.assertEqual(first["raw_sha256"], digest)
        self.assertEqual(first["row_evidence"]["配建设施"], "代建并回购")
        self.assertEqual(first["status"], "review_required")
        self.assertFalse(result["publication_authorized"])

    def test_missing_metadata_or_parcel_identity_stays_in_review(self):
        html = (
            "<table><tr><th>配套设施</th><th>销售条件</th></tr>"
            "<tr><td>回购</td><td>现房销售</td></tr></table>"
        ).encode()
        digest = hashlib.sha256(html).hexdigest()
        result = parse_archived_land_notice_tables(
            html, expected_sha256=digest,
            source_url="https://zygh.xa.gov.cn/notice.html",
        )
        item = result["parcels"][0]
        self.assertIn("missing:city", item["issues"])
        self.assertIn("missing:parcel_id", item["issues"])
        self.assertIn("missing:notice_date", item["issues"])
        self.assertEqual(item["notice"]["fields"]["public_facilities"], "回购")
        self.assertEqual(item["notice"]["fields"]["sales_conditions"], "现房销售")

    def test_duplicate_semantic_headers_are_ambiguous(self):
        html = (
            "<table><tr><th>宗地编号</th><th>公建配套</th><th>配建设施</th></tr>"
            "<tr><td>A-1</td><td>回购</td><td>代建</td></tr></table>"
        ).encode()
        digest = hashlib.sha256(html).hexdigest()
        result = parse_archived_land_notice_tables(
            html, expected_sha256=digest,
            source_url="https://ghzrzyw.beijing.gov.cn/notice.html",
            city="北京", notice_date="2026-12-20", event_type="挂牌",
        )
        self.assertIn("ambiguous_header:public_facilities", result["parcels"][0]["issues"])
        self.assertEqual(result["parcels"][0]["status"], "review_required")

    def test_fingerprint_and_source_validation_are_preserved(self):
        body = "<table><tr><th>宗地编号</th></tr><tr><td>A-1</td></tr></table>".encode("utf-8")
        digest = hashlib.sha256(body).hexdigest()
        args = dict(expected_sha256=digest,
                    source_url="https://ghzrzyw.beijing.gov.cn/notice.html")
        with self.assertRaises(ValueError):
            parse_archived_land_notice_tables(body + b"x", **args)
        with self.assertRaises(PermissionError):
            parse_archived_land_notice_tables(
                body, expected_sha256=digest, source_url="https://example.org/notice.html"
            )

    def test_explicit_land_use_headers_preserve_use_and_alias_conflicts(self):
        html = (
            "<table><tr><th>宗地编号</th><th>土地用途</th><th>用地性质</th></tr>"
            "<tr><td>A-3</td><td>一类工业用地（M1）</td><td>一类工业用地（M1）</td></tr>"
            "</table>"
        ).encode("utf-8")
        digest = hashlib.sha256(html).hexdigest()
        result = parse_archived_land_notice_tables(
            html, expected_sha256=digest,
            source_url="https://ghzyj.gz.gov.cn/notice.html",
            city="广州", notice_date="2026-12-20", event_type="挂牌",
        )
        item = result["parcels"][0]
        self.assertEqual(item["notice"]["fields"]["land_use"], "一类工业用地（M1）")
        self.assertEqual(item["row_evidence"]["土地用途"], "一类工业用地（M1）")
        self.assertIn("ambiguous_header:land_use", item["issues"])
        self.assertEqual(item["status"], "review_required")
        self.assertFalse(item["publication_authorized"])

    def test_conflicting_land_use_aliases_are_removed_and_reviewed(self):
        html = (
            "<table><tr><th>宗地编号</th><th>土地用途</th><th>用地性质</th></tr>"
            "<tr><td>A-4</td><td>一类工业用地（M1）</td><td>二类居住用地（R2）</td></tr>"
            "</table>"
        ).encode("utf-8")
        digest = hashlib.sha256(html).hexdigest()
        result = parse_archived_land_notice_tables(
            html, expected_sha256=digest,
            source_url="https://ghzyj.gz.gov.cn/notice.html",
            city="广州", notice_date="2026-12-20", event_type="挂牌",
        )
        item = result["parcels"][0]
        self.assertNotIn("land_use", item["notice"]["fields"])
        self.assertIn("conflicting:land_use", item["issues"])
        self.assertEqual(item["status"], "review_required")


    def test_land_property_alias_is_normalized_with_original_row_evidence(self):
        html = (
            "<table><tr><th>宗地编号</th><th>土地性质</th></tr>"
            "<tr><td>A-5</td><td>二类居住用地（R2）</td></tr></table>"
        ).encode("utf-8")
        digest = hashlib.sha256(html).hexdigest()
        result = parse_archived_land_notice_tables(
            html, expected_sha256=digest,
            source_url="https://ghzyj.gz.gov.cn/notice.html",
            city="广州", notice_date="2026-12-20", event_type="挂牌",
        )
        item = result["parcels"][0]
        self.assertEqual(item["notice"]["fields"]["land_use"], "二类居住用地（R2）")
        self.assertEqual(item["row_evidence"]["土地性质"], "二类居住用地（R2）")
        self.assertEqual(item["status"], "review_required")
        self.assertFalse(item["publication_authorized"])

if __name__ == "__main__":
    unittest.main()
