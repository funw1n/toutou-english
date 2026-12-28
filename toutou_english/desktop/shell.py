"""桌面外壳：组合书库视图、透明阅读条与生命周期状态。"""
from __future__ import annotations

import tkinter as tk

from .. import APP_NAME
from ..books.vault import VolumeVault
from ..glossary.database import GlossaryReader
from ..glossary.probe import LexemeChooser
from ..options.model import Preferences
from .backdrop import BackdropCache
from .pointer_relay import PointerRelay
from .reading_surface import ReadingSurfaceMixin
from .shelf_view import ShelfViewMixin


class ToutouEnglishDesktop(ShelfViewMixin, ReadingSurfaceMixin):
    def __init__(self, window: tk.Tk, vault: VolumeVault, prefs: Preferences):
        self.window = window
        self.vault = vault
        self.prefs = prefs

        self.panel = None
        self.level: tk.Toplevel | None = None
        self.ink_canvas: tk.Canvas | None = None
        self.companion = None
        self.headline_type = None
        self.micro_type = None
        self.row_step = 24
        self.row_budget = 48
        self.rows_on_screen = 1

        self.bare_ink = False
        self.ink_color = "#000000"
        self.backdrop_cache = BackdropCache(self)
        self.flow_running = False
        self.flow_elapsed_ms = 0.0
        self.flow_mark = 0.0
        self.flow_job: str | None = None
        self.veiled = False
        self.hovering = False
        self.poll_job: str | None = None
        self.visible_opacity = 0.86
        self.freeze_presence = False
        self.grab_anchor = None
        self.grab_shifted = False
        self.press_origin = None
        self.size_anchor = None
        self.reflow_job: str | None = None
        self.scroll_credit = 0.0
        self.last_scroll_tick = 0.0
        self.frame_x = 40
        self.frame_y = 40
        self.warned_write = False
        self.visibility_ceiling = 0.0
        self.ink_locked = False
        self.bridge_live = False
        self.hook_rect = None
        self.pointer_relay = PointerRelay(self)

        self.lexicon = GlossaryReader()
        self.word_chooser = LexemeChooser(self.lexicon)
        self.glossary_card = None

        self.window.title(f"{APP_NAME} · 悄悄把英语学进日常")
        self.window.geometry("1000x640")
        self.window.minsize(800, 500)
        self.window.protocol("WM_DELETE_WINDOW", self.shutdown)
        try:
            self.window.report_callback_exception = self._report_tk_error
        except Exception:
            pass
        self._dress_window()
        self._assemble_shelf()
        self.repaint_shelf()
