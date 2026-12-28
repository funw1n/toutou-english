"""书库与排版使用的值对象。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SHELF_FORMAT = "toutou_english.shelf/1"
CURSOR_FORMAT = "toutou_english.cursor/1"


@dataclass(slots=True)
class VolumeCard:
    uid: str
    caption: str
    creator: str = ""
    origin_label: str = ""
    codec_label: str = ""
    glyphs: int = 0
    sections: int = 0
    ingested_at: str = ""
    touched_at: str = ""

    def as_record(self) -> dict[str, Any]:
        return {
            "uid": self.uid,
            "caption": self.caption,
            "creator": self.creator,
            "origin_label": self.origin_label,
            "codec_label": self.codec_label,
            "glyphs": int(self.glyphs),
            "sections": int(self.sections),
            "ingested_at": self.ingested_at,
            "touched_at": self.touched_at,
        }

    @classmethod
    def from_record(cls, raw: dict[str, Any]) -> "VolumeCard":
        return cls(
            uid=str(raw.get("uid", "")),
            caption=str(raw.get("caption", "未命名")),
            creator=str(raw.get("creator", "") or ""),
            origin_label=str(raw.get("origin_label", "") or ""),
            codec_label=str(raw.get("codec_label", "") or ""),
            glyphs=int(raw.get("glyphs", 0) or 0),
            sections=int(raw.get("sections", 0) or 0),
            ingested_at=str(raw.get("ingested_at", "") or ""),
            touched_at=str(raw.get("touched_at", "") or ""),
        )


@dataclass(frozen=True, slots=True)
class SectionMarker:
    caption: str
    first_at: int
    past_at: int

    @property
    def span(self) -> int:
        return max(0, self.past_at - self.first_at)


@dataclass(frozen=True, slots=True)
class PassageMatch:
    at: int
    glyphs: int
    excerpt: str


@dataclass(slots=True)
class TrailMark:
    """一次落点记录：位置、当时屏上的摘要、记录时间。"""

    at: int
    excerpt: str = ""
    stamp: str = ""

    def as_record(self) -> dict[str, Any]:
        return {"at": int(self.at), "excerpt": self.excerpt, "stamp": self.stamp}

    @classmethod
    def from_record(cls, raw: dict[str, Any]) -> "TrailMark":
        return cls(
            at=int(raw.get("at", 0) or 0),
            excerpt=str(raw.get("excerpt", "") or ""),
            stamp=str(raw.get("stamp", "") or ""),
        )


@dataclass(slots=True)
class CursorMemo:
    at: int = 0
    stamp: str = ""
    trail: list[TrailMark] = field(default_factory=list)

    def as_record(self) -> dict[str, Any]:
        return {
            "format": CURSOR_FORMAT,
            "position": int(self.at),
            "saved": self.stamp,
            "marks": [mark.as_record() for mark in self.trail],
        }

    @classmethod
    def from_record(cls, raw: dict[str, Any]) -> "CursorMemo":
        if not isinstance(raw, dict):
            return cls()
        rows = raw.get("marks") or []
        return cls(
            at=int(raw.get("position", 0) or 0),
            stamp=str(raw.get("saved", "") or ""),
            trail=[TrailMark.from_record(item) for item in rows if isinstance(item, dict)],
        )


@dataclass(frozen=True, slots=True)
class DisplayRow:
    """排好版的一行，区间指向规范化后的正文。"""

    fragment: str
    first_at: int
    past_at: int
    advance: int = 0
    block: int = 0


@dataclass(slots=True)
class IntakeOutcome:
    volume: VolumeCard
    added: bool
    notice: str = ""
