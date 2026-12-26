import unittest

from codex.services.official_document_connector import decode_official_text


class EncodingTests(unittest.TestCase):
    def test_headerless_utf8_and_gb18030(self):
        value = "土地出让公告"
        for encoding in ("utf-8", "gb18030"):
            self.assertEqual(decode_official_text(value.encode(encoding), "text/html"), value)

    def test_explicit_header_and_meta(self):
        value = "公建配套：代建回购"
        self.assertEqual(decode_official_text(value.encode("gbk"), "text/plain; charset=gbk"), value)
        html = '<meta charset="gb18030">' + value
        self.assertEqual(decode_official_text(html.encode("gb18030"), "text/html"), html)

    def test_reject_unsupported_or_corrupt_encoding(self):
        with self.assertRaises(ValueError):
            decode_official_text(b"abc", "text/plain; charset=unknown")
        with self.assertRaises(UnicodeDecodeError):
            decode_official_text(b"\xff", "text/plain; charset=utf-8")
