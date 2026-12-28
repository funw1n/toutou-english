from __future__ import annotations

import json
import unittest

from toutou_english.books.types import CursorMemo
from toutou_english.books.vault import VolumeVault, guess_creator
from toutou_english.reading import ReadingCompanion
from tests.support import erase, scratch

SAMPLE = (
    "第一章 开端\n\n"
    + "\n".join(f"第一段第{index}句话，天地玄黄宇宙洪荒。" for index in range(1, 12))
    + "\n\n第二章 继续\n\n"
    + "\n".join(f"第二段第{index}句话，日月盈昃辰宿列张。" for index in range(1, 16))
)


class VaultAndCompanionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.home = scratch("vault")
        self.addCleanup(erase, self.home)
        self.vault = VolumeVault(self.home)
        self.volume = self.vault.register_text(SAMPLE, caption="测试书").volume
        self.reader = ReadingCompanion(self.vault, self.volume, columns=16, capacity=3)

    def test_intake_layout_and_schema(self) -> None:
        self.assertEqual(self.reader.cursor_at, 0)
        displayed = self.reader.shown_rows()
        self.assertTrue(1 <= len(displayed) <= 3)
        self.assertEqual(displayed[0].first_at, 0)
        self.assertGreater(len(self.reader.sections), 1)
        packet = json.loads((self.home / "shelf.index.json").read_text(encoding="utf-8"))
        self.assertEqual(packet["format"], "toutou_english.shelf/1")
        self.assertEqual(packet["items"][0]["uid"], self.volume.uid)
        self.assertTrue(self.volume.uid.startswith("vr-"))
        self.assertTrue(self.vault.body_path(self.volume.uid).exists())

    def test_intake_dedupe_and_drop(self) -> None:
        repeated = self.vault.register_text(SAMPLE, caption="另一个名字")
        self.assertFalse(repeated.added)
        self.assertEqual(len(self.vault.cards), 1)
        self.assertEqual(self.vault.locate("测试书").uid, self.volume.uid)
        self.assertTrue(self.vault.drop(self.volume.uid))
        self.assertFalse(self.vault.body_path(self.volume.uid).exists())
        self.assertFalse(self.vault.cursor_path(self.volume.uid).exists())
        self.assertEqual(len(self.vault.cards), 0)
        self.assertFalse(self.vault.drop(self.volume.uid))

    def test_file_intake_detects_codec_and_creator(self) -> None:
        incoming = self.home / "来稿.txt"
        incoming.write_bytes(("作者：林间\n" + SAMPLE).encode("gb18030"))
        outcome = self.vault.register_file(incoming)
        self.assertTrue(outcome.added)
        self.assertEqual(outcome.volume.creator, "林间")
        self.assertEqual(outcome.volume.codec_label, "gb18030")
        self.assertEqual(outcome.volume.caption, "来稿")
        self.assertEqual(guess_creator("作者: 青石 著\n正文"), "青石")

    def test_next_and_previous_by_row(self) -> None:
        start = self.reader.viewport.anchor
        self.assertTrue(self.reader.flip_forward(True))
        self.assertEqual(self.reader.viewport.anchor, start + 1)
        self.assertTrue(self.reader.flip_backward(True))
        self.assertEqual(self.reader.viewport.anchor, start)
        self.assertFalse(self.reader.flip_backward(True))

    def test_whole_page_flip_reaches_ends_and_reverses(self) -> None:
        anchors = [self.reader.viewport.anchor]
        while self.reader.flip_forward(False):
            anchors.append(self.reader.viewport.anchor)
        self.assertGreaterEqual(len(anchors), 3)
        self.assertEqual(anchors[-1], self.reader.viewport.top_limit)
        self.assertEqual(self.reader.progress_pct, 100.0)
        back = [self.reader.viewport.anchor]
        while self.reader.flip_backward(False):
            back.append(self.reader.viewport.anchor)
        self.assertEqual(back[-1], 0)

    def test_trail_persists_and_can_be_seeked(self) -> None:
        self.assertTrue(self.reader.flip_forward(True))
        self.assertTrue(self.reader.flip_forward(True))
        self.assertGreaterEqual(len(self.reader.memo.trail), 3)
        current = self.reader.cursor_at
        oldest = self.reader.memo.trail[-1].at
        self.assertTrue(self.reader.seek_trail(len(self.reader.memo.trail) - 1))
        self.assertEqual(self.reader.cursor_at, oldest)
        self.assertNotEqual(oldest, current)
        self.reader.seal()
        restored = ReadingCompanion(self.vault, self.volume, columns=16, capacity=3)
        self.assertEqual(restored.cursor_at, oldest)
        self.assertGreaterEqual(len(restored.memo.trail), 4)
        stored = json.loads(self.vault.cursor_path(self.volume.uid).read_text(encoding="utf-8"))
        self.assertEqual(stored["format"], "toutou_english.cursor/1")
        self.assertIn("marks", stored)

    def test_search_and_section_jump(self) -> None:
        matches = self.reader.query("辰宿列张")
        self.assertGreater(len(matches), 5)
        target = matches[2].at
        self.reader.seek(target)
        self.assertLessEqual(self.reader.cursor_at, target)
        self.assertEqual(self.reader.active_section().caption, "第二章 继续")
        self.assertTrue(self.reader.seek_section(0))
        self.assertEqual(self.reader.cursor_at, 0)

    def test_reshape_keeps_anchor_inside_first_row(self) -> None:
        for _ in range(3):
            self.reader.flip_forward(False)
        anchor = self.reader.cursor_at
        self.reader.reshape(28, 2)
        row = self.reader.shown_rows()[0]
        self.assertLessEqual(row.first_at, anchor)
        self.assertGreaterEqual(row.past_at, anchor)

    def test_reset_cursor_and_backup(self) -> None:
        self.reader.flip_forward(True)
        self.vault.reset_cursor(self.volume.uid)
        memo = self.vault.cursor_for(self.volume.uid)
        self.assertEqual(memo.at, 0)
        target = scratch("backup_dest")
        self.addCleanup(erase, target)
        target.rmdir()
        copied = self.vault.backup_into(target)
        self.assertTrue((copied / "shelf.index.json").exists())
        with self.assertRaises(FileExistsError):
            self.vault.backup_into(target)

    def test_corrupt_cursor_falls_back(self) -> None:
        self.vault.cursor_path(self.volume.uid).write_text("{broken", encoding="utf-8")
        self.assertEqual(self.vault.cursor_for(self.volume.uid).at, 0)
        self.assertIsInstance(CursorMemo.from_record({"position": "12", "marks": []}).at, int)


if __name__ == "__main__":
    unittest.main()
