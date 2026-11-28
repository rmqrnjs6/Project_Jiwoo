import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import assemble_runtime as runtime


class OutputSafetyTests(unittest.TestCase):
    def test_existing_unowned_directory_is_never_deleted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            output = Path(tmp) / "personal"
            output.mkdir()
            sentinel = output / "keep.txt"
            sentinel.write_text("original")
            with patch.object(runtime, "ROOT", root):
                try:
                    runtime.assemble(output)
                except Exception as exc:
                    error = exc
                else:
                    self.fail("unsafe output was accepted")
            self.assertTrue(sentinel.exists(), "original file was deleted")
            self.assertIsInstance(error, ValueError)
            self.assertEqual(sentinel.read_text(), "original")

    def test_repository_root_is_never_deleted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            sentinel = root / "keep.txt"
            sentinel.write_text("original")
            with patch.object(runtime, "ROOT", root):
                try:
                    runtime.assemble(root)
                except Exception as exc:
                    error = exc
                else:
                    self.fail("unsafe output was accepted")
            self.assertTrue(sentinel.exists(), "original file was deleted")
            self.assertIsInstance(error, ValueError)
            self.assertEqual(sentinel.read_text(), "original")


if __name__ == "__main__":
    unittest.main()
