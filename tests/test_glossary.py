from __future__ import annotations

import sqlite3
import unittest

from toutou_english.glossary import GlossaryHit, GlossaryReader, compact_senses, root_forms
from toutou_english.glossary.database import SCHEMA_TAG
from tests.support import erase, scratch
from tools.export_glossary import normalize_gloss, normalize_ipa


class GlossaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.reader = GlossaryReader()
        cls.count = cls.reader.size()
        if not cls.count:
            raise unittest.SkipTest(f"bundled glossary unavailable: {cls.reader.fault}")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.reader.close()

    def test_bundled_glossary_is_broad_and_new_schema(self) -> None:
        self.assertGreater(self.count, 200_000)
        self.assertTrue(self.reader.db_path.is_file())
        self.assertFalse(self.reader.fault)
        with sqlite3.connect(self.reader.db_path) as connection:
            tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertEqual(tables, {"lexicon_info", "lexemes"})
            stamp = connection.execute("SELECT v FROM lexicon_info WHERE k='schema'").fetchone()[0]
            self.assertEqual(stamp, SCHEMA_TAG)

    def test_apple_has_chinese_and_ipa(self) -> None:
        hit = self.reader.lookup("apple")
        self.assertTrue(hit.exists)
        self.assertIn("ˈæpl", hit.ipa)
        self.assertEqual(hit.ipa_label, "/ˈæpl/")
        self.assertIn("苹果", hit.senses)
        self.assertFalse(hit.derived_from_root)

    def test_phonetic_cleanup_is_visible(self) -> None:
        for surface in ("extraordinary", "library", "where", "there", "serendipity", "photosynthesis", "don’t"):
            with self.subTest(surface=surface):
                hit = self.reader.lookup(surface)
                self.assertTrue(hit.exists)
                self.assertTrue(hit.ipa)
                for bad in ("^", "\\", "є", "ε"):
                    self.assertNotIn(bad, hit.ipa)
                self.assertFalse(hit.ipa.startswith((",", ".")))
        self.assertIn("ɛ", self.reader.lookup("where").ipa)
        self.assertTrue(self.reader.lookup("serendipity").ipa.startswith("ˌ"))

    def test_case_and_apostrophe_normalization(self) -> None:
        upper = self.reader.lookup("Extraordinary")
        self.assertTrue(upper.exists)
        self.assertIn("非凡", upper.senses)
        self.assertTrue(upper.ipa)
        curly = self.reader.lookup("don’t")
        self.assertTrue(curly.exists)
        self.assertIn("不要", curly.senses)
        self.assertTrue(curly.ipa)

    def test_inflected_forms_are_direct_entries(self) -> None:
        for surface, expected in (
            ("running", "赛跑"),
            ("became", "become"),
            ("children", "孩子"),
            ("wrote", "write"),
        ):
            with self.subTest(surface=surface):
                hit = self.reader.lookup(surface)
                self.assertTrue(hit.exists)
                self.assertEqual(hit.headword, surface)
                self.assertIn(expected, hit.senses)
                self.assertTrue(hit.ipa)
                self.assertFalse(hit.derived_from_root)

    def test_missing_ipa_borrowed_from_base(self) -> None:
        hit = self.reader.lookup("flabbergasted")
        self.assertTrue(hit.exists)
        self.assertTrue(hit.ipa)
        self.assertIn("目瞪口呆", hit.senses)

    def test_unknown_word(self) -> None:
        hit = self.reader.lookup("zzzxq")
        self.assertFalse(hit.exists)
        self.assertEqual(hit.asked, "zzzxq")
        self.assertEqual(hit.ipa_label, "暂缺")

    def test_root_form_candidates(self) -> None:
        self.assertIn("run", root_forms("running"))
        self.assertIn("stop", root_forms("stopped"))
        self.assertIn("study", root_forms("studied"))
        self.assertIn("make", root_forms("making"))
        self.assertIn("apple", root_forms("apples"))
        self.assertIn("apple", root_forms("apple's"))

    def test_morphological_fallback_marks_root(self) -> None:
        folder = scratch("mini_glossary")
        self.addCleanup(erase, folder)
        db = folder / "mini.sqlite3"
        connection = sqlite3.connect(db)
        connection.executescript(
            """
            CREATE TABLE lexicon_info(k TEXT PRIMARY KEY, v TEXT NOT NULL) WITHOUT ROWID;
            CREATE TABLE lexemes(lookup_key TEXT PRIMARY KEY, headword TEXT NOT NULL,
                                 ipa TEXT NOT NULL, senses TEXT NOT NULL) WITHOUT ROWID;
            INSERT INTO lexicon_info VALUES('schema','toutou_english.glossary/1');
            INSERT INTO lexemes VALUES('walk','walk','wɔːk','v. 走, 步行');
            """
        )
        connection.commit()
        connection.close()
        with GlossaryReader(db) as mini:
            hit = mini.lookup("walked")
            self.assertTrue(hit.exists)
            self.assertTrue(hit.derived_from_root)
            self.assertEqual(hit.root_word, "walk")
            self.assertEqual(hit.asked, "walked")
            self.assertEqual(hit.ipa_label, "/wɔːk/")
            self.assertIn("步行", hit.senses)
            self.assertEqual(mini.size(), 1)

    def test_compact_senses_budget(self) -> None:
        raw = "\n".join(f"第{index}条：" + "释义" * 30 for index in range(1, 8))
        shown = compact_senses(raw, budget=80, max_rows=3)
        self.assertLessEqual(len(shown), 80)
        self.assertLessEqual(len(shown.splitlines()), 3)
        self.assertTrue(shown.endswith("…"))
        self.assertEqual(compact_senses("n. 苹果\nv. 示例"), "n. 苹果\nv. 示例")
        self.assertEqual(GlossaryHit("apple", True, "apple", "ˈæpl", "n. 苹果").ipa_label, "/ˈæpl/")

    def test_builder_normalizers(self) -> None:
        self.assertEqual(normalize_gloss("n. 苹果\\nv. 苹果"), "n. 苹果\nv. 苹果")
        self.assertNotIn("^", normalize_ipa("^æpl"))
        self.assertNotIn("ә", normalize_ipa("ә"))
        self.assertEqual(normalize_ipa("含有中文字符"), "")


if __name__ == "__main__":
    unittest.main()
