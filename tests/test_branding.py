"""偷偷学英语：主题身份、数据目录与持久化格式标记。"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from toutou_english import APP_ID, APP_NAME
from toutou_english.books.types import CURSOR_FORMAT, SHELF_FORMAT
from toutou_english.glossary.database import GlossaryReader, SCHEMA_TAG
from toutou_english.options.model import Preferences
from toutou_english.runtime.locations import store_root


class BrandingTests(unittest.TestCase):
    def test_public_identity(self) -> None:
        self.assertEqual(APP_NAME, "偷偷学英语")
        self.assertEqual(APP_ID, "toutou_english")

    def test_portable_data_override(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict(os.environ, {"TOUTOU_ENGLISH_HOME": folder}):
                self.assertEqual(store_root(), Path(folder).resolve())

    def test_windows_default_data_folder_uses_theme_name(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict(os.environ, {"TOUTOU_ENGLISH_HOME": "", "APPDATA": folder}):
                with patch.object(sys, "platform", "win32"):
                    self.assertEqual(store_root(), Path(folder) / "偷偷学英语")

    def test_owned_storage_formats_use_new_namespace(self) -> None:
        self.assertEqual(SHELF_FORMAT, "toutou_english.shelf/1")
        self.assertEqual(CURSOR_FORMAT, "toutou_english.cursor/1")
        self.assertEqual(Preferences().as_mapping()["format"], "toutou_english.preferences/1")
        self.assertEqual(SCHEMA_TAG, "toutou_english.glossary/1")
        with GlossaryReader() as glossary:
            self.assertEqual(glossary.fault, "")
            self.assertEqual(glossary.size(), 239918)


if __name__ == "__main__":
    unittest.main()
