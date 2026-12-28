"""图形界面启动入口与首次打开哪本书的决策。"""
from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from ..books.types import VolumeCard
from ..books.vault import VolumeVault
from ..options.store import read_preferences
from .shell import ToutouEnglishDesktop


def launch_desktop(
    *,
    query: str | None = None,
    manager_only: bool = False,
    home: str | Path | None = None,
    resume: bool = False,
) -> int:
    if sys.platform.startswith("win"):
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    vault = VolumeVault(Path(home).expanduser() if home else None)
    prefs = read_preferences(vault.root)
    try:
        window = tk.Tk()
    except tk.TclError as exc:
        print(f"无法创建 Tk 窗口：{exc}")
        print("请确认当前 Python 带 Tkinter（macOS 建议安装 python.org 官方包，或 brew install python-tk）。")
        return 2
    desktop = ToutouEnglishDesktop(window, vault, prefs)

    def reveal_initial() -> None:
        if query is None and (manager_only or not resume):
            desktop.open_library()
            return
        target: VolumeCard | None = None
        if query:
            try:
                target = vault.locate(query)
            except ValueError as exc:
                messagebox.showerror("无法打开书籍", str(exc), parent=window)
        if target is None:
            if prefs.last_volume:
                target = vault.card(prefs.last_volume)
            if target is None and len(vault.cards) == 1:
                target = vault.cards[0]
            if target is None and vault.cards and not query and not prefs.last_volume:
                target = max(vault.cards, key=lambda item: item.touched_at or item.ingested_at or "")
        if target is not None:
            desktop.present_volume(target)
        else:
            desktop.open_library()

    window.after(80, reveal_initial)
    window.mainloop()
    return 0
