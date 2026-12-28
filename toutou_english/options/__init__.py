"""阅读外观、窗口行为与自动翻页偏好。"""

from .model import (
    AutoFlow,
    CanvasAppearance,
    DockRules,
    Preferences,
    mix_tone,
    sanitize_color,
    tone_channels,
)
from .store import preferences_path, read_preferences, write_preferences

__all__ = [
    "AutoFlow",
    "CanvasAppearance",
    "DockRules",
    "Preferences",
    "mix_tone",
    "preferences_path",
    "read_preferences",
    "sanitize_color",
    "tone_channels",
    "write_preferences",
]
