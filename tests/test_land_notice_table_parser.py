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


    def test_maps_explicit_public_facility_and_sales_aliases(self):
        html = (
            "<table><tr><th>宗地编号</th><th>公建配套建设要求</th>"
            "<th>住宅销售方式</th></tr>"
            "<tr><td>沪-2026-01</td><td>建设后无偿移交</td><td>现房销售</td></tr>"
            "</table>"
        ).encode("utf-8")
        digest = hashlib.sha256(html).hexdigest()
        result = parse_archived_land_notice_tables(
            html, expected_sha256=digest,
            source_url="https://biz.ghzyj.sh.gov.cn/notice.html",
            city="上海", notice_date="2026-12-28", event_type="挂牌",
        )
        parcel = result["parcels"][0]
        self.assertEqual(parcel["notice"]["parcel_id"], "沪-2026-01")
        self.assertEqual(parcel["notice"]["fields"]["public_facilities"], "建设后无偿移交")
        self.assertEqual(parcel["notice"]["fields"]["sales_conditions"], "现房销售")
        self.assertEqual(parcel["row_evidence"]["公建配套建设要求"], "建设后无偿移交")
        self.assertFalse(parcel["publication_authorized"])


    def test_duplicate_sales_condition_aliases_are_ambiguous(self):
        html = (
            "<table><tr><th>宗地编号</th><th>住房销售条件</th>"
            "<th>住宅销售方式</th></tr>"
            "<tr><td>沪-2026-02</td><td>现房销售</td><td>预售</td></tr></table>"
        ).encode("utf-8")
        digest = hashlib.sha256(html).hexdigest()
        result = parse_archived_land_notice_tables(
            html, expected_sha256=digest,
            source_url="https://biz.ghzyj.sh.gov.cn/notice.html",
            city="上海", notice_date="2026-12-29", event_type="条件变更",
        )
        parcel = result["parcels"][0]
        self.assertIn("ambiguous_header:sales_conditions", parcel["issues"])
        self.assertEqual(parcel["status"], "review_required")
        self.assertFalse(parcel["publication_authorized"])


    def test_canonical_and_alias_sales_headers_are_ambiguous(self):
        html = (
            "<table><tr><th>宗地编号</th><th>商品住房销售条件</th>"
            "<th>住宅销售方式</th></tr>"
            "<tr><td>沪-2026-03</td><td>现房销售</td><td>预售</td></tr></table>"
        ).encode("utf-8")
        digest = hashlib.sha256(html).hexdigest()
        result = parse_archived_land_notice_tables(
            html, expected_sha256=digest,
            source_url="https://biz.ghzyj.sh.gov.cn/notice.html",
            city="上海", notice_date="2026-12-29", event_type="条件变更",
        )
        parcel = result["parcels"][0]
        self.assertIn("ambiguous_header:sales_conditions", parcel["issues"])
        self.assertEqual(parcel["status"], "review_required")
        self.assertFalse(parcel["publication_authorized"])



if __name__ == "__main__":
    unittest.main()
