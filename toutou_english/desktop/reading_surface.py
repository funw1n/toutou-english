"""透明置顶阅读条：排版绘制、显隐状态机、翻页、点词与窗口手势。"""
from __future__ import annotations

import sys
import time
import tkinter as tk
from tkinter import font as tkfont, messagebox
from typing import Any

from .. import APP_NAME
from ..books.types import VolumeCard
from ..books.typography import columns_from_pixels
from ..glossary.card import GlossaryCard
from ..glossary.probe import (
    GlossaryPick,
    LexemeSlice,
    anchored_origin,
    lexeme_at_pixel,
    slice_ink_interval,
)
from ..options.model import limit_number, mix_tone, tone_channels
from ..options.store import write_preferences
from ..reading.companion import ReadingCompanion
from .foundation import (
    CLICK_SLOP_PX,
    IS_MAC,
    LAUNCH_VISIBLE_SECONDS,
    choose_face,
    shift_pressed,
)


class ReadingSurfaceMixin:
    def _prepare_level(self) -> None:
        if self.level is not None and self.level.winfo_exists():
            return
        self.level = tk.Toplevel(self.window)
        self.level.withdraw()
        self.level.title(f"{APP_NAME} · 隐身阅读条")
        self.level.overrideredirect(True)
        self.level.protocol("WM_DELETE_WINDOW", self.shutdown)
        self.level.configure(bg="#FFFFFF")
        self.ink_canvas = tk.Canvas(self.level, highlightthickness=0, bd=0, bg="#FFFFFF")
        self.ink_canvas.pack(fill="both", expand=True)

        gestures = [
            ("<MouseWheel>", self._scroll_event),
            ("<Button-3>", self._secondary_click),
            ("<ButtonPress-1>", self._grip_down),
            ("<B1-Motion>", self._grip_move),
            ("<ButtonRelease-1>", self._grip_up),
        ]
        if IS_MAC:
            gestures.append(("<Button-2>", self._secondary_click))
        for sequence, handler in gestures:
            try:
                self.level.bind(sequence, handler)
            except tk.TclError:
                pass
        self._enable_gtk_wheel()

    def _enable_gtk_wheel(self) -> None:
        if self.ink_canvas is None or sys.platform.startswith(("win", "darwin")):
            return
        try:
            self.ink_canvas.bind("<Button-4>", lambda _event: self.turn_page(True))
            self.ink_canvas.bind("<Button-5>", lambda _event: self.turn_page(False))
        except tk.TclError:
            pass

    def present_volume(self, volume: VolumeCard) -> None:
        self._prepare_level()
        if self.level is None or self.ink_canvas is None:
            return
        if self.companion is None or self.companion.volume.uid != volume.uid:
            try:
                self.companion = ReadingCompanion(
                    self.vault,
                    volume,
                    columns=self.row_budget,
                    capacity=self.rows_on_screen,
                )
            except Exception as exc:
                messagebox.showerror("无法打开书籍", str(exc), parent=self.window)
                return
            self.flow_running = False
            self.flow_elapsed_ms = 0.0
            self.veiled = False
            self.hovering = False
            if self.panel is not None and self.panel.winfo_exists():
                self.panel.sync_reader_summary()

        style = self.prefs.canvas
        screen_width = self.level.winfo_screenwidth()
        self.frame_x = max(16, screen_width - style.width_px - 40)
        self.frame_y = 36
        style.pos_x = self.frame_x
        style.pos_y = self.frame_y
        self.visibility_ceiling = time.monotonic() + LAUNCH_VISIBLE_SECONDS
        self.ink_locked = False
        self.prefs.last_volume = volume.uid
        self._persist_preferences()
        self.window.withdraw()
        self._relayout()
        self.level.deiconify()
        self.bridge_live = True
        self.pointer_relay.install()
        try:
            if self.prefs.dock.always_on_top:
                self.level.attributes("-topmost", True)
            self.level.lift()
            self.level.update_idletasks()
            self.level.focus_force()
        except tk.TclError:
            pass
        self._poll_presence(reschedule=True)
        self._arm_flow()

    def _set_alpha(self, opacity: float) -> None:
        if self.level is None:
            return
        try:
            self.level.attributes("-alpha", limit_number(opacity, 0.0, 1.0))
        except tk.TclError:
            pass

    def _tuning_shown(self) -> bool:
        panel = self.panel
        if panel is None:
            return False
        try:
            return bool(panel.winfo_exists()) and panel.state() in {"normal", "zoomed"}
        except tk.TclError:
            return False

    def _poll_presence(self, reschedule: bool = True) -> None:
        if reschedule:
            self.poll_job = None
        if self.level is None or self.ink_canvas is None or not self.level.winfo_exists():
            return
        try:
            if self.level.state() == "withdrawn":
                return
            dialog_open = self._tuning_shown()
            launch_grace = time.monotonic() < self.visibility_ceiling
            pointer_x, pointer_y = self.level.winfo_pointerxy()
            frame_left, frame_top = self.level.winfo_rootx(), self.level.winfo_rooty()
            style = self.prefs.canvas
            self.hook_rect = (
                int(frame_left),
                int(frame_top),
                int(style.width_px),
                int(style.height_px),
            )
            pointer_in = (
                frame_left <= pointer_x < frame_left + style.width_px
                and frame_top <= pointer_y < frame_top + style.height_px
            )
            shift_down = shift_pressed() if pointer_in else False
            if self.freeze_presence or self.veiled:
                self.ink_locked = False
                visible = False
            elif dialog_open:
                if pointer_in and shift_down:
                    self.ink_locked = True
                elif not pointer_in:
                    self.ink_locked = False
                visible = True
            elif pointer_in:
                if shift_down:
                    self.ink_locked = True
                visible = self.ink_locked or launch_grace
            else:
                self.ink_locked = False
                visible = launch_grace
        except tk.TclError:
            visible = False
        if visible != self.hovering:
            self.hovering = visible
            if visible:
                self._paint_rows()
            else:
                self.dismiss_lookup()
                self.ink_canvas.delete("all")
                self._set_alpha(0.0)
        elif visible:
            self._set_alpha(self.visible_opacity)
        if reschedule and self.level is not None and self.level.winfo_exists():
            try:
                self.poll_job = self.level.after(50, self._poll_presence)
            except tk.TclError:
                self.poll_job = None
        self.pointer_relay.run_pending()

    def open_library(self) -> None:
        self.dismiss_lookup()
        self.flow_running = False
        self.hovering = False
        self.ink_locked = False
        self.bridge_live = False
        self.pointer_relay.reset_queue()
        if self.ink_canvas is not None:
            self.ink_canvas.delete("all")
        self._set_alpha(0.0)
        if self.flow_job is not None and self.level is not None:
            try:
                self.level.after_cancel(self.flow_job)
            except tk.TclError:
                pass
            self.flow_job = None
        if self.poll_job is not None and self.level is not None:
            try:
                self.level.after_cancel(self.poll_job)
            except tk.TclError:
                pass
            self.poll_job = None
        if self.companion is not None:
            try:
                self.companion.seal()
            except Exception:
                pass
        if self.level is not None and self.level.winfo_exists():
            self.level.withdraw()
        if self.panel is not None and self.panel.winfo_exists():
            try:
                self.panel.sync_reader_summary()
            except tk.TclError:
                pass
        self.window.deiconify()
        self.window.lift()
        self.repaint_shelf(select_uid=self.prefs.last_volume)
        try:
            self.window.focus_force()
        except tk.TclError:
            pass

    # -------------------------- 点词查义 --------------------------
    def _acquire_card(self) -> GlossaryCard | None:
        if self.glossary_card is not None:
            try:
                if self.glossary_card.popup_window.winfo_exists():
                    return self.glossary_card
            except tk.TclError:
                pass
            self.glossary_card = None
        if sys.platform.startswith("win"):
            wanted_headline, wanted_detail = "Segoe UI", "Microsoft YaHei UI"
        elif IS_MAC:
            wanted_headline = "Helvetica Neue"
            wanted_detail = self.prefs.canvas.font_face or "PingFang SC"
        else:
            wanted_headline = "DejaVu Sans"
            wanted_detail = self.prefs.canvas.font_face or "Noto Sans CJK SC"
        headline_face = choose_face(self.window, wanted_headline)
        detail_face = choose_face(self.window, wanted_detail)
        parent: tk.Misc = (
            self.level
            if self.level is not None and self.level.winfo_exists()
            else self.window
        )
        try:
            self.glossary_card = GlossaryCard(
                parent,
                headline_face=headline_face,
                detail_face=detail_face,
            )
        except tk.TclError:
            self.glossary_card = None
        return self.glossary_card

    def dismiss_lookup(self) -> None:
        self.word_chooser.dismiss()
        if self.glossary_card is not None:
            try:
                self.glossary_card.conceal()
            except tk.TclError:
                pass

    def _place_glossary_card(
        self,
        selection: GlossaryPick,
        row: Any,
        piece: LexemeSlice,
    ) -> None:
        if self.level is None or self.headline_type is None:
            return
        card = self._acquire_card()
        if card is None:
            return
        style = self.prefs.canvas
        try:
            ink_width = self.headline_type.measure(row.fragment)
            origin = anchored_origin(
                style.width_px,
                style.pad_left,
                style.pad_right,
                ink_width,
                style.anchor,
            )
            token_left, _token_right = slice_ink_interval(
                row.fragment,
                piece,
                self.headline_type.measure,
            )
            level_x = int(self.level.winfo_rootx())
            level_y = int(self.level.winfo_rooty())
            bounds = (level_x, level_y, int(style.width_px), int(style.height_px))
            card.present(
                selection.surface,
                selection.hit,
                pointer_x=level_x + origin + token_left,
                host_rect=bounds,
                fault=self.lexicon.fault,
            )
        except tk.TclError:
            self.dismiss_lookup()

    def _clicked_word(self, x: int, y: int) -> None:
        if (
            self.companion is None
            or self.ink_canvas is None
            or self.headline_type is None
            or not self.hovering
            or self.veiled
            or self.freeze_presence
        ):
            return
        style = self.prefs.canvas
        try:
            local_x, local_y = int(x), int(y)
        except (TypeError, ValueError):
            return
        if local_y < style.pad_top:
            return
        slot = int((local_y - style.pad_top) // max(1, self.row_step))
        displayed = self.companion.shown_rows()
        if not 0 <= slot < len(displayed):
            return
        row = displayed[slot]
        ink_width = self.headline_type.measure(row.fragment)
        origin = anchored_origin(
            style.width_px,
            style.pad_left,
            style.pad_right,
            ink_width,
            style.anchor,
        )
        piece = lexeme_at_pixel(row.fragment, float(local_x) - origin, self.headline_type.measure)
        if piece is None:
            return
        token_first = row.first_at + piece.first_i
        token_past = row.first_at + piece.past_i
        selected = self.word_chooser.choose(piece.surface, token_first, token_past)
        if selected is None:
            if self.glossary_card is not None:
                try:
                    self.glossary_card.conceal()
                except tk.TclError:
                    pass
            self._paint_rows()
            return
        self._paint_rows()
        self._place_glossary_card(selected, row, piece)

    def selection_palette(self) -> tuple[str, str]:
        try:
            red, green, blue = tone_channels(self.ink_color)
            luminance = 0.299 * red + 0.587 * green + 0.114 * blue
        except Exception:
            luminance = 0
        if luminance >= 155:
            return "#6D4C00", "#E2A93B"
        return "#FFE6A7", "#E0A800"

    # -------------------------- 排版与绘制 --------------------------
    def _relayout(self) -> None:
        self.reflow_job = None
        if self.companion is None or self.level is None or self.ink_canvas is None:
            return
        self.dismiss_lookup()
        style = self.prefs.canvas
        dock = self.prefs.dock
        face = choose_face(self.window, style.font_face)
        weight = "bold" if style.bold else "normal"
        slant = "italic" if style.italic else "roman"
        self.headline_type = tkfont.Font(
            root=self.level,
            family=face,
            size=style.font_pt,
            weight=weight,
            slant=slant,
        )
        self.micro_type = tkfont.Font(
            root=self.level,
            family=face,
            size=max(8, style.font_pt - 5),
            weight="normal",
            slant="roman",
        )
        try:
            line_span = int(self.headline_type.metrics("linespace") or style.font_pt + 2)
            wide_px = float(self.headline_type.measure("中") or style.font_pt)
        except tk.TclError:
            line_span, wide_px = style.font_pt + 3, float(style.font_pt)
        self.row_step = max(1, line_span + style.leading_px)
        width, height = style.width_px, style.height_px
        usable_w = max(16, width - style.pad_left - style.pad_right)
        usable_h = max(12, height - style.pad_top - style.pad_bottom)
        self.row_budget = columns_from_pixels(usable_w, wide_px)
        fitting_rows = max(1, usable_h // max(1, self.row_step))
        ceiling = dock.row_ceiling
        self.rows_on_screen = fitting_rows if ceiling == 0 else max(1, min(ceiling, fitting_rows))
        self.companion.reshape(self.row_budget, self.rows_on_screen)
        self.level.geometry(f"{width}x{height}+{self.frame_x}+{self.frame_y}")
        self.ink_canvas.configure(width=width, height=height)
        self._restyle_surface()
        self._paint_rows()

    def _queue_reflow(self) -> None:
        if self.reflow_job is not None and self.level is not None:
            try:
                self.level.after_cancel(self.reflow_job)
            except tk.TclError:
                pass
        if self.level is not None:
            self.reflow_job = self.level.after(120, self._relayout)

    def _restyle_surface(self) -> None:
        if self.level is None or self.ink_canvas is None:
            return
        style = self.prefs.canvas
        dock = self.prefs.dock
        try:
            self.level.overrideredirect(True)
            self.level.attributes("-topmost", bool(dock.always_on_top))
        except tk.TclError:
            pass

        ink, wash = style.ink_hex, style.wash_hex
        bare = False
        displayed_ink = ink
        opacity = style.wash_opacity
        platform = sys.platform

        if style.bare_ink_mode and platform.startswith("win"):
            red, green, blue = tone_channels(ink)
            luminance = 0.299 * red + 0.587 * green + 0.114 * blue
            chroma_key = "#FEFDFC" if luminance < 128 else "#010203"
            try:
                self.ink_canvas.configure(bg=chroma_key)
                self.level.configure(bg=chroma_key)
                self.level.attributes("-transparentcolor", chroma_key)
                opacity = limit_number(max(style.ink_opacity, 0.10), 0.05, 1.0)
                self.level.attributes("-alpha", opacity)
                bare = True
                displayed_ink = ink
            except tk.TclError:
                bare = False
        elif style.bare_ink_mode and platform == "darwin":
            try:
                self.level.configure(bg="systemTransparent")
                self.ink_canvas.configure(bg="systemTransparent")
                self.level.attributes("-transparent", True)
                opacity = limit_number(max(style.ink_opacity, 0.10), 0.05, 1.0)
                self.level.attributes("-alpha", opacity)
                bare = True
                displayed_ink = ink
            except tk.TclError:
                bare = False

        if not bare:
            try:
                if platform.startswith("win"):
                    self.level.attributes("-transparentcolor", "")
                elif platform == "darwin":
                    self.level.attributes("-transparent", False)
            except tk.TclError:
                pass
            try:
                self.level.configure(bg=wash)
                self.ink_canvas.configure(bg=wash)
            except tk.TclError:
                pass
            opacity = style.wash_opacity
            if style.bare_ink_mode:
                opacity = max(opacity, 0.80)
            try:
                self.level.attributes("-alpha", limit_number(opacity, 0.03, 1.0))
            except tk.TclError:
                pass
            displayed_ink = mix_tone(ink, wash, style.ink_opacity)

        self.bare_ink = bare
        self.ink_color = displayed_ink
        self.visible_opacity = limit_number(opacity, 0.05, 1.0)
        if self.hovering and not self.veiled and not self.freeze_presence:
            self._set_alpha(self.visible_opacity)
        else:
            self._set_alpha(0.0)

    def _paint_rows(self) -> None:
        if self.ink_canvas is None or self.level is None or self.companion is None:
            return
        canvas = self.ink_canvas
        style = self.prefs.canvas
        width, height = style.width_px, style.height_px
        canvas.delete("all")
        if not self.hovering or self.veiled or self.freeze_presence:
            self.dismiss_lookup()
            self._set_alpha(0.0)
            return
        backdrop = None
        if style.backdrop and not style.clear_wash:
            backdrop = self.backdrop_cache.fetch(style.backdrop, width, height, style.backdrop_fit)
        if backdrop is not None:
            picture, image_x, image_y = backdrop
            canvas.create_image(image_x, image_y, image=picture, anchor="nw", tags=("backdrop",))

        displayed = self.companion.shown_rows()
        centered_x = (style.pad_left + (width - style.pad_right)) / 2.0
        selected = self.word_chooser.picked
        mark_fill, mark_outline = (
            self.selection_palette() if selected is not None else ("", "")
        )
        for slot, row in enumerate(displayed):
            y = style.pad_top + slot * self.row_step
            if selected is not None and self.headline_type is not None:
                local_first = selected.token_first - row.first_at
                local_past = selected.token_past - row.first_at
                if 0 <= local_first < local_past <= len(row.fragment):
                    ink_width = self.headline_type.measure(row.fragment)
                    origin = anchored_origin(
                        width,
                        style.pad_left,
                        style.pad_right,
                        ink_width,
                        style.anchor,
                    )
                    left = origin + self.headline_type.measure(row.fragment[:local_first])
                    right = origin + self.headline_type.measure(row.fragment[:local_past])
                    canvas.create_rectangle(
                        int(round(left)) - 2,
                        y + 1,
                        int(round(right)) + 2,
                        y + self.row_step - 2,
                        fill=mark_fill,
                        outline=mark_outline,
                        width=1,
                        tags=("lexeme-mark", f"slot{slot}"),
                    )
            if style.anchor == "left":
                canvas.create_text(
                    style.pad_left,
                    y,
                    text=row.fragment,
                    font=self.headline_type,
                    fill=self.ink_color,
                    anchor="nw",
                    tags=("glyph-row", f"slot{slot}"),
                )
            elif style.anchor == "right":
                canvas.create_text(
                    width - style.pad_right,
                    y,
                    text=row.fragment,
                    font=self.headline_type,
                    fill=self.ink_color,
                    anchor="ne",
                    tags=("glyph-row", f"slot{slot}"),
                )
            else:
                canvas.create_text(
                    centered_x,
                    y,
                    text=row.fragment,
                    font=self.headline_type,
                    fill=self.ink_color,
                    anchor="n",
                    tags=("glyph-row", f"slot{slot}"),
                )
        self._set_alpha(self.visible_opacity)

    # -------------------------- 翻页与滚轮 --------------------------
    def turn_page(self, forward: bool) -> bool:
        if self.companion is None:
            return False
        by_row = self.prefs.dock.advance_by_row
        moved = (
            self.companion.flip_forward(by_row)
            if forward
            else self.companion.flip_backward(by_row)
        )
        if moved:
            self.dismiss_lookup()
            self.flow_elapsed_ms = 0.0
            self.flow_mark = time.monotonic()
            if self.hovering and not self.veiled and not self.freeze_presence:
                self._paint_rows()
        return moved

    def _secondary_click(self, event: Any) -> str:
        if int(getattr(event, "state", 0) or 0) & 0x0001:
            self.open_tuning_panel()
            return "break"
        self._poll_presence(reschedule=False)
        if (
            self.prefs.dock.right_click_turns
            and self.hovering
            and not self._tuning_shown()
        ):
            self.turn_page(True)
        return "break"

    def _scroll_event(self, event: Any) -> str:
        self._poll_presence(reschedule=False)
        if not self.hovering or self._tuning_shown():
            return "break"
        now = time.monotonic()
        delta = float(getattr(event, "delta", 0) or 0)
        if sys.platform == "darwin" and abs(delta) <= 5:
            self.scroll_credit += delta
            if abs(self.scroll_credit) < 3.0:
                return "break"
            direction = self.scroll_credit
            self.scroll_credit = 0.0
        else:
            direction = delta
        if now - self.last_scroll_tick < 0.06:
            return "break"
        self.last_scroll_tick = now
        if direction > 0:
            self.turn_page(False)
        elif direction < 0:
            self.turn_page(True)
        return "break"

    def relay_scroll(self, delta: int) -> None:
        if not self.hovering or self._tuning_shown() or self.freeze_presence:
            return
        self.scroll_credit += float(delta)
        if abs(self.scroll_credit) < 120:
            return
        direction = self.scroll_credit
        self.scroll_credit = 0.0
        if direction > 0:
            self.turn_page(False)
        elif direction < 0:
            self.turn_page(True)

    # -------------------------- 自动翻页 --------------------------
    def toggle_flow(self) -> None:
        if self.companion is None:
            return
        self.flow_running = not self.flow_running
        self.flow_elapsed_ms = 0.0
        self.flow_mark = time.monotonic()
        if self.flow_running:
            self._arm_flow()
        if self.hovering and not self.veiled and not self.freeze_presence:
            self._paint_rows()

    def _arm_flow(self) -> None:
        if self.level is None:
            return
        if self.flow_job is not None:
            try:
                self.level.after_cancel(self.flow_job)
            except tk.TclError:
                pass
        self.flow_job = self.level.after(120, self._pump_flow)

    def _pump_flow(self) -> None:
        self.flow_job = None
        if self.level is None or not self.level.winfo_exists():
            return
        try:
            if self.level.state() == "withdrawn":
                return
        except tk.TclError:
            return
        running_now = (
            self.flow_running
            and self.companion is not None
            and self.hovering
            and not self._tuning_shown()
            and not self.veiled
            and not self.freeze_presence
        )
        if running_now:
            now = time.monotonic()
            if self.flow_mark <= 0:
                self.flow_mark = now
            elapsed = (now - self.flow_mark) * 1000.0
            self.flow_mark = now
            dwell = max(1, self.prefs.flow.dwell_ms)
            self.flow_elapsed_ms += elapsed
            if self.flow_elapsed_ms >= dwell:
                self.flow_elapsed_ms = 0.0
                moved = self.companion.flip_forward(self.prefs.dock.advance_by_row)
                if not moved:
                    self.flow_running = False
                else:
                    self.dismiss_lookup()
                    self._paint_rows()
        else:
            self.flow_elapsed_ms = 0.0
            self.flow_mark = time.monotonic()
        self._arm_flow()

    # -------------------------- 拖动与缩放 --------------------------
    def _grip_down(self, event: Any) -> None:
        if self.level is None:
            return
        style = self.prefs.canvas
        try:
            local_x, local_y = int(event.x), int(event.y)
        except (AttributeError, TypeError, ValueError):
            local_x = local_y = -1
        if (
            local_x >= style.width_px - 18
            and local_y >= style.height_px - 18
            and local_x >= 0
            and local_y >= 0
        ):
            self._begin_resize(event)
            return
        try:
            self.level.focus_force()
        except tk.TclError:
            pass
        self.press_origin = (local_x, local_y)
        self.grab_anchor = (
            event.x_root,
            event.y_root,
            self.level.winfo_x(),
            self.level.winfo_y(),
        )
        self.grab_shifted = False

    def _grip_move(self, event: Any) -> None:
        if self.level is None:
            return
        if self.size_anchor is not None:
            self._drag_resize(event)
            return
        if self.grab_anchor is None:
            return
        start_x, start_y, origin_x, origin_y = self.grab_anchor
        move_x = event.x_root - start_x
        move_y = event.y_root - start_y
        if not self.grab_shifted:
            if abs(move_x) < CLICK_SLOP_PX and abs(move_y) < CLICK_SLOP_PX:
                return
            self.grab_shifted = True
            had_lookup = self.word_chooser.picked is not None
            self.dismiss_lookup()
            if had_lookup and self.hovering and not self.veiled and not self.freeze_presence:
                self._paint_rows()
        next_x = max(0, origin_x + move_x)
        next_y = max(0, origin_y + move_y)
        self.frame_x, self.frame_y = next_x, next_y
        style = self.prefs.canvas
        self.level.geometry(f"{style.width_px}x{style.height_px}+{next_x}+{next_y}")

    def _grip_up(self, event: Any) -> None:
        if self.size_anchor is not None:
            self._finish_resize(event)
            return
        if self.grab_anchor is None:
            return
        self.grab_anchor = None
        shifted = self.grab_shifted
        self.grab_shifted = False
        press = self.press_origin
        self.press_origin = None
        if not shifted:
            click_x, click_y = (
                press if press is not None else (int(event.x), int(event.y))
            )
            self._clicked_word(int(click_x), int(click_y))
            return
        self.prefs.canvas.pos_x = self.frame_x
        self.prefs.canvas.pos_y = self.frame_y
        self._persist_preferences()

    def _begin_resize(self, event: Any) -> str:
        style = self.prefs.canvas
        had_lookup = self.word_chooser.picked is not None
        self.dismiss_lookup()
        if had_lookup and self.hovering and not self.veiled and not self.freeze_presence:
            self._paint_rows()
        self.size_anchor = (event.x_root, event.y_root, style.width_px, style.height_px)
        self.grab_anchor = None
        self.grab_shifted = False
        self.press_origin = None
        return "break"

    def _drag_resize(self, event: Any) -> str:
        if self.size_anchor is None or self.level is None:
            return "break"
        start_x, start_y, origin_w, origin_h = self.size_anchor
        style = self.prefs.canvas
        style.width_px = int(max(160, min(4000, origin_w + (event.x_root - start_x))))
        style.height_px = int(max(24, min(3000, origin_h + (event.y_root - start_y))))
        self.level.geometry(
            f"{style.width_px}x{style.height_px}+{self.frame_x}+{self.frame_y}"
        )
        self._queue_reflow()
        return "break"

    def _finish_resize(self, _event: Any) -> str:
        self.size_anchor = None
        if self.reflow_job is not None and self.level is not None:
            try:
                self.level.after_cancel(self.reflow_job)
            except tk.TclError:
                pass
            self.reflow_job = None
        self._relayout()
        self._persist_preferences()
        return "break"

    # -------------------------- 控制面板与生命周期 --------------------------
    def open_tuning_panel(self) -> None:
        self.dismiss_lookup()
        if self.panel is not None and self.panel.winfo_exists():
            self.panel.refresh_all()
            self.panel.deiconify()
            self.panel.lift()
            self.panel.focus_force()
            self._poll_presence(reschedule=False)
            return
        from .tuning_panel import TuningPanel

        self.panel = TuningPanel(self)
        self._poll_presence(reschedule=False)

    def _persist_preferences(self, *, parent: Any = None) -> bool:
        try:
            write_preferences(self.prefs, self.vault.root)
            return True
        except OSError as exc:
            if not self.warned_write:
                self.warned_write = True
                try:
                    messagebox.showwarning(
                        f"{APP_NAME} 无法保存设置",
                        "当前运行环境无法写入配置目录：\n"
                        f"{self.vault.root}\n\n"
                        "请确认程序位于有写入权限的位置，并检查该目录的权限。\n\n"
                        "本次设置在窗口内可能仍然生效，但退出后不会保留。\n"
                        f"原始错误：{exc}",
                        parent=parent or self.level or self.window,
                    )
                except tk.TclError:
                    pass
            return False

    def commit_tuning(self) -> bool:
        self.prefs.tidy()
        if not self._persist_preferences(parent=self.panel):
            return False
        if self.companion is not None and self.level is not None and self.level.winfo_exists():
            self._relayout()
        return True

    def seek_to(self, at: int) -> None:
        if self.companion is None:
            return
        self.dismiss_lookup()
        self.companion.seek(at)
        self.flow_elapsed_ms = 0.0
        self.flow_mark = time.monotonic()
        if self.hovering and not self.veiled and not self.freeze_presence:
            self._paint_rows()
        else:
            if self.ink_canvas is not None:
                self.ink_canvas.delete("all")
            self._set_alpha(0.0)
        if self.panel is not None and self.panel.winfo_exists():
            self.panel.refresh_all()

    def shutdown(self) -> None:
        self.pointer_relay.uninstall()
        self.dismiss_lookup()
        if self.panel is not None and self.panel.winfo_exists():
            try:
                self.panel.dismiss()
            except Exception:
                pass
        if self.level is not None and self.level.winfo_exists():
            for attribute in ("flow_job", "poll_job", "reflow_job"):
                job = getattr(self, attribute, None)
                if job is not None:
                    try:
                        self.level.after_cancel(job)
                    except tk.TclError:
                        pass
                    setattr(self, attribute, None)
        if self.glossary_card is not None:
            try:
                self.glossary_card.dispose()
            except Exception:
                pass
            self.glossary_card = None
        try:
            self.lexicon.close()
        except Exception:
            pass
        try:
            if self.companion is not None:
                self.companion.seal()
        except Exception:
            pass
        try:
            write_preferences(self.prefs, self.vault.root)
        except Exception:
            pass
        try:
            self.window.destroy()
        except Exception:
            pass

    def _report_tk_error(self, exc_type: Any, exc: Any, trace: Any) -> None:
        try:
            messagebox.showerror(
                f"{APP_NAME} 发生错误",
                f"{exc_type.__name__}: {exc}",
                parent=self.level or self.window,
            )
        except Exception:
            import traceback

            traceback.print_exception(exc_type, exc, trace)
