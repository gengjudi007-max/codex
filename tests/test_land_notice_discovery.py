import hashlib
import tempfile
import unittest
from pathlib import Path

from codex.services.durable_newsroom_queue import DurableNewsroomQueue
from codex.services.land_discovery import GUANGZHOU_INDEX, discover_guangzhou, parse_guangzhou_index

ARTICLE = GUANGZHOU_INDEX + "content/post_123.html"
HTML = f"""<html><body><a href="content/post_123.html">测试挂牌公告</a>
<a href="{ARTICLE}">重复</a>
<a href="https://evil.test/ywpd/tdgl/tdjysc/crgg/content/post_123.html">外站</a>
<a href="content/post_456.html?x=1">查询参数</a>
<a href="https://ghzyj.gz.gov.cn:443/ywpd/tdgl/tdjysc/crgg/content/post_456.html">端口</a>
<a href="https://ghzyj.gz.gov.cn/other/content/post_456.html">其他栏目</a>
<a href="index_2.html">下一页</a></body></html>"""
NOTICE = """城市：广州
宗地编号：TEST-GZ
公告日期：2026-12-01
公告类型：挂牌
公建配套：代建回购"""


class Connector:
    def __init__(self):
        self.calls = []

    def fetch(self, url, *, authorized=False):
        assert authorized
        self.calls.append(url)
        if url == ARTICLE:
            text, mime = NOTICE, "text/plain"
        else:
            text, mime = HTML, "text/html"
        body = text.encode()
        return {"url": url, "source": url, "text": text, "date": "",
                "raw_sha256": hashlib.sha256(body).hexdigest(), "raw_body": body,
                "retrieved_at": "2026-12-19T00:00:00Z", "mime_type": mime}


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.queue = DurableNewsroomQueue(str(Path(tmp.name) / "test.db"))
        self.connector = Connector()

    def test_only_canonical_article(self):
        self.assertEqual([r["url"] for r in parse_guangzhou_index(HTML, GUANGZHOU_INDEX)], [ARTICLE])
        with self.assertRaises(PermissionError):
            parse_guangzhou_index(HTML, "https://evil.test")

    def test_bounded_discovery_and_explicit_detail_fetch(self):
        first = discover_guangzhou(self.queue, "land", authorized=True, pages=2,
                                   connector=self.connector)
        self.assertEqual(len(first["candidates"]), 1)
        self.assertEqual(len(first["index_snapshots"]), 2)
        self.assertNotIn(ARTICLE, self.connector.calls)
        self.assertEqual(first["deferred_details"], 1)
        self.assertFalse(first["publication_authorized"])
        second = discover_guangzhou(self.queue, "land", authorized=True, pages=1,
                                    fetch_details=True, connector=self.connector)
        self.assertEqual(second["details"]["candidates"][0]["parcel_id"], "TEST-GZ")
        self.assertEqual(second["deferred_details"], 0)
        third = discover_guangzhou(self.queue, "land", authorized=True, pages=1,
                                   fetch_details=True, connector=self.connector)
        self.assertEqual(third["details"]["candidates"], [])

    def test_reject_unauthorized_and_invalid_budget(self):
        with self.assertRaises(PermissionError):
            discover_guangzhou(self.queue, "land", connector=self.connector)
        for kwargs in ({"pages": 6}, {"max_details": 25}, {"pages": True}):
            with self.assertRaises(ValueError):
                discover_guangzhou(self.queue, "land", authorized=True,
                                   connector=self.connector, **kwargs)
        self.assertEqual(self.connector.calls, [])

    def test_index_explicit_charset_is_preserved(self):
        class GBConnector(Connector):
            def fetch(self, url, *, authorized=False):
                doc = super().fetch(url, authorized=authorized)
                body = ('<meta charset="gb18030">' + HTML).encode("gb18030")
                doc.update(raw_body=body, raw_sha256=hashlib.sha256(body).hexdigest())
                return doc
        result = discover_guangzhou(self.queue, "land", authorized=True, pages=1,
                                    connector=GBConnector())
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["candidates"][0]["title"], "测试挂牌公告")

    def test_offset_does_not_claim_prior_candidates_processed(self):
        result = discover_guangzhou(self.queue, "land", authorized=True, pages=1,
                                    fetch_details=True, detail_offset=1,
                                    connector=self.connector)
        self.assertEqual(result["skipped_before"], 1)
        self.assertEqual(result["deferred_details"], 1)
        self.assertIsNone(result["next_detail_offset"])
        self.assertEqual(result["status"], "partial")
        self.assertNotIn(ARTICLE, self.connector.calls)

    def test_xian_index_canonical_paths(self):
        from codex.services.land_discovery import XIAN_INDEX, parse_xian_index
        article = "https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2109948537043255298.html"
        html = f'<a href="{article}">住宅挂牌</a><a href="2109948537043255298.html">重复</a>'
        html += '<a href="https://evil.test/ywpd/tdcrgg/zpgcrgg/2109948537043255298.html">外站</a>'
        html += '<a href="2109948537043255298.html?x=1">参数</a><a href="2.html">分页</a>'
        self.assertEqual(parse_xian_index(html, XIAN_INDEX), [
            {"city": "西安", "url": article, "title": "住宅挂牌", "index_url": XIAN_INDEX}])
        with self.assertRaises(PermissionError):
            parse_xian_index(html, GUANGZHOU_INDEX)


    def test_xian_bounded_gateway_discovery(self):
        from codex.services.land_discovery import XIAN_INDEX, discover_xian
        article = "https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2109948537043255298.html"

        class XianConnector(Connector):
            def fetch(self, url, *, authorized=False):
                assert authorized
                self.calls.append(url)
                if url == XIAN_INDEX:
                    text, mime = '<a href="2109948537043255298.html">住宅挂牌</a>', "text/html"
                elif url == article:
                    text, mime = NOTICE.replace("广州", "西安").replace("TEST-GZ", "TEST-XA"), "text/plain"
                else:
                    raise AssertionError("Unexpected URL")
                body = text.encode()
                return {"url": url, "source": url, "text": text, "date": "",
                        "raw_sha256": hashlib.sha256(body).hexdigest(), "raw_body": body,
                        "retrieved_at": "2026-12-24T00:00:00Z", "mime_type": mime}

        connector = XianConnector()
        with self.assertRaises(PermissionError):
            discover_xian(self.queue, "land", connector=connector)
        with self.assertRaises(ValueError):
            discover_xian(self.queue, "land", authorized=True, max_details=25, connector=connector)
        self.assertEqual(connector.calls, [])
        first = discover_xian(self.queue, "land", authorized=True, connector=connector)
        self.assertEqual(first["failures"], [])
        self.assertEqual(connector.calls, [XIAN_INDEX])
        self.assertEqual(first["coverage"], "configured_xian_index_page_only")
        self.assertEqual(first["candidates"][0]["url"], article)
        self.assertEqual(first["candidates"][0]["index_raw_sha256"],
                         first["index_snapshots"][0]["raw_sha256"])
        self.assertEqual(first["deferred_details"], 1)
        second = discover_xian(self.queue, "land", authorized=True,
                               fetch_details=True, connector=connector)
        self.assertEqual(connector.calls, [XIAN_INDEX, XIAN_INDEX, article])
        self.assertEqual(second["details"]["candidates"][0]["parcel_id"], "TEST-XA")
        self.assertFalse(second["publication_authorized"])


    def test_cli_xian_dispatch_and_guangzhou_default(self):
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from unittest.mock import patch
        from codex.cli import main

        base = ["codex", "land-discover", "--project", "land",
                "--authorize-research"]
        with patch("codex.services.durable_newsroom_queue.DurableNewsroomQueue") as queue, \
                patch("codex.services.land_discovery.discover_xian", return_value={}) as xa, \
                patch("codex.services.land_discovery.discover_guangzhou", return_value={}) as gz, \
                redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            with patch("sys.argv", base + ["--city", "xian", "--fetch-details",
                                           "--max-details", "3", "--detail-offset", "2"]):
                main()
            xa.assert_called_once_with(queue.return_value, "land", authorized=True,
                                       fetch_details=True, max_details=3, detail_offset=2)
            gz.assert_not_called()
            with patch("sys.argv", base):
                main()
            gz.assert_called_once_with(queue.return_value, "land", pages=2,
                                       authorized=True, fetch_details=False,
                                       max_details=24, detail_offset=0)
            with patch("sys.argv", base + ["--city", "xian", "--pages", "2"]):
                with self.assertRaises(SystemExit):
                    main()
            self.assertEqual(xa.call_count, 1)
            self.assertEqual(queue.call_count, 2)

    def test_duplicate_anchor_attributes_are_not_discovered(self):
        html = ('<a href="content/post_456.html" HREF="content/post_123.html">ambiguous</a>'
                '<a href="content/post_456.html" title="one" TITLE="two">ambiguous</a>'
                '<a href="content/post_123.html">valid</a>')
        self.assertEqual([r["url"] for r in parse_guangzhou_index(html, GUANGZHOU_INDEX)], [ARTICLE])

    def test_xian_termination_notice_discovery_preserves_distinct_urls(self):
        from codex.services.land_discovery import XIAN_INDEX, parse_xian_index
        html = (
            '<a href="2096957402174242818.html">挂牌公告</a>'
            '<a href="2099714649207402497.html">终止公告</a>'
            '<a href="2099714649207402497.html">重复终止公告</a>'
        )
        rows = parse_xian_index(html, XIAN_INDEX)
        self.assertEqual([row["title"] for row in rows], ["挂牌公告", "终止公告"])
        self.assertEqual([row["url"] for row in rows], [
            "https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2096957402174242818.html",
            "https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2099714649207402497.html",
        ])
        self.assertTrue(all(row["index_url"] == XIAN_INDEX for row in rows))

    def test_self_closing_anchor_does_not_authorize_discovery(self):
        html = ('<a href="content/post_456.html" title="malformed"/>'
                '<a href="content/post_123.html">valid<br/>notice</a>')
        rows = parse_guangzhou_index(html, GUANGZHOU_INDEX)
        self.assertEqual([row["url"] for row in rows], [ARTICLE])
        self.assertEqual(rows[0]["title"], "validnotice")

    def test_xian_mixed_use_notice_is_discovered_without_residential_title(self):
        from codex.services.land_discovery import XIAN_INDEX, parse_xian_index
        # Synthetic index anchor based on the official 2026-10-28 notice.
        html = '<a href="2115058672871788545.html">西安市国有建设用地使用权网上挂牌出让公告（西土出告字〔2026〕22号）</a>'
        rows = parse_xian_index(html, XIAN_INDEX)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["url"], "https://zygh.xa.gov.cn/ywpd/tdcrgg/zpgcrgg/2115058672871788545.html")
        self.assertEqual(rows[0]["city"], "西安")
        self.assertEqual(rows[0]["index_url"], XIAN_INDEX)

    def test_xian_distinct_termination_notices_with_identical_titles(self):
        from codex.services.land_discovery import XIAN_INDEX, parse_xian_index
        # The official index lists multiple distinct termination notices with
        # identical titles. Deduplicate by canonical URL, never by title.
        html = ('<a href="2099714649207402497.html">终止公告</a>'
                '<a href="2099714649207402498.html">终止公告</a>'
                '<a href="2099714649207402497.html">终止公告</a>')
        rows = parse_xian_index(html, XIAN_INDEX)
        self.assertEqual(len(rows), 2)
        self.assertEqual([row["title"] for row in rows], ["终止公告", "终止公告"])
        self.assertNotEqual(rows[0]["url"], rows[1]["url"])

    def test_nested_anchors_do_not_authorize_discovery(self):
        html = ('<a href="content/post_456.html">outer'
                '<a href="content/post_789.html">inner</a></a>'
                '<a href="content/post_123.html">valid</a>')
        self.assertEqual([r["url"] for r in parse_guangzhou_index(html, GUANGZHOU_INDEX)], [ARTICLE])
