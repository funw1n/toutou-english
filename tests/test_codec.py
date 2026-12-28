from __future__ import annotations

import unittest

from toutou_english.runtime.textcodec import canonical_breaks, decode_book_bytes


class TextCodecTests(unittest.TestCase):
    def test_boms_and_gb18030(self) -> None:
        sample = "第一章 开始\n这是中文测试，包含标点。\n"
        for codec_name in ("utf-8-sig", "utf-16", "utf-16-le", "utf-32", "gb18030"):
            with self.subTest(codec=codec_name):
                decoded, used = decode_book_bytes(sample.encode(codec_name))
                normalized = canonical_breaks(decoded)
                self.assertEqual(normalized, sample, msg=f"codec={codec_name} used={used}")
                self.assertFalse(normalized.startswith("\ufeff"))

    def test_traditional_chinese_big5(self) -> None:
        sample = "第一章 開始\n這是繁體中文小說測試，故事從這裡開始。\n"
        decoded, used = decode_book_bytes(sample.encode("big5"))
        self.assertEqual(canonical_breaks(decoded), sample, msg=f"used={used}")

    def test_gb18030_is_not_mistaken_for_big5(self) -> None:
        sample = "他说：“我们明天去看书吧。”这是一段正常的中文小说正文，有很多常用汉字。"
        decoded, used = decode_book_bytes(sample.encode("gb18030"))
        self.assertEqual(decoded, sample)
        self.assertEqual(used, "gb18030")

    def test_newline_canonicalization(self) -> None:
        self.assertEqual(canonical_breaks("\ufeff第一行\r\n第二行\r第三行"), "第一行\n第二行\n第三行")

    def test_invalid_utf8_falls_back_without_crashing(self) -> None:
        decoded, used = decode_book_bytes(b"plain ascii\n" * 4 + b"\xff")
        self.assertIn("plain ascii", decoded)
        self.assertTrue(used)


if __name__ == "__main__":
    unittest.main()
