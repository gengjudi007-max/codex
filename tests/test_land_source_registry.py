import copy
import json
import tempfile
import unittest
from pathlib import Path

from codex.services.land_source_registry import (
    REQUIRED_CITIES,
    list_land_sources,
    load_land_source_registry,
)


class LandSourceRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = load_land_source_registry()

    def write_registry(self, data):
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json", delete=False)
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        with handle:
            json.dump(data, handle, ensure_ascii=False)
        return handle.name

    def test_registry_covers_exactly_seven_target_cities(self):
        self.assertEqual({item["city"] for item in self.registry["cities"]}, set(REQUIRED_CITIES))
        self.assertEqual(len(self.registry["cities"]), 7)

    def test_directory_does_not_claim_live_connectivity_or_publication(self):
        result = list_land_sources()
        self.assertFalse(result["live_connectivity_verified"])
        self.assertFalse(result["network_access_performed"])
        self.assertEqual(result["verification_status"], "needs_check")
        self.assertFalse(result["publication_authorized"])

    def test_only_supported_city_adapters_are_automated(self):
        automated = {
            item["city"]: source["adapter"]
            for item in self.registry["cities"]
            for source in item["sources"]
            if source["automated_discovery"]
        }
        self.assertEqual(automated, {"广州": "guangzhou", "西安": "xian"})
        self.assertTrue(all(not source["live_verified"]
                            for item in self.registry["cities"]
                            for source in item["sources"]))

    def test_city_filter_is_local_and_rejects_unknown_city(self):
        result = list_land_sources("广州")
        self.assertEqual([item["city"] for item in result["cities"]], ["广州"])
        self.assertFalse(result["network_access_performed"])
        with self.assertRaises(ValueError):
            list_land_sources("南京")

    def test_rejects_noncanonical_and_private_network_urls(self):
        mutations = [
            ("url", "http://ghzyj.gz.gov.cn/ywpd/tdgl/tdjysc/crgg/"),
            ("url", "https://127.0.0.1/internal"),
            ("url", "https://user@ghzyj.gz.gov.cn/notice"),
            ("url", "https://ghzyj.gz.gov.cn/notice?next=1"),
            ("url", "https://ghzyj.gz.gov.cn/notice#fragment"),
            ("host", "example.com"),
        ]
        for key, value in mutations:
            with self.subTest(key=key, value=value):
                changed = copy.deepcopy(self.registry)
                changed["cities"][2]["sources"][0][key] = value
                with self.assertRaises(ValueError):
                    load_land_source_registry(self.write_registry(changed))

    def test_rejects_duplicate_urls_and_unapproved_adapter_assignment(self):
        duplicate = copy.deepcopy(self.registry)
        duplicate["cities"][1]["sources"].append(copy.deepcopy(duplicate["cities"][0]["sources"][0]))
        with self.assertRaises(ValueError):
            load_land_source_registry(self.write_registry(duplicate))

        unsupported = copy.deepcopy(self.registry)
        unsupported["cities"][0]["sources"][0]["adapter"] = "xian"
        with self.assertRaises(ValueError):
            load_land_source_registry(self.write_registry(unsupported))


if __name__ == "__main__":
    unittest.main()
