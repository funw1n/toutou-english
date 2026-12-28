from __future__ import annotations

import unittest

from toutou_english.glossary import (
    GlossaryReader,
    LexemeChooser,
    anchored_origin,
    iter_lexemes,
    lexeme_at_pixel,
)


class LexemeGeometryTests(unittest.TestCase):
    def test_word_tokenization(self) -> None:
        text = "Hello, world! It's well-known—don't stop. 'quoted' o'clock rock'n'roll"
        tokens = [piece.surface for piece in iter_lexemes(text)]
        self.assertEqual(
            tokens,
            ["Hello", "world", "It's", "well-known", "don't", "stop", "quoted", "o'clock", "rock'n'roll"],
        )

    def test_chinese_digits_and_punctuation_are_not_tokens(self) -> None:
        text = "中文测试123，hello世界456，ＡＢＣ"
        pieces = list(iter_lexemes(text))
        self.assertEqual([piece.surface for piece in pieces], ["hello"])
        self.assertEqual(text[pieces[0].first_i : pieces[0].past_i], "hello")

    def test_curly_apostrophe_form(self) -> None:
        piece = next(iter_lexemes("It’s fine"))
        self.assertEqual(piece.lookup_form, "it's")

    def test_pixel_hit_testing_with_monospace(self) -> None:
        sample = "hello world!"
        measure = lambda chunk: len(chunk) * 10
        self.assertEqual(lexeme_at_pixel(sample, 0, measure).surface, "hello")
        self.assertEqual(lexeme_at_pixel(sample, 49, measure).surface, "hello")
        self.assertIsNone(lexeme_at_pixel(sample, 50, measure))
        self.assertIsNone(lexeme_at_pixel(sample, 59, measure))
        self.assertEqual(lexeme_at_pixel(sample, 60, measure).surface, "world")
        self.assertEqual(lexeme_at_pixel(sample, 109, measure).surface, "world")
        self.assertIsNone(lexeme_at_pixel(sample, 110, measure))
        self.assertIsNone(lexeme_at_pixel(sample, -1, measure))

    def test_hit_testing_follows_proportional_widths(self) -> None:
        sample = "中a猫cat。"
        widths = {"中": 20, "a": 9, "猫": 20, "c": 10, "a": 9, "t": 8, "。": 20}
        measure = lambda chunk: sum(widths[unit] for unit in chunk)
        base = measure("中")
        self.assertEqual(lexeme_at_pixel(sample, base + 3, measure).surface, "a")
        self.assertEqual(lexeme_at_pixel(sample, measure("中a猫") + 12, measure).surface, "cat")
        self.assertIsNone(lexeme_at_pixel(sample, measure("中") + 9, measure))

    def test_alignment_origins(self) -> None:
        self.assertEqual(anchored_origin(520, 12, 12, 200, "left"), 12)
        self.assertEqual(anchored_origin(520, 12, 12, 200, "right"), 308)
        self.assertEqual(anchored_origin(520, 12, 12, 200, "middle"), 160)


class LexemeChooserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.glossary = GlossaryReader()
        if not cls.glossary.size():
            raise unittest.SkipTest(f"bundled glossary unavailable: {cls.glossary.fault}")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.glossary.close()

    def test_choose_then_same_click_dismisses(self) -> None:
        chooser = LexemeChooser(self.glossary)
        first = chooser.choose("apple", 100, 105)
        self.assertIsNotNone(first)
        assert first is not None
        self.assertEqual(first.surface, "apple")
        self.assertIn("苹果", first.hit.senses)
        self.assertIn("ˈæpl", first.hit.ipa)
        self.assertEqual(chooser.picked, first)
        self.assertIsNone(chooser.choose("apple", 100, 105))
        self.assertIsNone(chooser.picked)

    def test_choose_another_word_switches(self) -> None:
        chooser = LexemeChooser(self.glossary)
        chooser.choose("apple", 0, 5)
        switched = chooser.choose("world", 20, 25)
        self.assertIsNotNone(switched)
        assert switched is not None
        self.assertEqual(switched.surface, "world")
        self.assertIn("世界", switched.hit.senses)
        self.assertTrue(switched.hit.ipa)

    def test_same_text_elsewhere_is_a_new_token(self) -> None:
        chooser = LexemeChooser(self.glossary)
        chooser.choose("apple", 0, 5)
        moved = chooser.choose("apple", 40, 45)
        self.assertIsNotNone(moved)
        assert moved is not None
        self.assertEqual(moved.token_key, (40, 45))

    def test_dismiss_clears(self) -> None:
        chooser = LexemeChooser(self.glossary)
        chooser.choose("apple", 0, 5)
        chooser.dismiss()
        self.assertIsNone(chooser.picked)

    def test_unknown_word_still_produces_pick(self) -> None:
        chooser = LexemeChooser(self.glossary)
        picked = chooser.choose("zzzxq", 0, 5)
        self.assertIsNotNone(picked)
        assert picked is not None
        self.assertFalse(picked.hit.exists)
        self.assertEqual(picked.hit.ipa_label, "暂缺")


if __name__ == "__main__":
    unittest.main()
