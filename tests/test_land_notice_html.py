import unittest

from codex.services.land_notice_html import extract_html_tables


class LandNoticeHTMLTests(unittest.TestCase):
    def test_grouped_headers_and_cell_evidence(self):
        html = """<table><tr><th rowspan="2">地籍编号</th>
        <th colspan="2">规划条件</th></tr>
        <tr><th>容积率</th><th>配建设施</th></tr>
        <tr><td>A-1</td><td>1.2&lt;R</td><td>无偿<br>移交</td></tr>
        <tr><td>A-2</td><td>2</td><td>回购</td></tr></table>"""
        result = extract_html_tables(html)[0]
        self.assertEqual(result["rows"][0]["容积率"], "1.2<R")
        self.assertEqual(result["rows"][0]["配建设施"], "无偿 移交")
        self.assertEqual(result["rows"][1]["地籍编号"], "A-2")
        self.assertEqual(result["headers"][0][1], ("规划条件", 1, 2))
        self.assertEqual(result["status"], "review_required")
        self.assertFalse(result["publication_authorized"])

    def test_reject_ambiguous_or_malformed(self):
        for html in (
            "<table><tr><td>A</td></tr></table>",
            "<table><tr><th>A</th></tr><tr><td colspan='2'>B</td></tr></table>",
            "<table><tr><th rowspan='0'>A</th></tr><tr><td>B</td></tr></table>",
            "<table><tr><th>A</th></tr><tr><td>B</td></tr>",
            "<table><tr><th>A</th></tr><tr><td><table></table></td></tr></table>",
            "<table><tr><th>A</th></tr><tr><td><script>x</script></td></tr></table>",
        ):
            with self.subTest(html=html), self.assertRaises(ValueError):
                extract_html_tables(html)


    def test_archived_bytes_binding(self):
        import hashlib
        from codex.services.land_notice_html import extract_archived_html_tables

        body = "<table><tr><th>配建设施</th></tr><tr><td>回购</td></tr></table>".encode("gb18030")
        digest = hashlib.sha256(body).hexdigest()
        url = "https://zygh.xa.gov.cn/notice.html"
        args = dict(expected_sha256=digest, source_url=url,
                    content_type="text/html; charset=gb18030")
        record = extract_archived_html_tables(body, **args)[0]
        self.assertEqual(record["raw_sha256"], digest)
        self.assertEqual(record["source_url"], url)
        self.assertEqual(record["table_index"], 0)
        self.assertEqual(record["rows"][0]["配建设施"], "回购")
        self.assertEqual(record["evidence_kind"], "decoded_html_table")
        self.assertFalse(record["publication_authorized"])
        with self.assertRaises(ValueError):
            extract_archived_html_tables(body + b" ", **args)
        with self.assertRaises(PermissionError):
            extract_archived_html_tables(body, **dict(args, source_url="https://example.com/"))
        with self.assertRaises(ValueError):
            extract_archived_html_tables(body, **dict(args, content_type="application/pdf"))

    def test_duplicate_span_attributes_fail_closed(self):
        for attr in ("rowspan", "colspan"):
            for values in (("1", "2"), ("2", "1"), ("1", "1")):
                html = (f"<table><tr><th {attr}='{values[0]}' "
                        f"{attr.upper()}='{values[1]}'>A</th></tr>"
                        "<tr><td>B</td></tr></table>")
                with self.subTest(attr=attr, values=values), self.assertRaisesRegex(
                    ValueError, "Duplicate span attribute"
                ):
                    extract_html_tables(html)

    def test_self_closing_structure_rejected_but_void_break_allowed(self):
        for fragment in ("<table/>", "<tr/>", "<th/>", "<td/>",
                         "<thead/>", "<tbody/>", "<tfoot/>"):
            with self.subTest(fragment=fragment), self.assertRaisesRegex(
                ValueError, "Self-closing table structure"
            ):
                extract_html_tables("<table>" + fragment + "</table>")
        result = extract_html_tables(
            "<table><tr><th>A</th></tr><tr><td>B<br/>C</td></tr></table>"
        )
        self.assertEqual(result[0]["rows"][0]["A"], "B C")

    def test_explicit_hidden_table_content_rejected(self):
        for fragment in (
            "<table hidden><tr><th>A</th></tr><tr><td>B</td></tr></table>",
            "<table><tr hidden><th>A</th></tr><tr><td>B</td></tr></table>",
            "<table><tr><th>A</th></tr><tr><td aria-hidden='TRUE'>B</td></tr></table>",
            "<table><tr><th>A</th></tr><tr><td><span hidden>B</span>C</td></tr></table>",
        ):
            with self.subTest(fragment=fragment), self.assertRaisesRegex(ValueError, "Hidden table content"):
                extract_html_tables(fragment)
        result = extract_html_tables("<table><tr><th>A</th></tr><tr><td aria-hidden='false'>B</td></tr></table>")
        self.assertEqual(result[0]["rows"][0]["A"], "B")

    def test_duplicate_visibility_attributes_rejected(self):
        for attrs in ("aria-hidden='false' ARIA-HIDDEN='true'",
                      "aria-hidden='false' aria-hidden='false'",
                      "hidden hidden", "style='color:red' STYLE='display:none'"):
            for tag in ("table", "td", "span"):
                html = ("<table><tr><th>A</th></tr><tr><td>"
                        "<span>B</span></td></tr></table>")
                html = html.replace("<" + tag + ">", "<" + tag + " " + attrs + ">")
                with self.subTest(attrs=attrs, tag=tag), self.assertRaisesRegex(
                    ValueError, "Duplicate visibility attribute"
                ):
                    extract_html_tables(html)

    def test_inline_css_requires_review(self):
        for style in ("display:none", "visibility:hidden", "opacity:0",
                      "color:red", "display: n&#111;ne"):
            for tag in ("table", "tr", "td", "span"):
                html = ("<table><tr><th>A</th></tr><tr><td>"
                        "<span>B</span></td></tr></table>")
                html = html.replace("<" + tag + ">", "<" + tag + " style='" + style + "'>")
                with self.subTest(style=style, tag=tag), self.assertRaisesRegex(
                    ValueError, "Inline style in table requires review"
                ):
                    extract_html_tables(html)
        result = extract_html_tables(
            "<table style=' '><tr><th>A</th></tr><tr><td>B</td></tr></table>"
        )
        self.assertEqual(result[0]["rows"][0]["A"], "B")

    def test_inert_content_inside_table_requires_review(self):
        for tag in ("template", "noscript"):
            html = (f"<table><tr><th>A</th></tr><tr><td>"
                    f"<{tag}>hidden</{tag}>B</td></tr></table>")
            with self.subTest(tag=tag), self.assertRaisesRegex(
                ValueError, "Active content in table"
            ):
                extract_html_tables(html)

    def test_document_visibility_requires_review(self):
        table = "<table><tr><th>A</th></tr><tr><td>B</td></tr></table>"
        for opening, closing in (
            ("<div hidden>", "</div>"),
            ("<section aria-hidden='true'>", "</section>"),
            ("<div style='display:none'>", "</div>"),
            ("<template>", "</template>"),
            ("<noscript>", "</noscript>"),
        ):
            with self.subTest(opening=opening), self.assertRaises(ValueError):
                extract_html_tables(opening + table + closing)
        self.assertEqual(extract_html_tables("<div>" + table + "</div>")[0]["rows"][0]["A"], "B")
        # Conservative document-wide policy also rejects unrelated hidden siblings.
        with self.assertRaises(ValueError):
            extract_html_tables("<div hidden>navigation</div>" + table)
