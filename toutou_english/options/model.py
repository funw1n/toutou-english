"""偏好设置的数据模型、颜色工具与字段校验。"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field, fields
from typing import Any, TypeVar

from ..runtime.locations import preferred_face

_COLOR_PATTERN = re.compile(r"^#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")
_NAMED_COLORS = {"white": "#FFFFFF", "black": "#000000"}
_FIT_MODES = {"contain", "cover", "fill", "center"}
_ANCHORS = {"left", "middle", "right"}
T = TypeVar("T")


def limit_number(value: Any, low: float, high: float, *, fallback: float = 0.0) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        numeric = float(fallback)
    if numeric != numeric:  # NaN
        numeric = float(fallback)
    return max(low, min(high, numeric))


def sanitize_color(value: Any, fallback: str = "#000000") -> str:
    """把 ``#RRGGBB`` / ``#RGB`` / 基础色名规范成 Tk 可接受的十六进制颜色。"""
    if not isinstance(value, str):
        return fallback
    token = value.strip()
    lowered = token.lower()
    if lowered in _NAMED_COLORS:
        return _NAMED_COLORS[lowered]
    match = _COLOR_PATTERN.match(token)
    if not match:
        return fallback
    digits = match.group(1)
    if len(digits) == 3:
        digits = "".join(part * 2 for part in digits)
    return "#" + digits.upper()


def tone_channels(color: str) -> tuple[int, int, int]:
    normalized = sanitize_color(color)
    return int(normalized[1:3], 16), int(normalized[3:5], 16), int(normalized[5:7], 16)


def mix_tone(ink: str, wash: str, alpha: float) -> str:
    """按 alpha 将前景墨色混合到背景底色上，得到不透明显示色。"""
    amount = limit_number(alpha, 0.0, 1.0)
    ir, ig, ib = tone_channels(ink)
    wr, wg, wb = tone_channels(wash)
    red = round(ir * amount + wr * (1.0 - amount))
    green = round(ig * amount + wg * (1.0 - amount))
    blue = round(ib * amount + wb * (1.0 - amount))
    return f"#{red:02X}{green:02X}{blue:02X}"


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@dataclass(slots=True)
class CanvasAppearance:
    font_face: str = field(default_factory=preferred_face)
    font_pt: int = 16
    bold: bool = False
    italic: bool = False
    leading_px: int = 4
    width_px: int = 520
    height_px: int = 104
    wash_hex: str = "#FFFFFF"
    wash_opacity: float = 0.86
    clear_wash: bool = False
    ink_hex: str = "#111827"
    ink_opacity: float = 1.0
    backdrop: str | None = None
    backdrop_fit: str = "contain"
    pad_left: int = 12
    pad_top: int = 6
    pad_right: int = 12
    pad_bottom: int = 6
    anchor: str = "middle"
    pos_x: int | None = None
    pos_y: int | None = None

    def tidy(self) -> "CanvasAppearance":
        fallback_face = preferred_face()
        self.font_face = str(self.font_face or fallback_face).strip() or fallback_face
        self.font_pt = int(limit_number(self.font_pt, 6, 120, fallback=16))
        self.bold = _truthy(self.bold)
        self.italic = _truthy(self.italic)
        self.leading_px = int(limit_number(self.leading_px, 0, 160, fallback=4))
        self.width_px = int(limit_number(self.width_px, 160, 4000, fallback=520))
        self.height_px = int(limit_number(self.height_px, 24, 3000, fallback=104))
        self.wash_hex = sanitize_color(self.wash_hex, "#FFFFFF")
        self.wash_opacity = limit_number(self.wash_opacity, 0.01, 1.0, fallback=0.86)
        self.clear_wash = _truthy(self.clear_wash)
        self.ink_hex = sanitize_color(self.ink_hex, "#111827")
        self.ink_opacity = limit_number(self.ink_opacity, 0.05, 1.0, fallback=1.0)
        self.pad_left = int(limit_number(self.pad_left, 0, 1000, fallback=12))
        self.pad_top = int(limit_number(self.pad_top, 0, 1000, fallback=6))
        self.pad_right = int(limit_number(self.pad_right, 0, 1000, fallback=12))
        self.pad_bottom = int(limit_number(self.pad_bottom, 0, 1000, fallback=6))
        fit = str(self.backdrop_fit or "contain").lower()
        self.backdrop_fit = fit if fit in _FIT_MODES else "contain"
        placement = str(self.anchor or "middle").lower()
        if placement not in _ANCHORS:
            placement = "middle"
        self.anchor = placement
        self.pos_x = _optional_int(self.pos_x)
        self.pos_y = _optional_int(self.pos_y)
        if self.backdrop is not None:
            cleaned = str(self.backdrop).strip()
            self.backdrop = cleaned or None
        return self

    @property
    def bare_ink_mode(self) -> bool:
        """清除底色后只画文字；极低底纹透明度且无背景图也按此处理。"""
        return self.clear_wash or (self.wash_opacity <= 0.08 and not self.backdrop)


@dataclass(slots=True)
class DockRules:
    always_on_top: bool = True
    right_click_turns: bool = True
    advance_by_row: bool = True
    row_ceiling: int = 0

    def tidy(self) -> "DockRules":
        self.always_on_top = _truthy(self.always_on_top)
        self.right_click_turns = _truthy(self.right_click_turns)
        self.advance_by_row = _truthy(self.advance_by_row)
        try:
            ceiling = int(self.row_ceiling)
        except (TypeError, ValueError):
            ceiling = 0
        self.row_ceiling = ceiling if ceiling in {1, 2, 3, 4} else 0
        return self


@dataclass(slots=True)
class AutoFlow:
    dwell_ms: int = 15000

    def tidy(self) -> "AutoFlow":
        self.dwell_ms = int(limit_number(self.dwell_ms, 800, 3_600_000, fallback=15000))
        return self


@dataclass(slots=True)
class Preferences:
    format_version: int = 1
    canvas: CanvasAppearance = field(default_factory=CanvasAppearance)
    dock: DockRules = field(default_factory=DockRules)
    flow: AutoFlow = field(default_factory=AutoFlow)
    last_volume: str | None = None

    def tidy(self) -> "Preferences":
        self.format_version = 1
        if not isinstance(self.canvas, CanvasAppearance):
            self.canvas = CanvasAppearance()
        if not isinstance(self.dock, DockRules):
            self.dock = DockRules()
        if not isinstance(self.flow, AutoFlow):
            self.flow = AutoFlow()
        self.canvas.tidy()
        self.dock.tidy()
        self.flow.tidy()
        if self.last_volume:
            remembered = str(self.last_volume).strip()
            self.last_volume = remembered or None
        else:
            self.last_volume = None
        return self

    def as_mapping(self) -> dict[str, Any]:
        return {
            "format": "toutou_english.preferences/1",
            "canvas": asdict(self.canvas),
            "dock": asdict(self.dock),
            "auto": asdict(self.flow),
            "last_volume": self.last_volume,
        }

    @classmethod
    def from_mapping(cls, raw: Any) -> "Preferences":
        if not isinstance(raw, dict):
            return cls().tidy()
        return cls(
            format_version=1,
            canvas=_populate(CanvasAppearance, raw.get("canvas")),
            dock=_populate(DockRules, raw.get("dock")),
            flow=_populate(AutoFlow, raw.get("auto")),
            last_volume=raw.get("last_volume") if isinstance(raw.get("last_volume"), str) else None,
        ).tidy()


def _populate(kind: type[T], raw: Any) -> T:
    instance = kind()
    if not isinstance(raw, dict):
        return instance.tidy()  # type: ignore[attr-defined]
    allowed = {entry.name for entry in fields(kind)}
    for name, value in raw.items():
        if name in allowed:
            setattr(instance, name, value)
    return instance.tidy()  # type: ignore[attr-defined]
