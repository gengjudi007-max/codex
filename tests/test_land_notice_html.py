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
