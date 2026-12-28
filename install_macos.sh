#!/bin/bash
# macOS 首次安装脚本。
set -e
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
if ! "$PY" -c 'import tkinter' >/dev/null 2>&1; then
  echo "当前 python3 没有 Tkinter。"
  echo "请先从 https://www.python.org/downloads/macos/ 安装官方 Python 3（自带 Tk），"
  echo "或执行：brew install python-tk"
  echo "然后重新运行本脚本。"
  exit 1
fi
"$PY" -m venv .venv
# Pillow 用于屏幕取色、背景图缩放及 JPG/WebP；缺失时阅读、查词与 PNG/GIF 背景仍可用。
".venv/bin/python" -m pip install "pillow>=10.0.0" || echo "提示：Pillow 未安装；核心阅读与查词可用，屏幕取色和图片缩放可稍后补装。"
echo
echo "安装完成。以后双击“偷偷学英语.command”，或运行："
echo "  .venv/bin/python -m toutou_english"
