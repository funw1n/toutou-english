"""阅读条背景图片的缩放、定位与缓存。"""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from typing import Any


class BackdropCache:
    def __init__(self, owner: Any):
        self.owner = owner
        self.photo: Any = None
        self.signature: tuple[Any, ...] | None = None
        self.offset = (0, 0)
        self.fault = ""

    def reset(self) -> None:
        self.photo = None
        self.signature = None

    def fetch(self, raw_path: str, width: int, height: int, fit: str) -> tuple[Any, int, int] | None:
        source = Path(raw_path).expanduser()
        if not source.exists():
            self.reset()
            self.fault = f"背景图不存在：{source}"
            return None
        try:
            info = source.stat()
            signature: tuple[Any, ...] = (
                str(source.resolve()),
                info.st_mtime_ns,
                info.st_size,
                width,
                height,
                fit,
            )
        except OSError:
            signature = (str(source), width, height, fit)
        if self.signature == signature and self.photo is not None:
            return self.photo, self.offset[0], self.offset[1]
        self.reset()
        try:
            from PIL import Image, ImageTk  # type: ignore

            picture = Image.open(source).convert("RGBA")
            original_w, original_h = picture.size
            if original_w <= 0 or original_h <= 0:
                return None
            if fit == "fill":
                target = (width, height)
                offset = (0, 0)
                scaled = picture.resize(target, Image.LANCZOS)
            elif fit == "contain":
                ratio = min(width / original_w, height / original_h)
                target = (max(1, int(original_w * ratio)), max(1, int(original_h * ratio)))
                offset = ((width - target[0]) // 2, (height - target[1]) // 2)
                scaled = picture.resize(target, Image.LANCZOS)
            elif fit == "cover":
                ratio = max(width / original_w, height / original_h)
                target = (max(1, int(original_w * ratio)), max(1, int(original_h * ratio)))
                scaled = picture.resize(target, Image.LANCZOS)
                crop_x = max(0, (target[0] - width) // 2)
                crop_y = max(0, (target[1] - height) // 2)
                scaled = scaled.crop((crop_x, crop_y, crop_x + width, crop_y + height))
                offset = (0, 0)
            else:
                offset = ((width - original_w) // 2, (height - original_h) // 2)
                scaled = picture
            photo = ImageTk.PhotoImage(scaled)
            self.photo = photo
            self.signature = signature
            self.offset = (offset[0], offset[1])
            return photo, offset[0], offset[1]
        except ImportError:
            try:
                photo = tk.PhotoImage(master=self.owner.level, file=str(source))
                self.photo = photo
                self.signature = signature
                self.offset = ((width - photo.width()) // 2, (height - photo.height()) // 2)
                return photo, self.offset[0], self.offset[1]
            except Exception as exc:
                self.fault = f"无法加载背景图（安装 Pillow 可支持 JPG 和拉伸）：{exc}"
                return None
        except Exception as exc:
            self.fault = f"背景图加载失败：{exc}"
            return None
