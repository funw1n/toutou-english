"""把排版行切成可视窗口，并维护当前位置与阅读轨迹。"""
from __future__ import annotations

import bisect
from typing import TYPE_CHECKING

from ..books.types import CursorMemo, DisplayRow, PassageMatch, SectionMarker, TrailMark, VolumeCard
from ..books.typography import (
    grep_passages,
    map_sections,
    row_excerpt,
    section_covering,
    wrap_rows,
)
from ..books.vault import stamp_now

if TYPE_CHECKING:
    from ..books.vault import VolumeVault


class RowViewport:
    """以首行索引定位的显示窗口。"""

    def __init__(self, rows: list[DisplayRow]):
        self.rows = rows
        self.origins = [row.first_at for row in rows]
        self.anchor = 0
        self.capacity = 1

    @property
    def top_limit(self) -> int:
        return max(0, len(self.rows) - max(1, self.capacity))

    @property
    def at_origin(self) -> bool:
        return self.anchor <= 0

    @property
    def at_terminus(self) -> bool:
        return self.anchor >= self.top_limit

    def pin(self, index: int) -> None:
        self.anchor = max(0, min(int(index), self.top_limit))

    def center_on(self, at: int) -> None:
        if not self.rows:
            self.anchor = 0
            return
        located = bisect.bisect_right(self.origins, max(0, int(at))) - 1
        self.pin(max(0, located))

    def fit(self, capacity: int, at: int | None = None) -> None:
        reference = self.cursor_at() if at is None else at
        self.capacity = max(1, int(capacity))
        self.center_on(reference)

    def cursor_at(self) -> int:
        return self.rows[self.anchor].first_at if self.rows else 0

    def shown(self) -> list[DisplayRow]:
        if not self.rows:
            return []
        return self.rows[self.anchor : self.anchor + max(1, self.capacity)]

    def shown_past(self) -> int:
        window = self.shown()
        return window[-1].past_at if window else 0

    def advance(self, by_row: bool) -> bool:
        before = self.anchor
        stride = 1 if by_row else max(1, self.capacity)
        self.anchor = min(self.top_limit, self.anchor + stride)
        return self.anchor != before

    def rewind(self, by_row: bool) -> bool:
        before = self.anchor
        if by_row:
            self.anchor = max(0, self.anchor - 1)
        elif self.anchor <= 0:
            self.anchor = 0
        else:
            span = max(1, self.capacity)
            self.anchor = min(((self.anchor - 1) // span) * span, self.top_limit)
        return self.anchor != before


class ReadingCompanion:
    def __init__(
        self,
        vault: "VolumeVault",
        volume: VolumeCard,
        columns: int = 48,
        capacity: int = 1,
        max_trail: int = 5000,
    ):
        self.vault = vault
        self.volume = volume
        self.trail_cap = max(50, int(max_trail))
        self.stream = vault.body_text(volume)
        self.sections: list[SectionMarker] = map_sections(self.stream)
        self.columns = max(4, int(columns))
        self.rows: list[DisplayRow] = wrap_rows(self.stream, self.columns)
        self.viewport = RowViewport(self.rows)
        self.viewport.fit(capacity)
        self.memo: CursorMemo = vault.cursor_for(volume.uid)
        self.memo.at = max(0, min(len(self.stream), int(self.memo.at)))
        self.viewport.center_on(self.memo.at)
        self.memo.at = self.viewport.cursor_at()
        if not self.memo.trail:
            self._imprint()

    @property
    def capacity(self) -> int:
        return self.viewport.capacity

    def reshape(self, columns: int, capacity: int) -> None:
        anchor = self.viewport.cursor_at()
        next_columns = max(4, int(columns))
        next_capacity = max(1, int(capacity))
        if next_columns != self.columns or not self.rows:
            self.columns = next_columns
            self.rows = wrap_rows(self.stream, next_columns)
            self.viewport = RowViewport(self.rows)
        self.viewport.fit(next_capacity, at=anchor)

    def shown_rows(self) -> list[DisplayRow]:
        return self.viewport.shown()

    def shown_text(self) -> str:
        return "\n".join(row.fragment for row in self.shown_rows())

    @property
    def cursor_at(self) -> int:
        return self.viewport.cursor_at()

    @property
    def progress_pct(self) -> float:
        total = len(self.stream)
        if total <= 0:
            return 0.0
        return max(0.0, min(100.0, self.viewport.shown_past() / total * 100.0))

    def active_section(self) -> SectionMarker:
        return section_covering(self.sections, self.cursor_at)

    def digest_now(self) -> str:
        return row_excerpt(row.fragment for row in self.shown_rows())

    def _imprint(self) -> None:
        self.memo.at = self.cursor_at
        self.memo.stamp = stamp_now()
        mark = TrailMark(at=self.memo.at, excerpt=self.digest_now(), stamp=self.memo.stamp)
        if not self.memo.trail or self.memo.trail[0].at != mark.at:
            self.memo.trail.insert(0, mark)
            del self.memo.trail[self.trail_cap :]
        else:
            self.memo.trail[0] = mark
        self.vault.write_cursor(self.volume.uid, self.memo)

    def flip_forward(self, by_row: bool) -> bool:
        moved = self.viewport.advance(by_row)
        if moved:
            self._imprint()
        return moved

    def flip_backward(self, by_row: bool) -> bool:
        moved = self.viewport.rewind(by_row)
        if moved:
            self._imprint()
        return moved

    def seek(self, at: int, *, record: bool = True) -> bool:
        target = max(0, min(len(self.stream), int(at)))
        before = self.cursor_at
        self.viewport.center_on(target)
        after = self.cursor_at
        if record and (after != before or not self.memo.stamp):
            self._imprint()
        return after != before

    def seek_section(self, index: int) -> bool:
        if not self.sections:
            return False
        chosen = max(0, min(len(self.sections) - 1, int(index)))
        return self.seek(self.sections[chosen].first_at)

    def seek_trail(self, index: int) -> bool:
        if 0 <= index < len(self.memo.trail):
            return self.seek(self.memo.trail[index].at)
        return False

    def query(self, term: str, cap: int = 200) -> list[PassageMatch]:
        return grep_passages(self.stream, term, cap=cap)

    def seal(self) -> None:
        self.memo.at = self.cursor_at
        self.memo.stamp = stamp_now()
        self.vault.write_cursor(self.volume.uid, self.memo)
