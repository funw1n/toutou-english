"""从开源 ECDICT CSV 生成 偷偷学英语 的离线英汉词库。

用法（在项目根目录）::

    python tools/export_glossary.py /path/to/ecdict.csv toutou_english/assets/glossary.sqlite3

生成的是适合阅读查词的精选子集，而非上游全量数据：考试/词频/词典标记词、
高频词的常见屈折变化、带内部连字符或撇号的常用词，以及同时有中文释义和
音标的小写词条。输出为只读使用的 SQLite 数据库，上游 MIT 许可随包附带。
"""
from __future__ import annotations

import argparse
import csv
import re
import sqlite3
import unicodedata
from pathlib import Path

SCHEMA_TAG = "toutou_english.glossary/1"
LEXEME_TEXT = re.compile(r"[A-Za-z]+(?:['’\-][A-Za-z]+)*\Z")
RUN_OF_SPACES = re.compile(r"[ \t]+")


def as_count(value: str) -> int:
    try:
        return int(str(value).strip() or 0)
    except ValueError:
        return 0


def normalize_gloss(raw: str) -> str:
    """把上游字面量 ``\\n`` 转为换行，去掉重复的标签行。"""
    body = (
        raw.replace("\\r\\n", "\n")
        .replace("\\n", "\n")
        .replace("\\r", "\n")
        .replace("\r\n", "\n")
    )
    rows: list[str] = []
    seen: set[str] = set()
    for item in body.splitlines():
        cleaned = RUN_OF_SPACES.sub(" ", item).strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            rows.append(cleaned)
    everyday = [row for row in rows if not row.startswith("[")]
    return "\n".join(everyday if everyday else rows)


def normalize_ipa(raw: str) -> str:
    """将上游旧式/混杂记音统一为较干净的 IPA；不可靠条目视为缺失。"""
    phrase = raw.strip().strip("/[]")
    if not phrase:
        return ""
    phrase = unicodedata.normalize("NFC", phrase.replace("’", "'"))
    swaps = (
        ("ә", "ə"),
        ("є", "ɛ"),
        ("ε", "ɛ"),
        ("ˊ", "ˈ"),
        ("^", "ɡ"),
        ("‑", "-"),
        ("（", "("),
        ("）", ")"),
        ("；", ";"),
        ("，", ", "),
        ("(?@)", " "),
    )
    for source, replacement in swaps:
        phrase = phrase.replace(source, replacement)
    phrase = phrase.replace(":", "ː").replace("'", "ˈ")
    phrase = re.sub(r"\\+ː", "ɜː", phrase)
    phrase = phrase.replace("=", " ").replace("/", "; ")
    phrase = re.sub(r"\s+", " ", phrase).strip()
    phrase = re.sub(r"[;,]\s+", "; ", phrase)
    phrase = re.sub(r"\.\s+", "; ", phrase)
    phrase = re.sub(r"[.,](?=-)", "; ", phrase)
    phrase = re.sub(r"[.,](?=\S)", "ˌ", phrase)
    phrase = re.sub(r"[.,]+", "; ", phrase)
    phrase = re.sub(r"\s*;\s*", "; ", phrase).strip(" ;")
    phrase = re.sub(r"\s+", " ", phrase).strip()
    if not phrase:
        return ""

    allowed = set(" ˈˌː.() -;/")
    for unit in phrase:
        if unit in allowed or unit in "θβχ":
            continue
        if unit.isalpha() and "LATIN" in unicodedata.name(unit, ""):
            continue
        return ""
    return phrase


def lookup_form(word: str) -> str:
    return word.replace("’", "'").strip().casefold()


def read_catalog(csv_path: Path) -> dict[str, tuple[tuple[int, ...], str, str, str, str, str, int, int, str, str, str]]:
    """读取上游 CSV，按规范化键保留最合适的首词条。"""
    winner: dict[str, tuple[tuple[int, ...], str, str, str, str, str, int, int, str, str, str]] = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as source:
        for item in csv.DictReader(source):
            word = (item.get("word") or "").strip()
            if not LEXEME_TEXT.fullmatch(word):
                continue
            gloss = normalize_gloss(item.get("translation") or "")
            if not gloss:
                continue
            key = lookup_form(word)
            ipa = normalize_ipa(item.get("phonetic") or "")
            quality = (
                1 if word == key else 0,
                1 if ipa else 0,
                1 if (item.get("translation") or "").strip() else 0,
            )
            previous = winner.get(key)
            if previous is None or quality > previous[0]:
                winner[key] = (
                    quality,
                    word,
                    ipa,
                    gloss,
                    (item.get("tag") or "").strip(),
                    (item.get("collins") or "").strip(),
                    as_count(item.get("bnc") or ""),
                    as_count(item.get("frq") or ""),
                    (item.get("oxford") or "").strip(),
                    (item.get("exchange") or "").strip(),
                    key,
                )
    return winner


def pick_entry_keys(catalog: dict[str, tuple[object, ...]]) -> set[str]:
    selected: set[str] = set()
    frequent: set[str] = set()
    for key, row in catalog.items():
        _quality, word, ipa, _gloss, tags, collins, bnc, frq, oxford, _exchange, _ = row
        marked = (
            bool(tags)
            or oxford == "1"
            or collins in set("12345")
            or (0 < bnc <= 60_000)
            or (0 < frq <= 60_000)
        )
        if marked or "'" in key or "-" in key:
            selected.add(key)
        if marked:
            frequent.add(key)
        if ipa and word == key:
            selected.add(key)

    for key in frequent:
        exchange = str(catalog[key][9] or "")
        for section in exchange.split("/"):
            if ":" not in section:
                continue
            flag, payload = section.split(":", 1)
            if flag not in {"p", "d", "i", "3", "r", "t", "s"}:
                continue
            for variant in re.split(r"[,;]", payload):
                candidate = lookup_form(variant.strip())
                if candidate in catalog:
                    selected.add(candidate)
    return selected


def export_lexicon(csv_path: Path, destination: Path) -> tuple[int, int]:
    catalog = read_catalog(csv_path)
    selected = pick_entry_keys(catalog)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        destination.unlink()
    handle = sqlite3.connect(destination)
    try:
        handle.executescript(
            """
            PRAGMA page_size = 4096;
            PRAGMA journal_mode = OFF;
            PRAGMA synchronous = OFF;
            CREATE TABLE lexicon_info (
                k TEXT PRIMARY KEY,
                v TEXT NOT NULL
            ) WITHOUT ROWID;
            CREATE TABLE lexemes (
                lookup_key TEXT PRIMARY KEY,
                headword TEXT NOT NULL,
                ipa TEXT NOT NULL,
                senses TEXT NOT NULL
            ) WITHOUT ROWID;
            """
        )
        rows = []
        for key in sorted(selected):
            row = catalog[key]
            rows.append((key, str(row[1]), str(row[2]), str(row[3])))
        handle.executemany(
            "INSERT INTO lexemes(lookup_key, headword, ipa, senses) VALUES(?,?,?,?)",
            rows,
        )
        handle.executemany(
            "INSERT INTO lexicon_info(k, v) VALUES(?,?)",
            [
                ("schema", SCHEMA_TAG),
                ("origin", "ECDICT"),
                ("source_url", "https://github.com/skywind3000/ECDICT"),
                ("license", "MIT"),
                ("entries", str(len(rows))),
            ],
        )
        handle.commit()
        handle.execute("VACUUM")
    finally:
        handle.close()
    return len(catalog), len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("destination", type=Path)
    arguments = parser.parse_args()
    scanned, saved = export_lexicon(arguments.csv_path, arguments.destination)
    megabytes = arguments.destination.stat().st_size / 1_000_000
    print(f"scanned {scanned:,} ECDICT single words; saved {saved:,} -> {arguments.destination} ({megabytes:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
