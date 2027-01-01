import unittest
from urllib.parse import urlsplit

from codex.services.land_source_registry import load_land_source_registry


class LandSourceRegistrySecurityInvariantTests(unittest.TestCase):
    def test_every_registered_source_is_a_credential_free_https_reference(self):
        registry = load_land_source_registry()
        for city in registry["cities"]:
            for source in city["sources"]:
                with self.subTest(city=city["city"], url=source["url"]):
                    parsed = urlsplit(source["url"])
                    self.assertEqual(parsed.scheme, "https")
                    self.assertTrue(parsed.hostname)
                    self.assertEqual(parsed.hostname, source["host"])
                    self.assertIsNone(parsed.username)
                    self.assertIsNone(parsed.password)
                    self.assertFalse(parsed.fragment)

    def test_discovery_and_live_status_require_an_explicit_adapter(self):
        registry = load_land_source_registry()
        for city in registry["cities"]:
            for source in city["sources"]:
                with self.subTest(city=city["city"], url=source["url"]):
                    if source["automated_discovery"] or source["live_verified"]:
                        self.assertIsNotNone(source["adapter"])
                    if source["live_verified"]:
                        self.assertTrue(source["automated_discovery"])

    def test_registry_does_not_claim_seven_city_live_connectivity(self):
        registry = load_land_source_registry()
        self.assertFalse(registry["live_connectivity_verified"])
        self.assertFalse(any(
            source["live_verified"]
            for city in registry["cities"]
            for source in city["sources"]
        ))


if __name__ == "__main__":
    unittest.main()
