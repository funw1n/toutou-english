"""书库层：卷宗元数据、TXT 排版与本地持久化。"""

from .types import (
    CursorMemo,
    DisplayRow,
    IntakeOutcome,
    PassageMatch,
    SectionMarker,
    TrailMark,
    VolumeCard,
)
from .typography import (
    columns_from_pixels,
    grep_passages,
    map_sections,
    wrap_rows,
)
from .vault import VolumeVault

__all__ = [
    "CursorMemo",
    "DisplayRow",
    "IntakeOutcome",
    "PassageMatch",
    "SectionMarker",
    "TrailMark",
    "VolumeCard",
    "VolumeVault",
    "columns_from_pixels",
    "grep_passages",
    "map_sections",
    "wrap_rows",
]
