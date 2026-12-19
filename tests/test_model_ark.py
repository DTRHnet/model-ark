import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import model_ark


class ManifestTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(
            (Path(__file__).parent.parent / "manifest.json").read_text(encoding="utf-8"))

    def test_manifest_shape(self):
        models = self.manifest["models"]
        self.assertEqual(len(models), 35)
        for m in models:
            for key in ("name", "category", "hf_repo", "files", "size_gb",
                        "licence", "tier", "why", "runs_on"):
                self.assertIn(key, m)
            self.assertIn(m["tier"], "ABC")
            self.assertGreater(m["size_gb"], 0)

    def test_tier_totals(self):
        for tier, total in self.manifest["tier_totals_gb"].items():
            s = sum(m["size_gb"] for m in self.manifest["models"] if m["tier"] == tier)
            self.assertAlmostEqual(s, total, delta=1.0)

    def test_selection(self):
        args = model_ark.parse_args(["--tier", "A", "--category", "audio"])
        chosen = model_ark.select_models(self.manifest, args)
        self.assertTrue(chosen)
        self.assertTrue(all(m["tier"] == "A" and m["category"] == "audio" for m in chosen))

    def test_slug(self):
        self.assertEqual(model_ark.slug("Qwen3-VL-8B Instruct"), "Qwen3-VL-8B-Instruct")


if __name__ == "__main__":
    unittest.main()
