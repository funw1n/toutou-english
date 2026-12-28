"""独立、不抢焦点的释义浮卡。"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont

from .database import GlossaryHit, compact_senses

CARD_GAP = 8
VIEWPORT_PAD = 8
PAPER_HEX = "#FFFDF7"
RULE_HEX = "#D8D1C2"
SPINE_HEX = "#D97706"
HEADLINE_HEX = "#172033"
IPA_HEX = "#0F766E"
CAPTION_HEX = "#64748B"
SENSES_HEX = "#273244"


class GlossaryCard:
    """可复用的单张释义卡，由阅读器在第一次查词时按需创建。"""

    def __init__(
        self,
        master: tk.Misc,
        *,
        headline_face: str = "Segoe UI",
        detail_face: str = "Microsoft YaHei UI",
        wrap_px: int = 336,
    ):
        self.host_widget = master
        self.wrap_px = max(220, int(wrap_px))
        self.is_open = False

        self.popup_window = tk.Toplevel(master)
        self.popup_window.withdraw()
        self.popup_window.overrideredirect(True)
        self.popup_window.configure(bg=RULE_HEX, padx=0, pady=0)
        try:
            self.popup_window.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.popup_window.protocol("WM_DELETE_WINDOW", self.conceal)

        self.headline_type = tkfont.Font(root=self.popup_window, family=headline_face, size=15, weight="bold")
        self.ipa_type = tkfont.Font(root=self.popup_window, family=headline_face, size=10)
        self.small_type = tkfont.Font(root=self.popup_window, family=detail_face, size=9)
        self.body_type = tkfont.Font(root=self.popup_window, family=detail_face, size=11)

        self.paper_frame = tk.Frame(
            self.popup_window,
            bg=PAPER_HEX,
            highlightbackground=RULE_HEX,
            highlightthickness=1,
        )
        self.paper_frame.pack(fill="both", expand=True)
        tk.Frame(self.paper_frame, bg=SPINE_HEX, height=3).pack(fill="x")
        self.copy_area = tk.Frame(self.paper_frame, bg=PAPER_HEX)
        self.copy_area.pack(fill="both", expand=True, padx=16, pady=(10, 12))

        self.surface_var = tk.StringVar(value="")
        self.ipa_var = tk.StringVar(value="")
        self.definition_var = tk.StringVar(value="")
        self.root_var = tk.StringVar(value="")

        self.headline = tk.Label(
            self.copy_area,
            textvariable=self.surface_var,
            font=self.headline_type,
            fg=HEADLINE_HEX,
            bg=PAPER_HEX,
            anchor="w",
            justify="left",
            wraplength=self.wrap_px,
        )
        self.headline.pack(fill="x", anchor="w")
        self.ipa_line = tk.Label(
            self.copy_area,
            textvariable=self.ipa_var,
            font=self.ipa_type,
            fg=IPA_HEX,
            bg=PAPER_HEX,
            anchor="w",
            justify="left",
            wraplength=self.wrap_px,
        )
        self.ipa_line.pack(fill="x", anchor="w", pady=(1, 0))
        tk.Frame(self.copy_area, bg="#E9E1D2", height=1).pack(fill="x", pady=(8, 7))
        tk.Label(
            self.copy_area,
            text="中文意思",
            font=self.small_type,
            fg=CAPTION_HEX,
            bg=PAPER_HEX,
            anchor="w",
        ).pack(fill="x", anchor="w")
        self.senses_label = tk.Label(
            self.copy_area,
            textvariable=self.definition_var,
            font=self.body_type,
            fg=SENSES_HEX,
            bg=PAPER_HEX,
            anchor="w",
            justify="left",
            wraplength=self.wrap_px,
        )
        self.senses_label.pack(fill="x", anchor="w", pady=(2, 0))
        self.root_label = tk.Label(
            self.copy_area,
            textvariable=self.root_var,
            font=self.small_type,
            fg=CAPTION_HEX,
            bg=PAPER_HEX,
            anchor="w",
        )

    def _fill(self, surface: str, hit: GlossaryHit, fault: str = "") -> None:
        self.surface_var.set(surface or hit.asked or "")
        self.ipa_var.set(f"音标  {hit.ipa_label}")
        if hit.exists:
            self.definition_var.set(compact_senses(hit.senses) or "该词条暂无中文释义。")
        elif fault:
            self.definition_var.set("离线词库暂不可用。")
        else:
            self.definition_var.set("离线词库暂未收录该词。")
        if hit.derived_from_root:
            self.root_var.set(f"原形：{hit.root_word}")
            if not self.root_label.winfo_manager():
                self.root_label.pack(fill="x", anchor="w", pady=(6, 0))
        else:
            self.root_var.set("")
            if self.root_label.winfo_manager():
                self.root_label.pack_forget()

    def present(
        self,
        surface: str,
        hit: GlossaryHit,
        *,
        pointer_x: float,
        host_rect: tuple[int, int, int, int],
        screen_w: int | None = None,
        screen_h: int | None = None,
        fault: str = "",
    ) -> tuple[int, int, int, int]:
        """定位到阅读条外侧并显示，返回实际 ``(x, y, width, height)``。"""
        self._fill(surface, hit, fault)
        self.popup_window.update_idletasks()
        width = max(220, int(self.popup_window.winfo_reqwidth()))
        height = max(80, int(self.popup_window.winfo_reqheight()))
        available_w = int(screen_w or self.popup_window.winfo_screenwidth())
        available_h = int(screen_h or self.popup_window.winfo_screenheight())
        host_x, host_y, _host_w, host_h = host_rect

        right_bound = max(VIEWPORT_PAD, available_w - width - VIEWPORT_PAD)
        x = int(max(VIEWPORT_PAD, min(float(pointer_x) - 14.0, right_bound)))
        below = int(host_y) + int(host_h) + CARD_GAP
        above = int(host_y) - height - CARD_GAP
        if below + height <= available_h - VIEWPORT_PAD:
            y = below
        elif above >= VIEWPORT_PAD:
            y = above
        else:
            y = max(VIEWPORT_PAD, min(below, available_h - height - VIEWPORT_PAD))
        self.popup_window.geometry(f"{width}x{height}+{x}+{y}")
        self.popup_window.deiconify()
        self.popup_window.lift()
        self.is_open = True
        return x, y, width, height

    def conceal(self) -> None:
        if self.is_open:
            try:
                self.popup_window.withdraw()
            except tk.TclError:
                pass
        self.is_open = False

    def dispose(self) -> None:
        self.is_open = False
        try:
            self.popup_window.destroy()
        except tk.TclError:
            pass
