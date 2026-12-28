"""离线词典：只读数据库、词形候选、命中探针与释义卡片。"""

from .database import (
    GlossaryHit,
    GlossaryReader,
    compact_senses,
    root_forms,
)
from .probe import (
    GlossaryPick,
    LexemeChooser,
    LexemeSlice,
    anchored_origin,
    iter_lexemes,
    lexeme_at_pixel,
    slice_ink_interval,
)

__all__ = [
    "GlossaryHit",
    "GlossaryPick",
    "GlossaryReader",
    "LexemeChooser",
    "LexemeSlice",
    "anchored_origin",
    "compact_senses",
    "iter_lexemes",
    "lexeme_at_pixel",
    "root_forms",
    "slice_ink_interval",
]
