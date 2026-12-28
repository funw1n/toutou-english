"""偏好的 JSON 读写。"""
from __future__ import annotations

import json
from pathlib import Path

from ..runtime.locations import store_root
from ..runtime.persistence import publish_text
from .model import Preferences


def preferences_path(root: Path | None = None) -> Path:
    return (Path(root).expanduser() if root else store_root()) / "preferences.json"


def read_preferences(root: Path | None = None) -> Preferences:
    place = preferences_path(root)
    if not place.exists():
        return Preferences().tidy()
    try:
        raw = json.loads(place.read_text(encoding="utf-8"))
        return Preferences.from_mapping(raw)
    except (OSError, ValueError, TypeError):
        return Preferences().tidy()


def write_preferences(preferences: Preferences, root: Path | None = None) -> None:
    preferences.tidy()
    publish_text(
        preferences_path(root),
        json.dumps(preferences.as_mapping(), ensure_ascii=False, indent=2) + "\n",
    )
