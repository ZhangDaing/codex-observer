"""Check that a clean checkout includes all five poses, independently of personal files."""
import base64
import json
import os
from pathlib import Path
import re
import runpy
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

PLUGIN = Path(__file__).resolve().parent / "plugins" / "codex-observer"
ART = PLUGIN / "assets" / "gpt-q"
NAMES = ("idle", "eat", "wait", "grin", "xd")


class SkinTests(unittest.TestCase):
    def test_default_panel_and_partial_override(self):
        server = runpy.run_path(str(PLUGIN / "server.py"))
        default = server["dashboard"](custom=False)
        skins = json.loads(re.search(r"const skins=(.+)", default)[1])
        self.assertEqual(set(skins), set(NAMES))
        for name in NAMES:
            self.assertEqual(base64.b64decode(skins[name].split(",")[1]),
                             (ART / (name+".webp")).read_bytes())
        with TemporaryDirectory() as home, patch.dict(os.environ, {"LOCALAPPDATA": home}):
            self.assertEqual(server["dashboard"](), default)
            folder = Path(home) / "CodexObserver" / "skins" / "gpt-q"
            folder.mkdir(parents=True)
            (folder / "idle.webp").write_bytes((ART / "grin.webp").read_bytes())
            self.assertEqual(server["dashboard"](), default)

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
        app.processEvents()
