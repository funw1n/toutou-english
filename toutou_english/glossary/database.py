"""只读访问随包附带的 ECDICT 精简离线词库。"""
from __future__ import annotations

import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from pathlib import Path

SCHEMA_TAG = "toutou_english.glossary/1"
DEFAULT_GLOSSARY = Path(__file__).resolve().parents[1] / "assets" / "glossary.sqlite3"
_LEXEME_SHAPE = re.compile(r"[a-z]+(?:['\-][a-z]+)*")
_EXTRACT_SHAPE = re.compile(r"[A-Za-z]+(?:['\-][A-Za-z]+)*")


@dataclass(frozen=True, slots=True)
class GlossaryHit:
    asked: str
    exists: bool
    headword: str = ""
    ipa: str = ""
    senses: str = ""
    root_word: str = ""

    @property
    def ipa_label(self) -> str:
        return f"/{self.ipa}/" if self.ipa else "暂缺"

    @property
    def derived_from_root(self) -> bool:
        return self.exists and bool(self.root_word)


def _elide(phrase: str, width: int) -> str:
    if len(phrase) <= width:
        return phrase
    return phrase[: max(1, width - 1)].rstrip("，,；; ") + "…"


def compact_senses(raw: str, *, budget: int = 150, max_rows: int = 4) -> str:
    """只保留前几条常用义项，把释义卡限制在给定字符与行数预算内。"""
    lines = [re.sub(r"\s+", " ", row).strip() for row in (raw or "").splitlines()]
    lines = [row for row in lines if row]
    if not lines:
        return ""
    chosen: list[str] = []
    spent = 0
    clipped = False
    for row in lines:
        if len(chosen) >= max_rows or spent >= budget:
            clipped = True
            break
        room = budget - spent
        if len(row) > room:
            chosen.append(_elide(row, room))
            clipped = True
            break
        chosen.append(row)
        spent += len(row) + 1
    if clipped:
        last = chosen[-1]
        if not last.endswith("…"):
            last = last[:-1].rstrip("，,；; ") + "…" if len(last) >= 2 else "…"
            chosen[-1] = last
    return "\n".join(chosen)


def canonical_form(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text or "").strip()
    folded = folded.replace("’", "'").replace("‘", "'")
    found = _EXTRACT_SHAPE.search(folded)
    return found.group(0).casefold() if found else ""


def root_forms(surface: str) -> list[str]:
    """为未收录的规则变形给出一组按可能性排序的原形候选。"""
    word = surface.casefold()
    if not _LEXEME_SHAPE.fullmatch(word):
        return []
    guesses: list[str] = []

    def propose(candidate: str) -> None:
        if len(candidate) >= 2 and candidate != word and candidate not in guesses:
            guesses.append(candidate)

    if word.endswith("'s") and len(word) > 3:
        propose(word[:-2])
    elif word.endswith("s'") and len(word) > 3:
        propose(word[:-2])
    if "'" in word or "-" in word:
        return guesses

    if len(word) > 3 and word.endswith("ies"):
        propose(word[:-3] + "y")
    if len(word) > 4 and word.endswith("ves"):
        propose(word[:-3] + "f")
        propose(word[:-3] + "fe")
    if len(word) > 3 and word.endswith("es"):
        propose(word[:-2])
        propose(word[:-1])
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is", "ous")):
        propose(word[:-1])

    if len(word) > 4 and word.endswith("ied"):
        propose(word[:-3] + "y")
    if len(word) > 4 and word.endswith("ed"):
        stem = word[:-2]
        propose(stem)
        propose(word[:-1])
        if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in "lsz":
            propose(stem[:-1])

    if len(word) > 5 and word.endswith("ying"):
        propose(word[:-4] + "ie")
    if len(word) > 5 and word.endswith("ing"):
        stem = word[:-3]
        propose(stem)
        propose(stem + "e")
        if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in "lsz":
            propose(stem[:-1])

    if len(word) > 4 and word.endswith("ier"):
        propose(word[:-3] + "y")
    if len(word) > 5 and word.endswith("iest"):
        propose(word[:-4] + "y")
    if len(word) > 4 and word.endswith("er"):
        stem = word[:-2]
        propose(stem)
        propose(word[:-1])
        if len(stem) >= 3 and stem[-1] == stem[-2]:
            propose(stem[:-1])
    if len(word) > 5 and word.endswith("est"):
        stem = word[:-3]
        propose(stem)
        propose(word[:-2])
        if len(stem) >= 3 and stem[-1] == stem[-2]:
            propose(stem[:-1])

    if len(word) > 5 and word.endswith("ily"):
        propose(word[:-3] + "y")
    elif len(word) > 5 and word.endswith("ly"):
        propose(word[:-2])
        propose(word[:-2] + "e")
    return guesses


class GlossaryReader:
    """惰性打开的只读词库连接。"""

    def __init__(self, path: str | Path | None = None):
        self.db_path = Path(path) if path is not None else DEFAULT_GLOSSARY
        self._handle: sqlite3.Connection | None = None
        self._tried = False
        self.fault = ""

    def _connect(self) -> sqlite3.Connection | None:
        if self._tried:
            return self._handle
        self._tried = True
        try:
            if not self.db_path.is_file():
                self.fault = f"离线词库文件不存在：{self.db_path}"
                return None
            uri = self.db_path.resolve().as_uri() + "?mode=ro"
            handle = sqlite3.connect(uri, uri=True)
            handle.execute("PRAGMA query_only = ON")
            stamp = handle.execute("SELECT v FROM lexicon_info WHERE k='schema'").fetchone()
            if not stamp or str(stamp[0]) != SCHEMA_TAG:
                handle.close()
                self.fault = "离线词库版本不受支持"
                return None
            self._handle = handle
        except sqlite3.Error as exc:
            self._handle = None
            self.fault = f"无法打开离线词库：{exc}"
        return self._handle

    def close(self) -> None:
        if self._handle is not None:
            try:
                self._handle.close()
            except sqlite3.Error:
                pass
        self._handle = None
        self._tried = False

    def __enter__(self) -> "GlossaryReader":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def size(self) -> int:
        handle = self._connect()
        if handle is None:
            return 0
        try:
            row = handle.execute("SELECT v FROM lexicon_info WHERE k='entries'").fetchone()
            if row:
                return int(row[0])
            return int(handle.execute("SELECT count(*) FROM lexemes").fetchone()[0])
        except (sqlite3.Error, TypeError, ValueError):
            return 0

    def _fetch_row(self, key: str) -> tuple[str, str, str, str] | None:
        handle = self._connect()
        if handle is None:
            return None
        try:
            row = handle.execute(
                "SELECT lookup_key, headword, ipa, senses FROM lexemes WHERE lookup_key = ?",
                (key,),
            ).fetchone()
        except sqlite3.Error as exc:
            self.fault = f"离线词库查询失败：{exc}"
            return None
        return (str(row[0]), str(row[1]), str(row[2]), str(row[3])) if row else None

    def lookup(self, text: str) -> GlossaryHit:
        asked = (text or "").strip()
        key = canonical_form(asked)
        if not key:
            return GlossaryHit(asked or text or "", False)
        direct = self._fetch_row(key)
        if direct is not None:
            _key, headword, ipa, senses = direct
            if not ipa:
                for guess in root_forms(key):
                    relative = self._fetch_row(guess)
                    if relative is not None and relative[2]:
                        ipa = relative[2]
                        break
            return GlossaryHit(asked, True, headword, ipa, senses)
        for guess in root_forms(key):
            base = self._fetch_row(guess)
            if base is not None and base[3]:
                _key, headword, ipa, senses = base
                return GlossaryHit(asked, True, headword, ipa, senses, root_word=headword)
        return GlossaryHit(asked, False)
