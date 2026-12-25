import hashlib
import io
from pathlib import Path
import tempfile
import time
import unittest
import urllib.error
import zipfile

import updater


class UpdaterTests(unittest.TestCase):
    def test_version_compare(self):
        self.assertEqual(updater.parse_version("v1.2.3"), (1, 2, 3))
        self.assertEqual(updater.parse_version("2.0"), (2, 0, 0))
        self.assertIsNone(updater.parse_version("nightly"))
        self.assertTrue(updater.is_newer_version("v1.2.0", "1.1.9"))
        self.assertFalse(updater.is_newer_version("v1.1.0", "1.1.0"))
        self.assertFalse(updater.is_newer_version("v1.0.9", "1.1.0"))

    def test_check_release_preferred(self):
        def fake_fetch(url):
            self.assertTrue(url.endswith("/releases/latest"))
            return {
                "tag_name": "v2.0.0",
                "name": "Big Release",
                "body": "Notes",
                "html_url": "https://github.com/example/repo/releases/tag/v2.0.0",
                "zipball_url": "https://example.com/v2.zip",
                "assets": [
                    {
                        "name": "CodexObserver.exe",
                        "browser_download_url": "https://example.com/CodexObserver.exe",
                        "digest": "sha256:abcd",
                    }
                ],
            }

        info = updater.check_update(current_version="1.0.1", frozen=True, fetcher=fake_fetch)
        self.assertTrue(info.has_update)
        self.assertEqual(info.source, "release")
        self.assertEqual(info.download_url, "https://example.com/CodexObserver.exe")
        self.assertEqual(info.sha256, "abcd")

    def test_check_commit_fallback_on_404(self):
        def fake_fetch(url):
            if url.endswith("/releases/latest"):
                raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b""))
            return {
                "sha": "abcdef1234567890",
                "html_url": "https://github.com/example/repo/commit/abcdef1",
                "commit": {"message": "Add cute feature\nDetails"},
            }

        info = updater.check_update(
            current_version="1.0.1",
            current_commit="1111111234567890",
            frozen=False,
            fetcher=fake_fetch,
        )
        self.assertTrue(info.has_update)
        self.assertEqual(info.source, "commit")
        self.assertEqual(info.latest, "abcdef1")
        self.assertEqual(info.title, "Add cute feature")

    def test_safe_extract_blocks_zip_slip(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            zpath = tmp_path / "bad.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("../escape.txt", "boom")
            with self.assertRaises(ValueError):
                updater._safe_extract_zip(zpath, tmp_path / "out")

    def test_verify_sha256_and_auto_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "file.bin"
            p.write_bytes(b"hello")
            digest = hashlib.sha256(b"hello").hexdigest()
            self.assertTrue(updater._verify_sha256(p, digest))
            self.assertFalse(updater._verify_sha256(p, "0" * 64))

        now = time.time()
        self.assertFalse(updater.should_auto_check({}, now))
        self.assertTrue(updater.should_auto_check({"auto_update": True, "last_update_check": 0}, now))
        self.assertFalse(updater.should_auto_check({"auto_update": False, "last_update_check": 0}, now))
        self.assertFalse(updater.should_auto_check({"auto_update": True, "last_update_check": now - 60}, now))


if __name__ == "__main__":
    unittest.main()
