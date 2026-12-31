import hashlib
import unittest

from codex.services.exchange_disclosure_connector import normalize_exchange_disclosures


def record(body=b"original PDF bytes", **overrides):
    item = {
        "issuer": "示例股份有限公司",
        "issuer_code": "600000",
        "announcement_id": "2026-001",
        "title": "关于重大事项的公告",
        "published_at": "2026-12-28",
        "source_url": "https://www.sse.com.cn/disclosure/listedinfo/announcement/",
        "raw_document": body,
    }
    item.update(overrides)
    return item


class ExchangeDisclosureNormalizerTests(unittest.TestCase):
    def test_preserves_original_fingerprint_and_source_metadata(self):
        result = normalize_exchange_disclosures([record()], exchange="sse")
        item = result["items"][0]
        self.assertEqual(item["original_sha256"], hashlib.sha256(b"original PDF bytes").hexdigest())
        self.assertEqual(item["issuer_code"], "600000")
        self.assertEqual(item["published_at"], "2026-12-28")
        self.assertTrue(item["review_required"])
        self.assertFalse(result["publication_authorized"])
        self.assertFalse(result["network_accessed"])

    def test_detects_duplicate_unchanged_and_revised_documents(self):
        first = record()
        key = "sse:600000:2026-001"
        same = normalize_exchange_disclosures(
            [first], exchange="sse",
            previous_fingerprints={key: hashlib.sha256(b"original PDF bytes").hexdigest()},
        )
        changed = normalize_exchange_disclosures(
            [record(b"revised PDF bytes")], exchange="sse",
            previous_fingerprints={key: hashlib.sha256(b"original PDF bytes").hexdigest()},
        )
        duplicate = normalize_exchange_disclosures([first, first], exchange="sse")
        self.assertEqual(same["items"][0]["change_status"], "unchanged")
        self.assertEqual(changed["items"][0]["change_status"], "revised")
        self.assertEqual(duplicate["reviews"][0]["issues"], ["duplicate:batch_key"])

    def test_rejects_untrusted_hosts_and_url_credentials(self):
        for url in (
            "https://www.sse.com.cn.evil.example/notice",
            "https://user:pass@www.sse.com.cn/notice",
            "http://www.sse.com.cn/notice",
            "https://127.0.0.1/notice",
        ):
            result = normalize_exchange_disclosures([record(source_url=url)], exchange="sse")
            self.assertEqual(result["items"], [])
            self.assertIn("unapproved:source_url", result["reviews"][0]["issues"])

    def test_malformed_metadata_and_oversized_documents_require_review(self):
        result = normalize_exchange_disclosures(
            [record(published_at="2026/12/28"), record(published_at="2026-02-30"),
             record(b"x" * (20 * 1024 * 1024 + 1))],
            exchange="sse",
        )
        self.assertEqual(len(result["reviews"]), 3)
        self.assertEqual(result["items"], [])

    def test_rejects_unknown_exchange_and_oversized_batch(self):
        with self.assertRaises(ValueError):
            normalize_exchange_disclosures([], exchange="unknown")
        with self.assertRaises(ValueError):
            normalize_exchange_disclosures([{}] * 1001, exchange="sse")

    def test_rejects_invalid_or_cross_exchange_fingerprint_history(self):
        valid_digest = hashlib.sha256(b"prior bytes").hexdigest()
        invalid_indexes = (
            [],
            {"sse:600000:2026-001": "not-a-sha256"},
            {"szse:000001:2026-001": valid_digest},
            {"bad key": valid_digest},
        )
        for history in invalid_indexes:
            with self.subTest(history=history):
                with self.assertRaises(ValueError):
                    normalize_exchange_disclosures([], exchange="sse", previous_fingerprints=history)


if __name__ == "__main__":
    unittest.main()
