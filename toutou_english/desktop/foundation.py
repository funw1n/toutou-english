"""桌面端的平台常量、Shift 键探测与字体回退。"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import font as tkfont
from typing import Any

IS_MAC = sys.platform == "darwin"
FACE_FALLBACKS: dict[str, list[str]] = {
    "darwin": [
        "PingFang SC",
        "Hiragino Sans GB",
        "Heiti SC",
        "STHeiti",
        "Songti SC",
        "Arial Unicode MS",
        "Helvetica",
    ],
    "win32": ["Microsoft YaHei UI", "Microsoft YaHei", "SimSun", "Segoe UI"],
    "linux": ["Noto Sans CJK SC", "WenQuanYi Micro Hei", "Noto Sans", "DejaVu Sans"],
}
ROW_MODE_LABELS = [
    "1 · 单行（最多 1 行）",
    "2 · 双行（最多 2 行）",
    "3 · 三行（最多 3 行）",
    "4 · 四行（最多 4 行）",
    "自适应窗口高度",
]
LAUNCH_VISIBLE_SECONDS = 5.0
CLICK_SLOP_PX = 4
_X11_SHIFT_CACHE: dict[str, Any] = {"ready": False, "library": None, "display": None, "keycodes": []}


def shift_pressed() -> bool:
    """不要求阅读条持有键盘焦点即可判断 Shift 是否按下。"""
    if sys.platform.startswith("win"):
        try:
            import ctypes

            entry = ctypes.windll.user32
            return any(bool(entry.GetAsyncKeyState(code) & 0x8000) for code in (0x10, 0xA0, 0xA1))
        except Exception:
            return False
    if sys.platform == "darwin":
        try:
            import Quartz  # type: ignore

            flags = Quartz.CGEventSourceFlagsState(Quartz.kCGEventSourceStateHIDSystemState)
            return bool(flags & Quartz.kCGEventFlagMaskShift)
        except Exception:
            pass
        try:
            import ctypes

            candidates = (
                "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices",
                "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics",
            )
            for library_path in candidates:
                try:
                    bundle = ctypes.CDLL(library_path)
                    query = bundle.CGEventSourceFlagsState
                    query.argtypes = [ctypes.c_int32]
                    query.restype = ctypes.c_uint64
                    return bool(query(1) & 0x00020000)
                except Exception:
                    continue
        except Exception:
            pass
        return False
    if sys.platform.startswith("linux"):
        try:
            import ctypes

            if not _X11_SHIFT_CACHE["ready"]:
                _X11_SHIFT_CACHE["ready"] = True
                xlib = ctypes.CDLL("libX11.so.6")
                xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
                xlib.XOpenDisplay.restype = ctypes.c_void_p
                xlib.XStringToKeysym.argtypes = [ctypes.c_char_p]
                xlib.XStringToKeysym.restype = ctypes.c_ulong
                xlib.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
                xlib.XKeysymToKeycode.restype = ctypes.c_uint
                xlib.XQueryKeymap.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
                screen = xlib.XOpenDisplay(None)
                codes: list[int] = []
                if screen:
                    for symbol in (b"Shift_L", b"Shift_R"):
                        keycode = int(xlib.XKeysymToKeycode(screen, xlib.XStringToKeysym(symbol)))
                        if keycode:
                            codes.append(keycode)
                _X11_SHIFT_CACHE.update(library=xlib, display=screen, keycodes=codes)
            xlib = _X11_SHIFT_CACHE["library"]
            screen = _X11_SHIFT_CACHE["display"]
            codes = _X11_SHIFT_CACHE["keycodes"]
            if not xlib or not screen or not codes:
                return False
            bitmap = ctypes.create_string_buffer(32)
            xlib.XQueryKeymap(screen, bitmap)
            raw = bitmap.raw
            return any(raw[code // 8] & (1 << (code % 8)) for code in codes)
        except Exception:
            return False
    return False


def choose_face(root: tk.Misc, requested: str) -> str:
    """优先使用请求字体，否则回退到当前系统已有的中文字体。"""
    try:
        installed = tkfont.families(root)
    except tk.TclError:
        return requested
    index = {str(name).casefold(): str(name) for name in installed}
    ladder = [requested] + FACE_FALLBACKS.get(sys.platform, FACE_FALLBACKS["linux"])
    for candidate in ladder:
        if candidate and candidate.casefold() in index:
            return index[candidate.casefold()]
    try:
        return str(tkfont.nametofont("TkDefaultFont").actual("family"))
    except Exception:
        return requested or "TkDefaultFont"
