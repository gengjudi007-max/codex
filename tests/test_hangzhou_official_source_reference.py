import unittest

from codex.services.land_source_registry import load_land_source_registry


HANGZHOU_NOTICE_URL = (
    "https://www.zjzrzyjy.com/landView/public-message/news-detail"
    "?detailId=2133449512147091456&type=true"
)


class HangzhouOfficialSourceReferenceTests(unittest.TestCase):
    def test_official_hangzhou_notice_is_reference_only(self):
        registry = load_land_source_registry()
        hangzhou = next(city for city in registry["cities"] if city["city"] == "杭州")
        source = next(item for item in hangzhou["sources"] if item["url"] == HANGZHOU_NOTICE_URL)

        self.assertEqual(source["host"], "www.zjzrzyjy.com")
        self.assertEqual(source["kind"], "notice_reference")
        self.assertIsNone(source["adapter"])
        self.assertFalse(source["automated_discovery"])
        self.assertFalse(source["live_verified"])
        self.assertFalse(registry["live_connectivity_verified"])


if __name__ == "__main__":
    unittest.main()
