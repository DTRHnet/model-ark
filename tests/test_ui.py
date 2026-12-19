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
    def test_bind_falls_back_to_free_port(self):
        first = ui.bind(0)
        try:
            busy = first.server_address[1]
            second = ui.bind(busy)
            try:
                self.assertNotEqual(second.server_address[1], busy)
            finally:
                second.server_close()
        finally:
            first.server_close()
if __name__ == "__main__": unittest.main()
