import copy
import tempfile
import unittest
from pathlib import Path

from codex.services.land_source_catalog import (
    REQUIRED_CITIES,
    list_discovery_sources,
    load_land_source_catalog,
    validate_catalog,
)


class LandSourceCatalogTests(unittest.TestCase):
    def test_repository_catalogue_covers_exactly_seven_cities(self):
        catalogue = load_land_source_catalog()
        self.assertEqual({item["city"] for item in catalogue["cities"]}, set(REQUIRED_CITIES))
        self.assertEqual(catalogue["catalog_date"], "2026-12-28")

    def test_only_offline_tested_adapters_are_enabled(self):
        enabled = list_discovery_sources()
        self.assertEqual({item["city"] for item in enabled}, {"广州", "西安"})
        self.assertTrue(all(not item["live_verified"] for item in enabled))
        self.assertEqual(list_discovery_sources("北京"), [])

    def test_city_filter_and_unknown_city(self):
        self.assertEqual([item["city"] for item in list_discovery_sources("西安")], ["西安"])
        with self.assertRaises(ValueError):
            list_discovery_sources("武汉")

    def test_rejects_missing_or_duplicate_city(self):
        payload = load_land_source_catalog()
        broken = copy.deepcopy(payload)
        broken["cities"].pop()
        with self.assertRaises(ValueError):
            validate_catalog(broken)
        broken = copy.deepcopy(payload)
        broken["cities"][1]["city"] = "北京"
        with self.assertRaises(ValueError):
            validate_catalog(broken)

    def test_rejects_unsafe_urls_and_false_live_claims(self):
        payload = load_land_source_catalog()
        broken = copy.deepcopy(payload)
        broken["cities"][0]["sources"][0]["url"] = "http://127.0.0.1/private"
        with self.assertRaises(ValueError):
            validate_catalog(broken)
        broken = copy.deepcopy(payload)
        broken["cities"][2]["sources"][0]["live_verified"] = True
        with self.assertRaises(ValueError):
            validate_catalog(broken)

    def test_rejects_unimplemented_discovery(self):
        payload = load_land_source_catalog()
        broken = copy.deepcopy(payload)
        broken["cities"][0]["sources"][0]["discovery_supported"] = True
        with self.assertRaises(ValueError):
            validate_catalog(broken)

    def test_catalogue_file_errors_are_controlled(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            with self.assertRaises(ValueError):
                load_land_source_catalog(path)


if __name__ == "__main__":
    unittest.main()
