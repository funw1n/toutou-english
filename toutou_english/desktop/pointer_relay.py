"""Windows 色键透明窗口的鼠标消息桥。

透明像素不接收鼠标事件，因此仅当透明/幽灵阅读条在文字框内显示时，用
``WH_MOUSE_LL`` 捕获普通右键、Shift+右键与滚轮；所有动作只入队，由 Tk 的
常规轮询在主线程执行，钩子回调内不直接调用 Tk。
"""
from __future__ import annotations

from typing import Any, Callable

from .foundation import shift_pressed


class PointerRelay:
    def __init__(self, owner: Any):
        self.owner = owner
        self.handle: Any = None
        self._procedure: Any = None
        self._user32: Any = None
        self.swallow_release = False
        self.actions: list[Callable[[], Any]] = []
        self.fault = ""

    def install(self) -> None:
        import sys

        if not sys.platform.startswith("win") or self.handle is not None:
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

            class NativePoint(ctypes.Structure):
                _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

            class MouseBundle(ctypes.Structure):
                _fields_ = [
                    ("pt", NativePoint),
                    ("mouseData", wintypes.DWORD),
                    ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.c_void_p),
                ]

            callback_kind = ctypes.WINFUNCTYPE(
                ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t
            )
            user32.SetWindowsHookExW.restype = ctypes.c_void_p
            user32.SetWindowsHookExW.argtypes = [
                ctypes.c_int,
                callback_kind,
                ctypes.c_void_p,
                wintypes.DWORD,
            ]
            user32.CallNextHookEx.restype = ctypes.c_ssize_t
            user32.CallNextHookEx.argtypes = [
                ctypes.c_void_p,
                ctypes.c_int,
                ctypes.c_size_t,
                ctypes.c_ssize_t,
            ]
            user32.UnhookWindowsHookEx.restype = wintypes.BOOL
            user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
            kernel32.GetModuleHandleW.restype = ctypes.c_void_p

            def forward(code: int, message: Any, pointer: Any) -> int:
                try:
                    return int(user32.CallNextHookEx(self.handle, code, message, pointer))
                except Exception:
                    return 0

            def intercept(code: int, message: Any, pointer: Any) -> int:
                try:
                    if code < 0:
                        return forward(code, message, pointer)
                    route = self.owner
                    event = int(message)
                    if event == 0x0205 and self.swallow_release:
                        self.swallow_release = False
                        return 1
                    if event not in (0x0204, 0x020A):
                        return forward(code, message, pointer)
                    if (
                        not route.bridge_live
                        or route.panel is not None
                        or route.freeze_presence
                        or route.veiled
                        or not route.hovering
                    ):
                        return forward(code, message, pointer)
                    region = route.hook_rect
                    if region is None:
                        return forward(code, message, pointer)
                    bundle = ctypes.cast(pointer, ctypes.POINTER(MouseBundle)).contents
                    cursor_x, cursor_y = int(bundle.pt.x), int(bundle.pt.y)
                    left, top, width, height = region
                    if not (left <= cursor_x < left + width and top <= cursor_y < top + height):
                        return forward(code, message, pointer)
                    if event == 0x0204:
                        if shift_pressed():
                            self.swallow_release = True
                            self.actions.append(route.open_tuning_panel)
                            return 1
                        if route.prefs.dock.right_click_turns:
                            self.swallow_release = True
                            self.actions.append(lambda: route.turn_page(True))
                            return 1
                        return forward(code, message, pointer)
                    raw = (int(bundle.mouseData) >> 16) & 0xFFFF
                    delta = raw - 0x10000 if raw >= 0x8000 else raw
                    if delta:
                        self.actions.append(lambda value=delta: route.relay_scroll(value))
                        return 1
                    return forward(code, message, pointer)
                except Exception:
                    return forward(code, message, pointer)

            callback = callback_kind(intercept)
            self._procedure = callback
            module = kernel32.GetModuleHandleW(None)
            handle = user32.SetWindowsHookExW(14, callback, module, 0)
            if not handle:
                error_code = ctypes.get_last_error()
                self.handle = None
                self._procedure = None
                self.fault = f"SetWindowsHookExW failed err={error_code}"
                return
            self.handle = handle
            self._user32 = user32
        except Exception as exc:
            self.handle = None
            self._procedure = None
            self._user32 = None
            self.fault = repr(exc)

    def uninstall(self) -> None:
        if self.handle and self._user32 is not None:
            try:
                self._user32.UnhookWindowsHookEx(self.handle)
            except Exception:
                pass
        self.handle = None
        self._procedure = None
        self._user32 = None

    def reset_queue(self) -> None:
        self.swallow_release = False
        self.actions.clear()

    def run_pending(self) -> None:
        if not self.actions:
            return
        queued, self.actions = self.actions, []
        for action in queued:
            try:
                action()
            except Exception:
                pass
