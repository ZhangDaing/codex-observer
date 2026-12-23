"""Check that a clean checkout includes all five poses, independently of personal files."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ART = Path(__file__).resolve().parent / "assets" / "gpt-q"
NAMES = ("idle", "eat", "wait", "grin", "xd")


class SkinTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows widget")
    def test_widget_default(self):
        from PySide6.QtWidgets import QApplication
        import pet
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as home, patch.dict(os.environ, {"LOCALAPPDATA": home}):
            frames = pet.load_frames()
            self.assertEqual(pet.DEFAULT_SKIN, ART)
            self.assertEqual(tuple(pet.POSES), NAMES)
            self.assertEqual(len(frames), 5)
            for frame in frames:
                self.assertTrue(frame.hasAlphaChannel())
                self.assertEqual((frame.width(), frame.height()), (360,360))
            folder = Path(home) / "CodexObserver" / "skins" / "gpt-q"
            folder.mkdir(parents=True)
            (folder / "idle.webp").write_bytes((ART / "grin.webp").read_bytes())
            self.assertEqual(pet.load_frames()[0].toImage(), frames[0].toImage())
            for name in NAMES:
                (folder / (name+".webp")).write_bytes((ART / "grin.webp").read_bytes())
            self.assertEqual(pet.load_frames()[0].toImage(), frames[3].toImage())
            self.assertEqual(pet.load_frames(custom=False)[0].toImage(), frames[0].toImage())
        app.processEvents()
