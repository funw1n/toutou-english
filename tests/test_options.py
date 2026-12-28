from __future__ import annotations

import unittest

from toutou_english.options import (
    CanvasAppearance,
    Preferences,
    mix_tone,
    read_preferences,
    sanitize_color,
    tone_channels,
    write_preferences,
)
from tests.support import erase, scratch


class PreferencesTests(unittest.TestCase):
    def test_roundtrip_and_validation(self) -> None:
        folder = scratch("prefs")
        self.addCleanup(erase, folder)
        prefs = Preferences()
        prefs.canvas.wash_opacity = 99
        prefs.canvas.font_pt = 2
        prefs.dock.row_ceiling = 42
        prefs.flow.dwell_ms = 1
        write_preferences(prefs, folder)
        loaded = read_preferences(folder)
        self.assertEqual(loaded.canvas.wash_opacity, 1.0)
        self.assertEqual(loaded.canvas.font_pt, 6)
        self.assertEqual(loaded.dock.row_ceiling, 0)
        self.assertEqual(loaded.flow.dwell_ms, 800)
        self.assertIsNone(loaded.last_volume)
        self.assertEqual(loaded.canvas.backdrop_fit, "contain")

    def test_corrupt_file_falls_back(self) -> None:
        folder = scratch("prefs_bad")
        self.addCleanup(erase, folder)
        (folder / "preferences.json").write_text("{not json", encoding="utf-8")
        loaded = read_preferences(folder)
        self.assertEqual(loaded.format_version, 1)
        self.assertEqual(loaded.canvas.width_px, 520)

    def test_wrong_shapes_and_values_are_sanitized(self) -> None:
        loaded = Preferences.from_mapping(
            {
                "canvas": {"font_pt": "oops", "anchor": "diagonal", "backdrop_fit": "warp"},
                "dock": {"row_ceiling": "many"},
                "auto": "not-a-mapping",
                "last_volume": 17,
            }
        )
        self.assertEqual(loaded.canvas.font_pt, 16)
        self.assertEqual(loaded.canvas.anchor, "middle")
        self.assertEqual(loaded.canvas.backdrop_fit, "contain")
        self.assertEqual(loaded.dock.row_ceiling, 0)
        self.assertEqual(loaded.flow.dwell_ms, 15000)
        self.assertIsNone(loaded.last_volume)

    def test_tone_mixing(self) -> None:
        self.assertEqual(mix_tone("#000000", "#FFFFFF", 0.5), "#808080")
        self.assertEqual(mix_tone("#112233", "#FFFFFF", 1.0), "#112233")
        self.assertEqual(mix_tone("#112233", "#FFFFFF", 0.0), "#FFFFFF")
        self.assertEqual(tone_channels("#0f0"), (0, 255, 0))
        self.assertEqual(sanitize_color("white"), "#FFFFFF")
        self.assertEqual(sanitize_color("invalid", "#123456"), "#123456")

    def test_bare_ink_mode_rules(self) -> None:
        style = CanvasAppearance(wash_opacity=0.01).tidy()
        self.assertTrue(style.bare_ink_mode)
        style.wash_opacity = 0.5
        self.assertFalse(style.bare_ink_mode)
        style.backdrop = "/tmp/background.png"
        style.wash_opacity = 0.01
        self.assertFalse(style.bare_ink_mode)
        explicit = CanvasAppearance(wash_opacity=0.86, clear_wash=True, backdrop="/tmp/background.png").tidy()
        self.assertTrue(explicit.clear_wash)
        self.assertTrue(explicit.bare_ink_mode)


if __name__ == "__main__":
    unittest.main()
