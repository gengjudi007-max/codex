import unittest

from codex.services.land_use_classifier import classify_explicit_land_use


class ExplicitLandUseClassifierTests(unittest.TestCase):
    def test_industrial_m1_and_m2_are_not_residential(self):
        for text in (
            "用地性质：一类工业用地（M1）",
            "土地用途：二类工业用地（M2）",
        ):
            with self.subTest(text=text):
                result = classify_explicit_land_use(text)
                self.assertEqual(result["category"], "industrial")
                self.assertEqual(result["evidence"][0]["quote"], text)
                self.assertEqual(result["status"], "review_required")
                self.assertFalse(result["publication_authorized"])

    def test_explicit_residential_use(self):
        result = classify_explicit_land_use("土地用途：普通商品房")
        self.assertEqual(result["category"], "residential")
        self.assertEqual(result["evidence"][0]["categories"], ["residential"])

    def test_commercial_business_use_is_not_residential(self):
        result = classify_explicit_land_use("土地用途：商业/商务/娱乐康体用地（B1/B2/B3）")
        self.assertEqual(result["category"], "commercial")

    def test_land_use_codes_with_suffixes_or_slashes_are_recognized(self):
        self.assertEqual(classify_explicit_land_use("用地性质：R2-1")["category"], "residential")
        self.assertEqual(classify_explicit_land_use("土地用途：M2-1")["category"], "industrial")
        self.assertEqual(classify_explicit_land_use("土地用途：B1/B2/B3")["category"], "commercial")

    def test_conflicting_source_labels_require_review(self):
        result = classify_explicit_land_use(
            "土地用途：普通商品房\n用地性质：二类工业用地（M2）"
        )
        self.assertEqual(result["category"], "mixed_or_conflicting")
        self.assertEqual(result["issue"], "conflicting_land_use_labels")

    def test_project_name_or_unlabelled_text_is_not_enough(self):
        result = classify_explicit_land_use("住宅产业园项目，规划建设商品房")
        self.assertEqual(result["category"], "unknown")
        self.assertEqual(result["issue"], "explicit_land_use_not_found")

    def test_non_text_input_is_rejected(self):
        with self.assertRaises(TypeError):
            classify_explicit_land_use(None)


if __name__ == "__main__":
    unittest.main()
