import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import model_ark_ui as ui
class T(unittest.TestCase):
    def test_rows(self):
        rows = ui.model_rows(tempfile.mkdtemp())
        self.assertEqual(len(rows), 35)
        self.assertTrue(all(r["status"]=="pending" for r in rows))
    def test_summary(self):
        s = ui.summary(tempfile.mkdtemp())
        self.assertEqual(s["done_count"], 0); self.assertFalse(s["running"])
    def test_page(self):
        self.assertIn("Start download", ui.PAGE)
if __name__ == "__main__": unittest.main()
