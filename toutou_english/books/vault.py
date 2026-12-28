"""本地卷宗仓库：保存正文、卷宗卡片与落点手记。"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from ..runtime.locations import store_root
from ..runtime.persistence import publish_text
from ..runtime.textcodec import canonical_breaks, decode_book_bytes
from .types import CursorMemo, IntakeOutcome, SHELF_FORMAT, VolumeCard
from .typography import map_sections


def stamp_now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def guess_creator(document: str) -> str:
    match = re.search(
        r"^[ \t\u3000]*作[ \t\u3000]*者[ \t\u3000]*[:：][ \t\u3000]*([^\r\n]{1,40})$",
        document[:6000],
        re.M,
    )
    if not match:
        return ""
    byline = re.sub(r"\s*(?:著|作品|小说)$", "", match.group(1).strip(" \t\u3000")).strip()
    return byline[:40]


class VolumeVault:
    def __init__(self, root: Path | None = None):
        self.root = Path(root).expanduser() if root else store_root()
        self.volumes_dir = self.root / "volumes"
        self.cursors_dir = self.root / "cursors"
        self.pictures_dir = self.root / "pictures"
        for folder in (self.root, self.volumes_dir, self.cursors_dir, self.pictures_dir):
            folder.mkdir(parents=True, exist_ok=True)
        self.index_file = self.root / "shelf.index.json"
        self.cards: list[VolumeCard] = self._read_index()

    def _read_index(self) -> list[VolumeCard]:
        if not self.index_file.exists():
            return []
        try:
            raw = json.loads(self.index_file.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return []
        if not isinstance(raw, dict) or raw.get("format") != SHELF_FORMAT:
            return []
        rows = raw.get("items")
        if not isinstance(rows, list):
            return []
        result: list[VolumeCard] = []
        used: set[str] = set()
        for item in rows:
            if not isinstance(item, dict) or not item.get("uid"):
                continue
            card = VolumeCard.from_record(item)
            if card.uid in used:
                continue
            used.add(card.uid)
            result.append(card)
        return result

    def _save_index(self) -> None:
        packet = {
            "format": SHELF_FORMAT,
            "count": len(self.cards),
            "items": [card.as_record() for card in self.cards],
        }
        publish_text(self.index_file, json.dumps(packet, ensure_ascii=False, indent=2) + "\n")

    def all_cards(self) -> list[VolumeCard]:
        return list(self.cards)

    def card(self, uid: str) -> VolumeCard | None:
        return next((item for item in self.cards if item.uid == uid), None)

    def locate(self, prompt: str) -> VolumeCard:
        query = (prompt or "").strip()
        if not query:
            raise ValueError("没有指定书籍")
        direct = self.card(query)
        if direct is not None:
            return direct
        exact = [item for item in self.cards if item.caption.casefold() == query.casefold()]
        if len(exact) == 1:
            return exact[0]
        partial = [item for item in self.cards if query.casefold() in item.caption.casefold()]
        if len(partial) == 1:
            return partial[0]
        if len(partial) > 1:
            sample = "、".join(item.caption for item in partial[:8])
            raise ValueError(f"书名不唯一：{sample}；请用卷宗编号精确指定")
        raise ValueError(f"书库里没有找到：{query}")

    def body_path(self, uid: str) -> Path:
        return self.volumes_dir / f"{uid}.utf8.txt"

    def cursor_path(self, uid: str) -> Path:
        return self.cursors_dir / f"{uid}.json"

    def register_file(
        self,
        source: str | Path,
        *,
        caption: str | None = None,
        creator: str | None = None,
    ) -> IntakeOutcome:
        incoming = Path(source).expanduser()
        if not incoming.is_file():
            raise FileNotFoundError(f"找不到 TXT 文件：{incoming}")
        wire = incoming.read_bytes()
        if len(wire) > 256 * 1024 * 1024:
            raise ValueError("单个 TXT 超过 256 MB，暂不支持")
        document, codec = decode_book_bytes(wire)
        document = canonical_breaks(document)
        if not document.strip():
            raise ValueError(f"文件没有可读正文：{incoming.name}")
        label = caption.strip() if caption and caption.strip() else incoming.stem
        return self._intake(
            document,
            caption=label,
            creator=creator,
            origin_label=incoming.name,
            codec_label=codec,
        )

    def register_text(
        self,
        document: str,
        *,
        caption: str,
        origin_label: str = "",
        codec_label: str = "utf-8",
        creator: str | None = None,
    ) -> IntakeOutcome:
        normalized = canonical_breaks(document)
        if not normalized.strip():
            raise ValueError("文本为空")
        return self._intake(
            normalized,
            caption=caption,
            creator=creator,
            origin_label=origin_label,
            codec_label=codec_label,
        )

    def _intake(
        self,
        document: str,
        *,
        caption: str,
        creator: str | None,
        origin_label: str,
        codec_label: str,
    ) -> IntakeOutcome:
        fingerprint = hashlib.sha256(document.encode("utf-8")).hexdigest()
        uid = "vr-" + fingerprint[:15]
        previous = self.card(uid)
        if previous is not None:
            return IntakeOutcome(previous, False, "相同内容已在书库中")
        moment = stamp_now()
        sections = map_sections(document)
        card = VolumeCard(
            uid=uid,
            caption=(caption.strip()[:200] if caption and caption.strip() else "未命名"),
            creator=(creator.strip() if creator is not None else guess_creator(document))[:80],
            origin_label=origin_label,
            codec_label=codec_label,
            glyphs=len(document),
            sections=len(sections),
            ingested_at=moment,
            touched_at=moment,
        )
        publish_text(self.body_path(uid), document)
        self.cards.append(card)
        self._save_index()
        notice = f"已收入书库：{card.glyphs:,} 字符 / {card.sections} 个章节"
        return IntakeOutcome(card, True, notice)

    def drop(self, uid: str) -> bool:
        before = len(self.cards)
        self.cards = [item for item in self.cards if item.uid != uid]
        if len(self.cards) == before:
            return False
        for path in (self.body_path(uid), self.cursor_path(uid)):
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        self._save_index()
        return True

    def body_text(self, volume: VolumeCard | str) -> str:
        uid = volume.uid if isinstance(volume, VolumeCard) else volume
        place = self.body_path(uid)
        if not place.exists():
            raise FileNotFoundError(f"卷宗正文文件丢失：{place}")
        return place.read_bytes().decode("utf-8")

    def reset_cursor(self, uid: str) -> None:
        self.write_cursor(uid, CursorMemo(at=0, stamp=stamp_now(), trail=[]))

    def cursor_for(self, uid: str) -> CursorMemo:
        place = self.cursor_path(uid)
        if not place.exists():
            return CursorMemo()
        try:
            raw = json.loads(place.read_text(encoding="utf-8"))
            memo = CursorMemo.from_record(raw)
            memo.trail = memo.trail[:5000]
            return memo
        except (OSError, ValueError, TypeError):
            return CursorMemo()

    def write_cursor(self, uid: str, memo: CursorMemo) -> None:
        publish_text(
            self.cursor_path(uid),
            json.dumps(memo.as_record(), ensure_ascii=False, indent=2) + "\n",
        )
        card = self.card(uid)
        if card is not None:
            card.touched_at = memo.stamp or stamp_now()
            self._save_index()

    def backup_into(self, destination: str | Path) -> Path:
        """把整个书库目录复制到空目录，便于手动备份。"""
        target = Path(destination)
        if target.exists() and any(target.iterdir()):
            raise FileExistsError(f"备份目标不是空目录：{target}")
        shutil.copytree(self.root, target, dirs_exist_ok=True)
        return target
