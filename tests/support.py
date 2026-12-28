"""临时目录放在项目内，便于在受限桌面环境中稳定运行测试。"""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path

SCRATCH_ROOT = Path(__file__).resolve().parent.parent / "_test_runs"


def scratch(label: str = "case") -> Path:
    SCRATCH_ROOT.mkdir(parents=True, exist_ok=True)
    folder = SCRATCH_ROOT / f"{label}_{uuid.uuid4().hex[:10]}"
    folder.mkdir(parents=True, exist_ok=False)
    return folder


def erase(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)
