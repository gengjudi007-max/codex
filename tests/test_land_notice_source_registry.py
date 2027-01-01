import unittest

from codex.services.land_source_registry import load_land_source_registry


class BeijingNoticeRegistryTests(unittest.TestCase):
    def test_new_changping_residential_notice_is_reference_only(self):
        registry = load_land_source_registry()
        beijing = next(city for city in registry["cities"] if city["city"] == "北京")
        url = "https://ggzyfw.beijing.gov.cn/zpgcrgg/20261229/5856391.html"
        source = next(item for item in beijing["sources"] if item["url"] == url)
        self.assertEqual(source["kind"], "notice_reference")
        self.assertEqual(source["host"], "ggzyfw.beijing.gov.cn")
        self.assertIsNone(source["adapter"])
        self.assertFalse(source["automated_discovery"])
        self.assertFalse(source["live_verified"])
        self.assertFalse(registry["live_connectivity_verified"])


if __name__ == "__main__":
    unittest.main()
