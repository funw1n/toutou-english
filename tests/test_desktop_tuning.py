"""真实 Tk 集成：书库窗口、控制面板与偏好回写。"""
from __future__ import annotations

import tkinter as tk
import unittest

from toutou_english.books.vault import VolumeVault
from toutou_english.options.store import read_preferences
from toutou_english.runtime.locations import store_root
from tests.support import erase, scratch


class DesktopTuningTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:  # pragma: no cover - depends on display
            self.skipTest(f"Tk display unavailable: {exc}")
        self.root.withdraw()
        self.home = scratch("desktop_tuning")
        self.addCleanup(erase, self.home)
        self.vault = VolumeVault(self.home)
        self.volume = self.vault.register_text("第一章 开始\n\nFirst paragraph for tuning.\n" * 5, caption="版式测试").volume
        self.prefs = read_preferences(self.home)

        from toutou_english.desktop.shell import ToutouEnglishDesktop

        self.desktop = ToutouEnglishDesktop(self.root, self.vault, self.prefs)
        self.desktop.pointer_relay.install = lambda: None
        self.addCleanup(self._cleanup)

    def _cleanup(self) -> None:
        try:
            self.desktop.shutdown()
        except tk.TclError:
            pass

    def test_shelf_lists_card_and_selection(self) -> None:
        self.desktop.open_library()
        self.root.update_idletasks()
        self.assertEqual(self.desktop.window.state(), "normal")
        self.assertIn(self.volume.uid, self.desktop.shelf_tree.get_children())
        self.assertEqual(self.desktop.highlighted_card().uid, self.volume.uid)
        self.assertIn("共 1 本", self.desktop.shelf_status.get())

    def test_panel_edits_are_applied_and_persisted(self) -> None:
        self.desktop.present_volume(self.volume)
        self.root.update_idletasks()
        self.desktop.open_tuning_panel()
        self.root.update_idletasks()
        panel = self.desktop.panel
        self.assertIsNotNone(panel)
        assert panel is not None
        self.assertEqual(panel.state(), "normal")
        self.assertIn("苹果", self.desktop.lexicon.lookup("apple").senses)
        for required in ("font_face", "width_px", "wash_hex", "clear_wash", "backdrop_fit", "advance_by_row", "dwell_seconds"):
            self.assertIn(required, panel.inputs)
        panel.inputs["font_pt"].set("18")
        panel.inputs["width_px"].set("800")
        panel.inputs["height_px"].set("260")
        panel.inputs["wash_hex"].set("#123456")
        panel.inputs["clear_wash"].set(True)
        panel.inputs["advance_by_row"].set(False)
        panel.inputs["dwell_seconds"].set("2.5")
        panel.row_mode_box.current(1)
        panel._commit()
        self.root.update_idletasks()
        self.assertIsNone(self.desktop.panel)
        self.assertEqual(self.prefs.canvas.font_pt, 18)
        self.assertEqual(self.prefs.canvas.width_px, 800)
        self.assertEqual(self.prefs.canvas.height_px, 260)
        self.assertEqual(self.prefs.canvas.wash_hex, "#123456")
        self.assertTrue(self.prefs.canvas.clear_wash)
        self.assertFalse(self.prefs.dock.advance_by_row)
        self.assertEqual(self.prefs.dock.row_ceiling, 2)
        self.assertEqual(self.prefs.flow.dwell_ms, 2500)
        reread = read_preferences(self.home)
        self.assertEqual(reread.canvas.width_px, 800)
        self.assertEqual(reread.flow.dwell_ms, 2500)
        self.assertTrue((self.home / "preferences.json").exists())

    def test_panel_return_to_shelf(self) -> None:
        self.desktop.open_library()
        self.root.update_idletasks()
        self.desktop.open_tuning_panel()
        self.root.update_idletasks()
        panel = self.desktop.panel
        assert panel is not None
        panel._restore_defaults()
        panel._return_shelf()
        self.root.update_idletasks()
        self.assertIsNone(self.desktop.panel)
        self.assertEqual(self.desktop.window.state(), "normal")
        self.assertFalse(self.desktop.hovering)

    def test_store_root_honors_environment_override(self) -> None:
        import os

        previous = os.environ.get("TOUTOU_ENGLISH_HOME")
        os.environ["TOUTOU_ENGLISH_HOME"] = str(self.home)
        try:
            self.assertEqual(store_root(), self.home.resolve())
        finally:
            if previous is None:
                os.environ.pop("TOUTOU_ENGLISH_HOME", None)
            else:
                os.environ["TOUTOU_ENGLISH_HOME"] = previous


if __name__ == "__main__":
    unittest.main()
