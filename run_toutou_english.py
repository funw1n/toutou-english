#!/usr/bin/env python3
"""免安装启动脚本：python run_toutou_english.py [gui|list|import ...]"""
from toutou_english.console import entrypoint

if __name__ == "__main__":
    raise SystemExit(entrypoint())
