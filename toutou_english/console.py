"""偷偷学英语 命令行入口。"""
from __future__ import annotations

import argparse
import bisect
import importlib.util
import platform
import sys
from pathlib import Path
from typing import Sequence

from . import APP_NAME, __version__
from .books.typography import grep_passages, map_sections, wrap_rows
from .books.vault import VolumeVault
from .glossary.database import GlossaryReader, compact_senses
from .options.store import read_preferences, write_preferences


def _open_vault(arguments: argparse.Namespace) -> VolumeVault:
    home = Path(arguments.home).expanduser() if getattr(arguments, "home", None) else None
    return VolumeVault(home)


def handle_gui(arguments: argparse.Namespace) -> int:
    try:
        from .desktop.bootstrap import launch_desktop
    except Exception as exc:  # pragma: no cover - depends on local Tk installation
        print(f"无法加载图形界面：{exc}")
        print("请确认当前 Python 带 Tkinter（macOS 建议安装 python.org 官方包，或 brew install python-tk）。")
        return 2
    return launch_desktop(
        query=arguments.book,
        manager_only=arguments.manager,
        home=arguments.home,
        resume=arguments.resume,
    )


def handle_import(arguments: argparse.Namespace) -> int:
    vault = _open_vault(arguments)
    prefs = read_preferences(vault.root)
    accepted = 0
    newest_uid: str | None = None
    for raw_path in arguments.paths:
        try:
            caption = arguments.title if (arguments.title and len(arguments.paths) == 1) else None
            outcome = vault.register_file(raw_path, caption=caption, creator=arguments.author)
            card = outcome.volume
            print(
                f"[{card.uid}] {card.caption} — {'新增' if outcome.added else '已存在'}；"
                f"{card.glyphs:,} 字符，{card.sections} 个章节，编码 {card.codec_label}"
            )
            accepted += 1
            newest_uid = card.uid
            if arguments.open and len(arguments.paths) == 1:
                prefs.last_volume = card.uid
                write_preferences(prefs, vault.root)
        except Exception as exc:
            print(f"导入失败 {raw_path}: {exc}", file=sys.stderr)
    if arguments.open and accepted == 1 and not arguments.no_gui:
        from .desktop.bootstrap import launch_desktop

        return launch_desktop(query=newest_uid, home=arguments.home)
    return 0 if accepted else 1


def handle_list(arguments: argparse.Namespace) -> int:
    vault = _open_vault(arguments)
    cards = vault.all_cards()
    if not cards:
        print(f"书库为空（{vault.root}）。先运行 python -m toutou_english import <英文书.txt> 导入一本英文书吧。")
        return 0
    print(f"书库：{vault.root}  —  {len(cards)} 本")
    for card in cards:
        memo = vault.cursor_for(card.uid)
        percent = 0.0 if not card.glyphs else max(0.0, min(100.0, memo.at / card.glyphs * 100.0))
        byline = f" / {card.creator}" if card.creator else ""
        print(f"[{card.uid}] {card.caption}{byline}")
        print(
            f"    {card.glyphs:,} 字符 · {card.sections} 章 · 进度 {percent:5.1f}% "
            f"(偏移 {memo.at:,}) · {card.codec_label}"
        )
    return 0


def handle_remove(arguments: argparse.Namespace) -> int:
    vault = _open_vault(arguments)
    prefs = read_preferences(vault.root)
    try:
        card = vault.locate(arguments.book)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    if vault.drop(card.uid):
        if prefs.last_volume == card.uid:
            prefs.last_volume = None
            write_preferences(prefs, vault.root)
        print(f"已删除：{card.caption} [{card.uid}]")
        return 0
    print("删除失败：没有找到记录", file=sys.stderr)
    return 1


def handle_read(arguments: argparse.Namespace) -> int:
    vault = _open_vault(arguments)
    card = vault.locate(arguments.book)
    document = vault.body_text(card)
    memo = vault.cursor_for(card.uid)
    start = arguments.start if arguments.start is not None else memo.at
    rows = wrap_rows(document, arguments.cols)
    origins = [row.first_at for row in rows]
    index = max(0, bisect.bisect_right(origins, max(0, start)) - 1)
    selected = rows[index : index + arguments.lines]
    if not selected:
        print("（没有内容）")
        return 0
    for row in selected:
        print(row.fragment)
    print("-" * min(arguments.cols, 72))
    print(
        f"{card.caption} · {selected[0].first_at}/{len(document)} "
        f"({selected[0].first_at / max(1, len(document)) * 100:.1f}%)"
    )
    return 0


def handle_search(arguments: argparse.Namespace) -> int:
    vault = _open_vault(arguments)
    card = vault.locate(arguments.book)
    document = vault.body_text(card)
    matches = grep_passages(document, arguments.query, cap=arguments.limit)
    if not matches:
        print("没有找到匹配")
        return 0
    for match in matches:
        print(f"{match.at:>10}  {match.excerpt}")
    print(f"共 {len(matches)} 条（最多显示 {arguments.limit} 条）")
    return 0


def handle_chapters(arguments: argparse.Namespace) -> int:
    vault = _open_vault(arguments)
    card = vault.locate(arguments.book)
    document = vault.body_text(card)
    sections = map_sections(document)
    for index, section in enumerate(sections[: arguments.limit]):
        print(f"{index:>4}  {section.first_at:>9}  {section.caption}")
    if len(sections) > arguments.limit:
        print(f"... 共 {len(sections)} 章")
    return 0


def handle_doctor(arguments: argparse.Namespace) -> int:
    vault = _open_vault(arguments)
    print(f"{APP_NAME} {__version__}")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")
    print(f"系统: {platform.platform()} / {platform.machine()}")
    print(f"数据目录: {vault.root}")
    print(f"已导入书籍: {len(vault.cards)} 本")
    try:
        import tkinter as tk

        interpreter = tk.Tcl()
        print(f"Tkinter: 可用（Tcl/Tk {interpreter.eval('info patchlevel')}）")
        try:
            probe = tk.Tk()
            probe.withdraw()
            probe.update_idletasks()
            probe.destroy()
            print("Tk 图形界面: 可创建窗口")
        except Exception as exc:
            print(f"Tk 图形界面: 创建窗口失败（{exc}）；macOS 请安装带 Tk 的 Python")
    except Exception as exc:
        print(f"Tkinter: 不可用（{exc}）")
    for module_name, note in [("PIL", "背景图片缩放与屏幕取色")]:
        state = "已安装" if importlib.util.find_spec(module_name) else "未安装"
        print(f"{module_name}: {state}（{note}）")
    with GlossaryReader() as glossary:
        count = glossary.size()
        if count:
            print(f"离线词库: 已就绪（{count:,} 个词条，中文释义 + 音标）")
        else:
            print(f"离线词库: 不可用（{glossary.fault or '未打包词库数据'}）")
    prefs = read_preferences(vault.root)
    style = prefs.canvas
    print(
        f"当前外观: {style.width_px}x{style.height_px}，字体 {style.font_face} {style.font_pt}，"
        f"底纹不透明度 {style.wash_opacity:.2f}"
    )
    return 0


def handle_lookup(arguments: argparse.Namespace) -> int:
    with GlossaryReader() as glossary:
        result = glossary.lookup(arguments.word)
        if not result.exists:
            reason = glossary.fault or "离线词库未收录该词"
            print(f"{arguments.word}: {reason}")
            return 1
        print(f"{result.asked}  {result.ipa_label}")
        if result.derived_from_root:
            print(f"原形：{result.root_word}")
        print(compact_senses(result.senses, budget=500, max_rows=20))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=APP_NAME,
        description="偷偷学英语 —— 把英语藏进书页里的透明点词阅读器",
    )
    parser.add_argument("--home", help="覆盖数据目录（等价于环境变量 TOUTOU_ENGLISH_HOME）")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    sub = parser.add_subparsers(dest="command")

    gui = sub.add_parser("gui", help="打开图形界面（默认命令）")
    gui.add_argument("--book", help="按卷宗编号或书名直接打开透明阅读条")
    gui.add_argument("--resume", action="store_true", help="直接恢复上次阅读的透明阅读条")
    gui.add_argument("--manager", action="store_true", help="启动时打开书库窗口（默认行为）")
    gui.set_defaults(handler=handle_gui)

    add = sub.add_parser("import", help="导入一个或多个 TXT 到书库")
    add.add_argument("paths", nargs="+", help="TXT 文件路径")
    add.add_argument("--title", help="覆盖书名（仅单文件）")
    add.add_argument("--author", help="指定作者")
    add.add_argument("--open", action="store_true", help="导入后立即打开")
    add.add_argument("--no-gui", action="store_true", help="配合 --open，仅更新上次阅读，不启动界面")
    add.set_defaults(handler=handle_import)

    listing = sub.add_parser("list", help="列出书库及进度")
    listing.set_defaults(handler=handle_list)

    removal = sub.add_parser("remove", help="从书库删除一本书（同时删进度与轨迹）")
    removal.add_argument("book", help="卷宗编号或书名")
    removal.set_defaults(handler=handle_remove)

    preview = sub.add_parser("read", help="在终端预览一屏文本（非交互）")
    preview.add_argument("book")
    preview.add_argument("--start", type=int, default=None)
    preview.add_argument("--cols", type=int, default=80)
    preview.add_argument("--lines", type=int, default=20)
    preview.set_defaults(handler=handle_read)

    search = sub.add_parser("search", help="在书中搜索并打印命中位置")
    search.add_argument("book")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=50)
    search.set_defaults(handler=handle_search)

    chapters = sub.add_parser("chapters", help="列出识别到的章节")
    chapters.add_argument("book")
    chapters.add_argument("--limit", type=int, default=200)
    chapters.set_defaults(handler=handle_chapters)

    doctor = sub.add_parser("doctor", help="检查运行环境与依赖")
    doctor.set_defaults(handler=handle_doctor)

    lookup = sub.add_parser("lookup", help="查询内置离线词库：中文释义与音标")
    lookup.add_argument("word", help="要查询的英文单词，例如 apple")
    lookup.set_defaults(handler=handle_lookup)
    return parser


def entrypoint(argv: Sequence[str] | None = None) -> int:
    words = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    if not words:
        words = ["gui"]
    options = parser.parse_args(words)
    handler = getattr(options, "handler", None)
    if handler is None:
        parser.print_help()
        return 0
    return int(handler(options) or 0)


if __name__ == "__main__":
    raise SystemExit(entrypoint())
