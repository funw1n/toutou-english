"""偷偷学英语：把英语藏进书页里的透明点词阅读器。

界面层只使用 Python 标准库（Tk）；词形还原与离线词库阅读逻辑均与界面解耦。
"""
from __future__ import annotations

__version__ = "1.4.0"
APP_NAME = "偷偷学英语"
APP_ID = "toutou_english"

__all__ = ["APP_ID", "APP_NAME", "__version__"]
