#!/bin/bash
# macOS 双击启动脚本。首次使用前在终端执行：chmod +x 偷偷学英语.command
cd "$(dirname "$0")" || exit 1
if [ -x ".venv/bin/python" ]; then
  exec ".venv/bin/python" -m toutou_english "$@"
else
  exec python3 -m toutou_english "$@"
fi
