"""TXT 的显示列宽、折行、章节定位与正文检索。"""
from __future__ import annotations

import bisect
import re
import unicodedata
from typing import Iterable, Iterator

from .types import DisplayRow, PassageMatch, SectionMarker

_ATOM_PATTERN = re.compile(r"[ \t\u3000]+|[A-Za-z0-9]+(?:['’\-_][A-Za-z0-9]+)*|.", re.S)
_NUMERALS = "零〇○一二两三四五六七八九十百千万亿0-9０-９"
_HEADING_SHAPE = re.compile(
    rf"^(?:"
    rf"第[{_NUMERALS}]{{1,10}}[章回节卷集部篇](?:$|[\s:：、.．·\-—_(（【\[].*|\S.{{0,28}}$)|"
    rf"(?:卷|篇|部)[{_NUMERALS}]{{1,10}}(?:$|[\s:：、.．·\-—].*)|"
    rf"(?:序章|序言|前言|楔子|引子|尾声|后记|终章|番外[0-9一二三四五六七八九十]*|目录|正文|附录)(?:$|[\s:：、.．·\-—].*)|"
    rf"(?:chapter|chap\.?|part|book)\s+(?:[0-9]+|[ivxlcdm]+)\b.*|"
    rf"[0-9０-９]{{1,4}}[、.．]\s*\S.{{0,40}}"
    rf")$",
    re.IGNORECASE,
)
_PROSE_BREAKS = frozenset("。！？!?；;，,")
_HUI_NARRATIVE_HEAD = frozenset("合答去来到应想顾头过家事话叫问说看听学复避忆味望归")


def cell_columns(unit: str) -> int:
    """一个字符占用的近似终端列数：全角 2，半角 1，组合符 0。"""
    if unit == "\t":
        return 4
    if unit in "\r\n":
        return 0
    if unicodedata.combining(unit):
        return 0
    category = unicodedata.category(unit)
    if category in {"Mn", "Me", "Cf"} or category.startswith("C"):
        return 0
    return 2 if unicodedata.east_asian_width(unit) in {"W", "F"} else 1


def measure_cells(sequence: str) -> int:
    return sum(cell_columns(unit) for unit in sequence)


def columns_from_pixels(usable_pixels: float, ideograph_pixels: float) -> int:
    """把像素宽度换算为以半角字符为单位的显示列数。"""
    wide = ideograph_pixels if ideograph_pixels > 0 else 16.0
    half_width = max(0.5, wide / 2.0)
    return max(4, int(usable_pixels / half_width))


def iter_blocks(document: str) -> Iterator[tuple[int, int, int]]:
    """产出非空段落的 ``(first_at, past_at, ordinal)``，两端不含空白和换行。"""
    cursor = 0
    ordinal = 0
    for raw_line in document.splitlines(keepends=True):
        bare = raw_line.rstrip("\r\n")
        left = len(bare) - len(bare.lstrip(" \t\u3000"))
        right = len(bare.rstrip(" \t\u3000"))
        if right > left:
            yield cursor + left, cursor + right, ordinal
            ordinal += 1
        cursor += len(raw_line)


def wrap_rows(document: str, columns: int = 48) -> list[DisplayRow]:
    """按显示列数排版并保留每个显示行对应的正文区间。"""
    limit = max(4, int(columns))
    result: list[DisplayRow] = []

    for block_first, block_past, block_no in iter_blocks(document):
        atoms: list[str] = []
        pending_first: int | None = None
        pending_cells = 0
        tail_past = block_first
        tail_cells = 0

        def flush() -> None:
            nonlocal atoms, pending_first, pending_cells, tail_past, tail_cells
            if pending_first is not None and tail_past > pending_first:
                source = document[pending_first:tail_past]
                result.append(
                    DisplayRow(
                        fragment=source.replace("\t", "    "),
                        first_at=pending_first,
                        past_at=tail_past,
                        advance=tail_cells,
                        block=block_no,
                    )
                )
            atoms = []
            pending_first = None
            pending_cells = 0
            tail_past = block_first
            tail_cells = 0

        for atom_match in _ATOM_PATTERN.finditer(document[block_first:block_past]):
            atom = atom_match.group(0)
            atom_first = block_first + atom_match.start()
            atom_past = block_first + atom_match.end()
            if atom.isspace():
                if pending_first is None:
                    continue
                atoms.append(atom)
                pending_cells += measure_cells(atom)
                continue
            width = measure_cells(atom)
            if width <= limit:
                if pending_first is not None and pending_cells + width > limit:
                    flush()
                if pending_first is None:
                    pending_first = atom_first
                atoms.append(atom)
                pending_cells += width
                tail_past = atom_past
                tail_cells = pending_cells
                continue
            if pending_first is not None:
                flush()
            for offset, unit in enumerate(atom):
                unit_width = cell_columns(unit)
                if pending_first is not None and pending_cells + unit_width > limit:
                    flush()
                if pending_first is None:
                    pending_first = atom_first + offset
                atoms.append(unit)
                pending_cells += unit_width
                tail_past = atom_first + offset + 1
                tail_cells = pending_cells
        flush()
    return result


def _banner_like(candidate: str) -> bool:
    if not candidate or len(candidate) > 80 or any(mark in candidate for mark in _PROSE_BREAKS):
        return False
    if not _HEADING_SHAPE.match(candidate):
        return False
    continuation = re.match(rf"^第[{_NUMERALS}]{{1,10}}回(.)", candidate)
    if continuation and continuation.group(1) in _HUI_NARRATIVE_HEAD:
        return False
    if candidate.lower().startswith(("chapter", "part", "book")) and len(candidate) > 60:
        return False
    return True


def map_sections(document: str) -> list[SectionMarker]:
    """扫描中文章回标题与常见英文 Chapter/Part 标题，返回连续区间。"""
    captions: list[tuple[int, str]] = []
    cursor = 0
    for piece in document.splitlines(keepends=True):
        raw = piece.rstrip("\r\n")
        trimmed = raw.strip(" \t\u3000")
        if _banner_like(trimmed):
            indent = len(raw) - len(raw.lstrip(" \t\u3000"))
            captions.append((cursor + indent, trimmed))
        cursor += len(piece)
    if not captions:
        return [SectionMarker("正文", 0, len(document))]

    output: list[SectionMarker] = []
    first_pos = captions[0][0]
    if first_pos > 0 and document[:first_pos].strip():
        output.append(SectionMarker("卷首", 0, first_pos))
    for index, (start, label) in enumerate(captions):
        stop = captions[index + 1][0] if index + 1 < len(captions) else len(document)
        if stop > start:
            output.append(SectionMarker(label, start, stop))
    return output or [SectionMarker("正文", 0, len(document))]


def section_covering(sections: list[SectionMarker], at: int) -> SectionMarker:
    if not sections:
        return SectionMarker("正文", 0, 0)
    origins = [mark.first_at for mark in sections]
    found = bisect.bisect_right(origins, max(0, at)) - 1
    return sections[max(0, found)]


def grep_passages(document: str, term: str, cap: int = 200) -> list[PassageMatch]:
    """大小写不敏感的子串检索，返回正文位置和短摘要。"""
    if not term or not term.strip() or not document:
        return []
    haystack = document.lower()
    needle = term.lower()
    ceiling = max(1, cap)
    found: list[PassageMatch] = []
    from_index = 0
    while len(found) < ceiling:
        hit = haystack.find(needle, from_index)
        if hit < 0:
            break
        left = max(0, hit - 24)
        right = min(len(document), hit + len(term) + 40)
        excerpt = re.sub(r"\s+", " ", document[left:right]).strip()
        if left > 0:
            excerpt = "…" + excerpt
        if right < len(document):
            excerpt += "…"
        found.append(PassageMatch(hit, len(term), excerpt))
        from_index = hit + max(1, len(needle))
        if from_index >= len(haystack):
            break
    return found


def row_excerpt(pieces: Iterable[str], limit: int = 64) -> str:
    """把一屏显示行压成可放进历史的单行摘要。"""
    items = [item.strip() for item in pieces if item and item.strip()]
    summary = re.sub(r"[ \t]+", " ", " ↵ ".join(items))
    if len(summary) > limit:
        summary = summary[: limit - 1] + "…"
    return summary
