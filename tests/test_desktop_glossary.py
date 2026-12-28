"""真实 Tk 集成：透明阅读条上的点词、切词、取消与拖动。"""
from __future__ import annotations

import tkinter as tk
import unittest
from types import SimpleNamespace

from toutou_english.books.vault import VolumeVault
from toutou_english.glossary.probe import anchored_origin, iter_lexemes
from toutou_english.options.store import read_preferences
from tests.support import erase, scratch

SAMPLE_TEXT = (
    "Apple pie is delicious. Extraordinary readers love wonderful stories, "
    "and running quickly makes people healthy and happy.\n"
    "A curious child wrote a long letter about the beautiful morning. "
    "The calm river carried every golden leaf toward the distant sea.\n"
    "Readers often discover new worlds through books, and every page can "
    "bring a surprising word into the light. Keep reading with curiosity.\n"
    "This final paragraph exists so that paging forward is always possible. "
    "Words such as serendipity and photosynthesis are included for testing.\n"
)


class DesktopGlossaryTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:  # pragma: no cover - depends on display
            self.skipTest(f"Tk display unavailable: {exc}")
        self.root.withdraw()
        self.home = scratch("desktop_glossary")
        self.addCleanup(erase, self.home)
        self.vault = VolumeVault(self.home)
        self.volume = self.vault.register_text(SAMPLE_TEXT, caption="点词查义测试").volume
        self.prefs = read_preferences(self.home)
        style = self.prefs.canvas
        style.width_px = 720
        style.height_px = 210
        style.font_pt = 16
        style.anchor = "left"
        self.prefs.dock.always_on_top = True

        from toutou_english.desktop.shell import ToutouEnglishDesktop

        self.desktop = ToutouEnglishDesktop(self.root, self.vault, self.prefs)
        # Tests must not install a process-wide low-level mouse hook.
        self.desktop.pointer_relay.install = lambda: None
        self.desktop.present_volume(self.volume)
        self.root.update_idletasks()
        self.assertTrue(self.desktop.hovering)
        self.assertIsNotNone(self.desktop.headline_type)
        self.addCleanup(self._cleanup)

    def _cleanup(self) -> None:
        try:
            self.desktop.shutdown()
        except tk.TclError:
            pass

    def _locate(self, wanted: str) -> tuple[int, int, object, object, int]:
        style = self.prefs.canvas
        assert self.desktop.companion is not None and self.desktop.headline_type is not None
        visible = self.desktop.companion.shown_rows()
        for slot, row in enumerate(visible):
            measured = self.desktop.headline_type.measure(row.fragment)
            origin = anchored_origin(style.width_px, style.pad_left, style.pad_right, measured, style.anchor)
            for piece in iter_lexemes(row.fragment):
                if piece.surface.casefold() == wanted.casefold():
                    left = origin + self.desktop.headline_type.measure(row.fragment[: piece.first_i])
                    right = origin + self.desktop.headline_type.measure(row.fragment[: piece.past_i])
                    x = int((left + right) / 2)
                    y = int(style.pad_top + slot * self.desktop.row_step + self.desktop.row_step / 2)
                    return x, y, row, piece, slot
        self.fail(f"word {wanted!r} is not on the visible page")

    def _event(self, x: int, y: int) -> SimpleNamespace:
        assert self.desktop.level is not None
        rx, ry = self.desktop.level.winfo_rootx(), self.desktop.level.winfo_rooty()
        return SimpleNamespace(x=x, y=y, x_root=rx + x, y_root=ry + y)

    def _click(self, x: int, y: int) -> None:
        event = self._event(x, y)
        self.desktop._grip_down(event)
        self.desktop._grip_up(event)
        self.root.update_idletasks()

    def _generate_tk_click(self, x: int, y: int) -> None:
        assert self.desktop.level is not None
        rx, ry = self.desktop.level.winfo_rootx(), self.desktop.level.winfo_rooty()
        self.desktop.level.event_generate("<ButtonPress-1>", x=x, y=y, rootx=rx + x, rooty=ry + y)
        self.desktop.level.event_generate("<ButtonRelease-1>", x=x, y=y, rootx=rx + x, rooty=ry + y)
        self.root.update()

    def test_bound_tk_click_drives_card_show_and_hide(self) -> None:
        x, y, _row, _piece, _slot = self._locate("apple")
        self._generate_tk_click(x, y)
        selected = self.desktop.word_chooser.picked
        self.assertIsNotNone(selected)
        assert selected is not None
        self.assertEqual(selected.surface, "Apple")
        self.assertIn("苹果", selected.hit.senses)
        card = self.desktop.glossary_card
        self.assertIsNotNone(card)
        assert card is not None
        self.assertTrue(card.is_open)
        self.assertIn("/ˈæpl/", card.ipa_var.get())

        self._generate_tk_click(x, y)
        self.assertIsNone(self.desktop.word_chooser.picked)
        self.assertFalse(card.is_open)
        self.assertFalse(self.desktop.ink_canvas.find_withtag("lexeme-mark"))

    def test_click_word_shows_meaning_and_ipa_then_hides(self) -> None:
        x, y, row, _piece, _slot = self._locate("apple")
        self._click(x, y)
        selected = self.desktop.word_chooser.picked
        self.assertIsNotNone(selected)
        assert selected is not None
        self.assertEqual(selected.surface, "Apple")
        self.assertTrue(selected.hit.exists)
        self.assertIn("苹果", selected.hit.senses)
        self.assertIn("ˈæpl", selected.hit.ipa)
        self.assertEqual(
            selected.token_first,
            row.first_at + row.fragment.casefold().index("apple"),
        )

        card = self.desktop.glossary_card
        self.assertIsNotNone(card)
        assert card is not None
        self.assertTrue(card.is_open)
        self.assertEqual(card.popup_window.state(), "normal")
        self.assertEqual(card.surface_var.get(), "Apple")
        self.assertIn("音标", card.ipa_var.get())
        self.assertIn("/ˈæpl/", card.ipa_var.get())
        self.assertIn("苹果", card.definition_var.get())
        self.assertTrue(self.desktop.ink_canvas.find_withtag("lexeme-mark"))

        assert self.desktop.level is not None
        level_x, level_y = self.desktop.level.winfo_rootx(), self.desktop.level.winfo_rooty()
        popup_x, popup_y = card.popup_window.winfo_rootx(), card.popup_window.winfo_rooty()
        popup_w, popup_h = card.popup_window.winfo_width(), card.popup_window.winfo_height()
        style = self.prefs.canvas
        below = popup_y >= level_y + style.height_px
        above = popup_y + popup_h <= level_y
        self.assertTrue(below or above, "card should be outside the reading strip")
        self.assertGreater(popup_x, 0)
        self.assertGreater(popup_w, 200)
        self.assertLess(popup_y + popup_h, card.popup_window.winfo_screenheight())

        self._click(x, y)
        self.assertIsNone(self.desktop.word_chooser.picked)
        self.assertFalse(card.is_open)
        self.assertEqual(card.popup_window.state(), "withdrawn")
        self.assertFalse(self.desktop.ink_canvas.find_withtag("lexeme-mark"))

    def test_clicking_another_word_switches_card(self) -> None:
        x1, y1, _row1, _piece1, _slot1 = self._locate("apple")
        self._click(x1, y1)
        card = self.desktop.glossary_card
        assert card is not None
        x2, y2, _row2, _piece2, _slot2 = self._locate("extraordinary")
        self._click(x2, y2)
        selected = self.desktop.word_chooser.picked
        self.assertIsNotNone(selected)
        assert selected is not None
        self.assertEqual(selected.surface.casefold(), "extraordinary")
        self.assertIn("非凡", selected.hit.senses)
        self.assertTrue(selected.hit.ipa)
        self.assertTrue(card.is_open)
        self.assertIn("非凡", card.definition_var.get())
        self.assertNotIn("苹果", card.definition_var.get())
        self.assertNotEqual(card.surface_var.get(), "Apple")
        self.assertTrue(self.desktop.ink_canvas.find_withtag("lexeme-mark"))

        self._click(x2, y2)
        self.assertIsNone(self.desktop.word_chooser.picked)
        self.assertFalse(card.is_open)
        self.assertFalse(self.desktop.ink_canvas.find_withtag("lexeme-mark"))

    def test_pointer_jitter_is_click_and_drag_moves_level(self) -> None:
        assert self.desktop.level is not None
        original_x, original_y = self.desktop.level.winfo_x(), self.desktop.level.winfo_y()
        x, y, _row, _piece, _slot = self._locate("apple")
        press = self._event(x, y)
        self.desktop._grip_down(press)
        jitter = SimpleNamespace(
            x=x + 2,
            y=y + 2,
            x_root=press.x_root + 2,
            y_root=press.y_root + 2,
        )
        self.desktop._grip_move(jitter)
        self.desktop._grip_up(press)
        self.root.update_idletasks()
        self.assertIsNotNone(self.desktop.word_chooser.picked)
        self.assertEqual(
            (self.desktop.level.winfo_x(), self.desktop.level.winfo_y()),
            (original_x, original_y),
        )

        style = self.prefs.canvas
        start = self._event(10, style.height_px - 30)
        self.desktop._grip_down(start)
        moved = SimpleNamespace(
            x=55,
            y=style.height_px,
            x_root=start.x_root + 45,
            y_root=start.y_root + 30,
        )
        self.desktop._grip_move(moved)
        self.desktop._grip_up(moved)
        self.root.update_idletasks()
        self.assertEqual(
            (self.desktop.level.winfo_x(), self.desktop.level.winfo_y()),
            (original_x + 45, original_y + 30),
        )
        self.assertIsNone(self.desktop.word_chooser.picked)
        if self.desktop.glossary_card is not None:
            self.assertFalse(self.desktop.glossary_card.is_open)

    def test_page_turn_dismisses_card(self) -> None:
        x, y, _row, _piece, _slot = self._locate("apple")
        self._click(x, y)
        card = self.desktop.glossary_card
        assert card is not None
        self.assertTrue(card.is_open)
        self.assertTrue(self.desktop.turn_page(True))
        self.root.update_idletasks()
        self.assertIsNone(self.desktop.word_chooser.picked)
        self.assertFalse(card.is_open)
        self.assertFalse(self.desktop.ink_canvas.find_withtag("lexeme-mark"))

    def test_click_on_blank_or_chinese_opens_nothing(self) -> None:
        self._click(2, self.prefs.canvas.pad_top + 8)
        self.assertIsNone(self.desktop.word_chooser.picked)
        self.assertIsNone(self.desktop.glossary_card)


if __name__ == "__main__":
    unittest.main()
