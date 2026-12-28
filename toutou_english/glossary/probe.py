"""点词所需的纯逻辑：词元切分、像素命中与选中/取消状态。"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Iterator

from .database import GlossaryHit, GlossaryReader

LEXEME_PATTERN = re.compile(r"[A-Za-z]+(?:['’\-][A-Za-z]+)*", re.ASCII)


@dataclass(frozen=True, slots=True)
class LexemeSlice:
    surface: str
    first_i: int
    past_i: int

    @property
    def lookup_form(self) -> str:
        return self.surface.replace("’", "'").casefold()


@dataclass(frozen=True, slots=True)
class GlossaryPick:
    """当前显示的选中词与词条结果。"""

    token_first: int
    token_past: int
    surface: str
    lookup_form: str
    hit: GlossaryHit

    @property
    def token_key(self) -> tuple[int, int]:
        return self.token_first, self.token_past


def iter_lexemes(fragment: str) -> Iterator[LexemeSlice]:
    for found in LEXEME_PATTERN.finditer(fragment):
        yield LexemeSlice(found.group(0), found.start(), found.end())


def lexeme_at_pixel(fragment: str, relative_x: float, measure: Callable[[str], float]) -> LexemeSlice | None:
    if relative_x < 0:
        return None
    for piece in iter_lexemes(fragment):
        left = float(measure(fragment[: piece.first_i]))
        right = float(measure(fragment[: piece.past_i]))
        if left <= relative_x < right:
            return piece
    return None


def anchored_origin(
    container_px: float,
    pad_left: float,
    pad_right: float,
    ink_px: float,
    anchor: str,
) -> float:
    if anchor == "left":
        return float(pad_left)
    if anchor == "right":
        return float(container_px - pad_right - ink_px)
    midpoint = (float(pad_left) + (float(container_px) - float(pad_right))) / 2.0
    return midpoint - float(ink_px) / 2.0


def slice_ink_interval(
    fragment: str,
    piece: LexemeSlice,
    measure: Callable[[str], float],
) -> tuple[float, float]:
    return float(measure(fragment[: piece.first_i])), float(measure(fragment[: piece.past_i]))


class LexemeChooser:
    """点一个新词切换卡片，再点同一处同一个词则取消。"""

    def __init__(self, glossary: GlossaryReader):
        self.glossary = glossary
        self.picked: GlossaryPick | None = None

    def choose(self, surface: str, token_first: int, token_past: int) -> GlossaryPick | None:
        if self.picked is not None and self.picked.token_key == (token_first, token_past):
            self.picked = None
            return None
        hit = self.glossary.lookup(surface)
        form = surface.replace("’", "'").casefold()
        self.picked = GlossaryPick(token_first, token_past, surface, form, hit)
        return self.picked

    def dismiss(self) -> None:
        self.picked = None
