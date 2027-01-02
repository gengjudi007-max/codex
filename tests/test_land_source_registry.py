import copy
import json
import tempfile
import unittest
from pathlib import Path

from codex.services.land_source_registry import (
    REQUIRED_CITIES,
    load_land_source_registry,
    list_land_sources,
)


class LandSourceRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = load_land_source_registry()

    def write_registry(self, registry):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(json.dumps(registry), encoding="utf-8")
            return load_land_source_registry(path)

    def test_checked_in_registry_covers_seven_cities_without_claiming_live_access(self):
        self.assertFalse(self.registry["live_connectivity_verified"])
        self.assertEqual({item["city"] for item in self.registry["cities"]}, set(REQUIRED_CITIES))
        adapters = {
            item["city"]: source["adapter"]
            for item in self.registry["cities"]
            for source in item["sources"]
            if source["adapter"]
        }
        self.assertEqual(adapters, {"广州": "guangzhou", "西安": "xian"})
        self.assertFalse(any(
            source["live_verified"]
            for city in self.registry["cities"] for source in city["sources"]
        ))

    def test_unverified_chengdu_candidate_is_not_automated(self):
        chengdu = next(item for item in self.registry["cities"] if item["city"] == "成都")
        self.assertEqual(chengdu["sources"][0]["kind"], "procurement_portal_candidate")
        self.assertIsNone(chengdu["sources"][0]["adapter"])
        self.assertFalse(chengdu["sources"][0]["automated_discovery"])

    def test_rejects_non_https_and_host_confusion(self):
        registry = copy.deepcopy(self.registry)
        registry["cities"][0]["sources"][0]["url"] = "https://ghzrzyw.beijing.gov.cn.evil.example/notice"
        with self.assertRaises(ValueError):
            self.write_registry(registry)

    def test_rejects_adapter_without_explicit_city_support(self):
        registry = copy.deepcopy(self.registry)
        registry["cities"][0]["sources"][0]["adapter"] = "xian"
        registry["cities"][0]["sources"][0]["automated_discovery"] = True
        with self.assertRaises(ValueError):
            self.write_registry(registry)

    def test_rejects_duplicate_urls(self):
        registry = copy.deepcopy(self.registry)
        registry["cities"][1]["sources"][0]["url"] = registry["cities"][0]["sources"][0]["url"]
        with self.assertRaises(ValueError):
            self.write_registry(registry)

    def test_operator_listing_is_city_filterable_and_never_fetches(self):
        all_sources = list_land_sources()
        self.assertEqual({item["city"] for item in all_sources["cities"]}, set(REQUIRED_CITIES))
        self.assertFalse(all_sources["network_access_performed"])
        self.assertFalse(all_sources["live_connectivity_verified"])
        self.assertFalse(all_sources["publication_authorized"])
        beijing = list_land_sources("北京")
        self.assertEqual([item["city"] for item in beijing["cities"]], ["北京"])
        with self.assertRaises(ValueError):
            list_land_sources("南京")

    def test_listing_result_explicitly_reports_review_state(self):
        result = list_land_sources()
        self.assertEqual(result["verification_status"], "needs_check")
        self.assertFalse(result["publication_authorized"])

    def test_rejects_private_network_and_url_credential_components(self):
        mutations = [
            ("url", "https://127.0.0.1/internal"),
            ("url", "https://user@ghzyj.gz.gov.cn/notice"),
            ("url", "https://ghzyj.gz.gov.cn/notice?next=1"),
            ("url", "https://ghzyj.gz.gov.cn/notice#fragment"),
            ("url", "http://ghzyj.gz.gov.cn/notice"),
            ("host", "example.com"),
        ]
        for key, value in mutations:
            with self.subTest(key=key, value=value):
                registry = copy.deepcopy(self.registry)
                registry["cities"][2]["sources"][0][key] = value
                with self.assertRaises(ValueError):
                    self.write_registry(registry)

    def test_rejects_duplicate_city_and_unsupported_kind(self):
        registry = copy.deepcopy(self.registry)
        registry["cities"][1]["city"] = registry["cities"][0]["city"]
        with self.assertRaises(ValueError):
            self.write_registry(registry)

        registry = copy.deepcopy(self.registry)
        registry["cities"][0]["sources"][0]["kind"] = "untrusted"
        with self.assertRaises(ValueError):
            self.write_registry(registry)


if __name__ == "__main__":
    unittest.main()
