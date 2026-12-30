import json
import tempfile
import unittest
from pathlib import Path

from codex.services.land_source_registry import (REQUIRED_CITIES, load_land_source_registry, list_land_sources)


class LandSourceRegistryTests(unittest.TestCase):
    def test_checked_in_registry_covers_seven_cities_without_claiming_live_access(self):
        registry = load_land_source_registry()
        self.assertFalse(registry["live_connectivity_verified"])
        self.assertEqual({item["city"] for item in registry["cities"]}, set(REQUIRED_CITIES))
        adapters = {
            item["city"]: source["adapter"]
            for item in registry["cities"]
            for source in item["sources"]
            if source["adapter"]
        }
        self.assertEqual(adapters, {"广州": "guangzhou", "西安": "xian"})
        self.assertFalse(any(
            source["live_verified"]
            for city in registry["cities"] for source in city["sources"]
        ))

    def test_unverified_chengdu_candidate_is_not_automated(self):
        registry = load_land_source_registry()
        chengdu = next(item for item in registry["cities"] if item["city"] == "成都")
        self.assertEqual(chengdu["sources"][0]["kind"], "procurement_portal_candidate")
        self.assertIsNone(chengdu["sources"][0]["adapter"])
        self.assertFalse(chengdu["sources"][0]["automated_discovery"])

    def test_rejects_non_https_and_host_confusion(self):
        registry = load_land_source_registry()
        registry["cities"][0]["sources"][0]["url"] = (
            "https://ghzrzyw.beijing.gov.cn.evil.example/notice"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(json.dumps(registry), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_land_source_registry(path)

    def test_rejects_adapter_without_explicit_city_support(self):
        registry = load_land_source_registry()
        registry["cities"][0]["sources"][0]["adapter"] = "xian"
        registry["cities"][0]["sources"][0]["automated_discovery"] = True
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(json.dumps(registry), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_land_source_registry(path)

    def test_rejects_duplicate_urls(self):
        registry = load_land_source_registry()
        registry["cities"][1]["sources"][0]["url"] = (
            registry["cities"][0]["sources"][0]["url"]
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(json.dumps(registry), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_land_source_registry(path)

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

    def test_rejects_aggregate_live_flag_when_any_source_is_unverified(self):
        registry = load_land_source_registry()
        registry["live_connectivity_verified"] = True
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(json.dumps(registry), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_land_source_registry(path)

    def test_rejects_source_live_flag_when_aggregate_is_false(self):
        registry = load_land_source_registry()
        # One verified source is insufficient to make the aggregate true. Make
        # every source verified so the aggregate must be true, then leave the
        # registry-level flag false to exercise the intended mismatch.
        for city in registry["cities"]:
            for source in city["sources"]:
                source["live_verified"] = True
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(json.dumps(registry), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_land_source_registry(path)

    def test_rejects_non_boolean_aggregate_live_flag(self):
        registry = load_land_source_registry()
        registry["live_connectivity_verified"] = "false"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(json.dumps(registry), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_land_source_registry(path)


if __name__ == "__main__":
    unittest.main()
