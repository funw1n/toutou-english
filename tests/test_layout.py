from __future__ import annotations

import unittest

from toutou_english.books.typography import (
    columns_from_pixels,
    grep_passages,
    map_sections,
    measure_cells,
    row_excerpt,
    section_covering,
    wrap_rows,
)


class LayoutTests(unittest.TestCase):
    def setUp(self) -> None:
        self.document = (
            "第一章 开始\n\n这是第一段，包含中文以及 English words 混排。\n第二段比较长："
            + "天地玄黄宇宙洪荒日月盈昃辰宿列张" * 3
            + "\nSupercalifragilisticexpialidocious\n第二章 继续\n结束。"
        )

    def test_cell_width(self) -> None:
        self.assertEqual(measure_cells("中A，B"), 2 + 1 + 2 + 1)
        self.assertEqual(measure_cells("e\u0301"), 1)
        self.assertEqual(columns_from_pixels(400, 20), 40)

    def test_wrap_rows_offsets_and_width(self) -> None:
        rows = wrap_rows(self.document, 14)
        self.assertTrue(rows)
        previous = -1
        for row in rows:
            self.assertGreaterEqual(row.first_at, previous)
            self.assertLessEqual(row.first_at, row.past_at)
            self.assertEqual(row.fragment, self.document[row.first_at:row.past_at].replace("\t", "    "))
            self.assertLessEqual(row.advance, 14, msg=f"too wide: {row.fragment!r}")
            previous = row.first_at
        joined = "".join(row.fragment for row in rows)
        for unit in "天地玄黄 Supercalifragilisticexpialidocious 混排".replace(" ", ""):
            self.assertIn(unit, joined)
        self.assertGreater(len(rows), 8)

    def test_blank_lines_make_no_empty_rows(self) -> None:
        rows = wrap_rows("\n\n  第一段\n\n第二段  \n\n", 20)
        self.assertEqual([row.fragment for row in rows], ["第一段", "第二段"])

    def test_section_mapping(self) -> None:
        document = (
            "    内容简介\n这是简介。\n\n"
            "第一回合他就跑了。\n"
            "第一章 初入江湖\n正文开始。\n"
            "第二章：风起云涌\n更多正文。\n"
            "番外一 后来\n尾声。\n"
        )
        marks = map_sections(document)
        captions = [mark.caption for mark in marks]
        self.assertEqual(captions[0], "卷首")
        self.assertIn("第一章 初入江湖", captions)
        self.assertIn("第二章：风起云涌", captions)
        self.assertIn("番外一 后来", captions)
        self.assertNotIn("第一回合他就跑了。", captions)
        self.assertEqual(marks[0].first_at, 0)
        for left, right in zip(marks, marks[1:]):
            self.assertEqual(left.past_at, right.first_at)
        self.assertEqual(marks[-1].past_at, len(document))
        self.assertEqual(section_covering(marks, len(document) - 1).caption, "番外一 后来")

    def test_no_heading_fallback(self) -> None:
        plain = "只是一段普通文本，没有章节标题。"
        marks = map_sections(plain)
        self.assertEqual(len(marks), 1)
        self.assertEqual((marks[0].caption, marks[0].first_at, marks[0].past_at), ("正文", 0, len(plain)))

    def test_passage_search_is_case_insensitive(self) -> None:
        document = "Hello world. 你好，世界。HELLO again!"
        found = grep_passages(document, "hello")
        self.assertEqual(len(found), 2)
        self.assertEqual([item.at for item in found], [0, 19])
        self.assertIn("你好", found[1].excerpt)
        self.assertEqual(grep_passages(document, "不存在"), [])
        self.assertEqual(grep_passages(document, "hello", cap=1)[0].at, 0)

    def test_excerpt_is_bounded(self) -> None:
        summary = row_excerpt(["  hello  ", " world ", ""], limit=10)
        self.assertLessEqual(len(summary), 10)
        self.assertTrue(summary.endswith("…"))


if __name__ == "__main__":
    unittest.main()
