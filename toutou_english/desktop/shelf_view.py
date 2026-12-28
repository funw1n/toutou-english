"""书库主窗口视图：列表、导入、打开与移除。"""
from __future__ import annotations

from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk

from .. import APP_NAME, __version__
from ..books.types import VolumeCard


class ShelfViewMixin:
    def _dress_window(self) -> None:
        style = ttk.Style(self.window)
        try:
            available = style.theme_names()
            from .foundation import IS_MAC

            if IS_MAC and "aqua" in available:
                style.theme_use("aqua")
            elif not IS_MAC and "vista" in available:
                style.theme_use("vista")
        except tk.TclError:
            pass
        try:
            style.configure("Treeview", rowheight=30)
            style.configure("Brand.TLabel", font=("TkDefaultFont", 22, "bold"), foreground="#0F766E")
            style.configure("Muted.TLabel", foreground="#4B6470")
            style.configure("Cue.TLabel", foreground="#667085")
            style.configure("Delete.TButton", foreground="#B91C1C")
        except tk.TclError:
            pass

    def _assemble_shelf(self) -> None:
        self.window.configure(bg="#F3F7F5")
        hall = ttk.Frame(self.window, padding=20)
        hall.pack(fill="both", expand=True)

        masthead = ttk.Frame(hall)
        masthead.pack(fill="x")
        ttk.Label(masthead, text=APP_NAME, style="Brand.TLabel").pack(side="left")
        ttk.Label(masthead, text="  把英语悄悄学进日常").pack(side="left", pady=(8, 0))
        ttk.Label(masthead, text=f"v{__version__}").pack(side="right", pady=(8, 0))
        ttk.Label(
            hall,
            text="本地 TXT · 透明置顶隐身阅读条 · 点英文即看中文释义与音标 · 再点收起 · 在阅读里悄悄积累词汇",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(2, 14))

        rail = ttk.Frame(hall)
        rail.pack(fill="x", pady=(0, 10))
        ttk.Button(rail, text="收入 TXT…", command=self.ingest_dialog, width=14).pack(side="left")
        ttk.Button(rail, text="打开所选书籍", command=self.open_highlighted, width=18).pack(side="left", padx=(8, 0))
        ttk.Button(rail, text="偷学控制台", command=self.open_tuning_panel, width=18).pack(side="left", padx=(8, 0))
        ttk.Button(rail, text="刷新书架", command=self.repaint_shelf, width=10).pack(side="left", padx=(8, 0))
        ttk.Button(
            rail,
            text="移出书架",
            command=self.discard_highlighted,
            width=14,
            style="Delete.TButton",
        ).pack(side="right")

        listing = ttk.Frame(hall)
        listing.pack(fill="both", expand=True)
        columns = ("caption", "percent", "sections", "glyphs", "codec", "touched")
        self.shelf_tree = ttk.Treeview(
            listing,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        headings = {
            "caption": ("书名", 280, "w"),
            "percent": ("阅读进度", 100, "center"),
            "sections": ("章节", 70, "center"),
            "glyphs": ("字符数", 110, "e"),
            "codec": ("原编码", 100, "center"),
            "touched": ("最近阅读", 190, "center"),
        }
        for key, (title, width, align) in headings.items():
            self.shelf_tree.heading(key, text=title)
            self.shelf_tree.column(key, width=width, minwidth=60, anchor=align, stretch=(key == "caption"))
        scrollbar = ttk.Scrollbar(listing, orient="vertical", command=self.shelf_tree.yview)
        self.shelf_tree.configure(yscrollcommand=scrollbar.set)
        self.shelf_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.shelf_tree.bind("<Double-1>", lambda _event: self.open_highlighted())
        self.shelf_tree.tag_configure("band", background="#F8FBFA")

        footer = ttk.Frame(hall)
        footer.pack(fill="x", pady=(10, 0))
        self.shelf_status = tk.StringVar(value="")
        ttk.Label(footer, textvariable=self.shelf_status, style="Cue.TLabel").pack(anchor="w")
        shelf_hint = ttk.Label(
            footer,
            text="提示：双击书籍开始偷学；Shift+移入显形、移出隐藏；左键点词查义、再点收起；拖动移窗；右击/滚轮翻页；Shift+右击开控制台。",
            style="Cue.TLabel",
            justify="left",
        )
        shelf_hint.pack(anchor="w", pady=(4, 0), fill="x")
        footer.bind(
            "<Configure>",
            lambda event: shelf_hint.configure(wraplength=max(240, event.width - 8)),
        )

    def repaint_shelf(self, select_uid: str | None = None) -> None:
        tree = self.shelf_tree
        for item_id in tree.get_children():
            tree.delete(item_id)
        cards = self.vault.all_cards()
        for row_no, card in enumerate(cards):
            memo = self.vault.cursor_for(card.uid)
            percent = 0.0 if not card.glyphs else min(100.0, memo.at / card.glyphs * 100.0)
            touched = (memo.stamp or card.touched_at or "").replace("T", " ")[:19]
            caption = card.caption + (f"  — {card.creator}" if card.creator else "")
            tree.insert(
                "",
                "end",
                iid=card.uid,
                values=(
                    caption,
                    f"{percent:5.1f}%",
                    card.sections,
                    f"{card.glyphs:,}",
                    card.codec_label,
                    touched,
                ),
                tags=("band",) if row_no % 2 else (),
            )
        if select_uid and tree.exists(select_uid):
            tree.selection_set(select_uid)
            tree.focus(select_uid)
        elif cards:
            remembered = self.prefs.last_volume
            wanted = remembered if remembered in tree.get_children() else cards[0].uid
            if tree.exists(wanted):
                tree.selection_set(wanted)
        self.shelf_status.set(f"数据目录：{self.vault.root}    共 {len(cards)} 本")

    def highlighted_card(self) -> VolumeCard | None:
        chosen = self.shelf_tree.selection()
        if not chosen:
            return None
        return self.vault.card(chosen[0])

    def ingest_dialog(self) -> None:
        files = filedialog.askopenfilenames(
            parent=self.window,
            title="选择本地 TXT 书籍",
            filetypes=[("TXT 文本", "*.txt"), ("所有文件", "*.*")],
        )
        if not files:
            return
        added = 0
        failures: list[str] = []
        newest: str | None = None
        for raw in files:
            try:
                outcome = self.vault.register_file(raw)
                newest = outcome.volume.uid
                if outcome.added:
                    added += 1
            except Exception as exc:
                failures.append(f"{Path(raw).name}: {exc}")
        self.repaint_shelf(select_uid=newest)
        if failures:
            messagebox.showwarning("部分文件未收入", "\n".join(failures[:8]), parent=self.window)
        self.shelf_status.set(f"本次新增 {added} 本；书库共 {len(self.vault.cards)} 本")

    def open_highlighted(self) -> None:
        card = self.highlighted_card()
        if card is None:
            messagebox.showinfo("还没有选择书籍", "请先导入 TXT，并在书架中选中一本。", parent=self.window)
            return
        if not self.vault.body_path(card.uid).exists():
            messagebox.showerror("正文文件丢失", "书架记录还在，但正文文件不见了，请重新导入。", parent=self.window)
            return
        self.present_volume(card)

    def discard_highlighted(self) -> None:
        card = self.highlighted_card()
        if card is None:
            return
        confirmed = messagebox.askyesno(
            "移出书籍",
            f"从书架移除《{card.caption}》？\n会同时删除“{APP_NAME}”保存的进度与轨迹。",
            parent=self.window,
        )
        if not confirmed:
            return
        self.vault.drop(card.uid)
        if self.prefs.last_volume == card.uid:
            self.prefs.last_volume = None
            self._persist_preferences()
        self.repaint_shelf()
        self.shelf_status.set(f"已移除《{card.caption}》，剩余 {len(self.vault.cards)} 本")

    def ingest_for_overlay(self) -> None:
        files = filedialog.askopenfilenames(
            parent=self.level or self.window,
            title="选择本地 TXT 书籍",
            filetypes=[("TXT 文本", "*.txt"), ("所有文件", "*.*")],
        )
        if not files:
            return
        newest: VolumeCard | None = None
        for raw in files:
            try:
                newest = self.vault.register_file(raw).volume
            except Exception as exc:
                messagebox.showerror(
                    "导入失败",
                    f"{Path(raw).name}: {exc}",
                    parent=self.level or self.window,
                )
        if newest is not None:
            self.present_volume(newest)
