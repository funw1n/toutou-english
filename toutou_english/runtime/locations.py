"""平台存储位置与默认字体选择。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from .. import APP_NAME


def store_root() -> Path:
    """返回当前用户的数据根目录；``TOUTOU_ENGLISH_HOME`` 可指定便携目录。"""
    chosen = os.environ.get("TOUTOU_ENGLISH_HOME")
    if chosen:
        return Path(chosen).expanduser().resolve()
    profile = Path.home()
    if sys.platform == "darwin":
        return profile / "Library" / "Application Support" / APP_NAME
    if sys.platform.startswith("win"):
        roaming = os.environ.get("APPDATA")
        return (Path(roaming) if roaming else profile / "AppData" / "Roaming") / APP_NAME
    data_home = os.environ.get("XDG_DATA_HOME")
    return (Path(data_home) if data_home else profile / ".local" / "share") / APP_NAME.lower()


def preferred_face() -> str:
    """各桌面系统上常见且适合中文排版的字体。"""
    if sys.platform == "darwin":
        return "PingFang SC"
    if sys.platform.startswith("win"):
        return "Microsoft YaHei UI"
    return "Noto Sans CJK SC"
