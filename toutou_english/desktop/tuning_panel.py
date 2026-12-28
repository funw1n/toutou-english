"""控制面板与全屏取色器。"""
from __future__ import annotations

import tkinter as tk
from tkinter import colorchooser, filedialog, font as tkfont, messagebox, ttk
from typing import Any

from .. import APP_NAME
from ..options.model import Preferences, limit_number, sanitize_color
from .foundation import ROW_MODE_LABELS


class ScreenDropper(tk.Toplevel):
    """抓取屏幕像素并写回所选颜色输入框；需要 Pillow 的 ImageGrab。"""

    def __init__(self, dialog: "TuningPanel", slot: str):
        super().__init__(dialog)
        self.dialog = dialog
        self.host = dialog.host
        self.slot = slot
        self.finished = False
        self.shot: Any = None
        self.preview: Any = None
        self.image_canvas: tk.Canvas | None = None
        self.logical_w = 1
        self.logical_h = 1
        self.swatch_id: Any = None
        self.caption_id: Any = None
        self.withdraw()
        self.overrideredirect(True)
        self.configure(bg="#000000")
        self.host.freeze_presence = True
        try:
            self.dialog.withdraw()
            self.dialog.update_idletasks()
        except tk.TclError:
            pass
        self.after(160, self._grab_screen)

    def _release_dialog(self) -> None:
        self.host.freeze_presence = False
        try:
            if self.dialog.winfo_exists():
                self.dialog.deiconify()
                self.dialog.lift()
                self.dialog.focus_force()
                self.dialog.dropper = None
            self.host._poll_presence(reschedule=False)
        except tk.TclError:
            pass

    def _abort(self, message: str) -> None:
        if self.finished:
            return
        self.finished = True
        self._release_dialog()
        try:
            self.destroy()
        except tk.TclError:
            pass
        try:
            messagebox.showinfo("屏幕取色", message, parent=self.dialog)
        except tk.TclError:
            pass

    def _grab_screen(self) -> None:
        if self.finished:
            return
        try:
            from PIL import Image, ImageGrab, ImageTk  # type: ignore
        except ImportError:
            self._abort("屏幕取色需要 Pillow。\n请在终端运行：python3 -m pip install pillow\n（也可以点“调色盘”手动选色。）")
            return
        try:
            shot = ImageGrab.grab()
            if shot.mode != "RGB":
                shot = shot.convert("RGB")
            self.shot = shot
            self.logical_w = max(1, int(self.winfo_screenwidth()))
            self.logical_h = max(1, int(self.winfo_screenheight()))
            if shot.size == (self.logical_w, self.logical_h):
                display = shot
            else:
                display = shot.resize((self.logical_w, self.logical_h), Image.Resampling.BILINEAR)
            self.preview = ImageTk.PhotoImage(display, master=self)
            self.geometry(f"{self.logical_w}x{self.logical_h}+0+0")
            surface = tk.Canvas(
                self,
                width=self.logical_w,
                height=self.logical_h,
                highlightthickness=0,
                bd=0,
                bg="#000000",
                cursor="crosshair",
            )
            self.image_canvas = surface
            surface.pack(fill="both", expand=True)
            surface.create_image(0, 0, image=self.preview, anchor="nw")
            self.swatch_id = surface.create_rectangle(
                16, 16, 380, 74, fill="#000000", outline="#FFFFFF", width=2
            )
            self.caption_id = surface.create_text(
                28,
                32,
                text="#000000  单击屏幕取色 · 右键 / Esc 取消",
                anchor="nw",
                fill="#FFFFFF",
                font=("TkDefaultFont", 12, "bold"),
            )
            surface.bind("<Motion>", self._pointer_moved)
            surface.bind("<Button-1>", self._take_pixel)
            surface.bind("<Button-3>", self._cancel_drop)
            self.bind("<Motion>", self._pointer_moved)
            self.bind("<Escape>", self._cancel_drop)
            try:
                self.attributes("-topmost", True)
            except tk.TclError:
                pass
            self.deiconify()
            self.lift()
            self.focus_force()
            self.update_idletasks()
            self._render_hud(self._rgb_at(self.logical_w // 2, self.logical_h // 2))
        except Exception as exc:
            self._abort(f"无法截取屏幕：{exc}\n\nmacOS 请在“系统设置 → 隐私与安全性 → 屏幕录制”中允许 Python 或终端，然后重试。")

    def _rgb_at(self, x: int, y: int) -> str:
        if self.shot is None:
            return "#000000"
        scale_x = self.shot.width / max(1, self.logical_w)
        scale_y = self.shot.height / max(1, self.logical_h)
        sample_x = max(0, min(self.shot.width - 1, int(x * scale_x)))
        sample_y = max(0, min(self.shot.height - 1, int(y * scale_y)))
        pixel = self.shot.getpixel((sample_x, sample_y))
        return f"#{pixel[0]:02X}{pixel[1]:02X}{pixel[2]:02X}"

    def _render_hud(self, color: str) -> None:
        if self.image_canvas is None or self.shot is None:
            return
        red = int(color[1:3], 16)
        green = int(color[3:5], 16)
        blue = int(color[5:7], 16)
        luminance = 0.299 * red + 0.587 * green + 0.114 * blue
        ink = "#111111" if luminance > 145 else "#FFFFFF"
        try:
            self.image_canvas.itemconfigure(self.swatch_id, fill=color, outline="#FFFFFF")
            self.image_canvas.itemconfigure(
                self.caption_id,
                fill=ink,
                text=f"{color}   单击屏幕取色 · 右键 / Esc 取消",
            )
        except tk.TclError:
            pass

    def _pointer_moved(self, event: Any) -> None:
        if not self.finished and self.shot is not None:
            self._render_hud(self._rgb_at(int(event.x), int(event.y)))

    def _take_pixel(self, event: Any) -> None:
        if self.finished:
            return
        color = self._rgb_at(int(event.x), int(event.y))
        target = self.dialog.inputs.get(self.slot)
        if target is not None:
            target.set(color)
        self._close_picker()

    def _cancel_drop(self, _event: Any = None) -> str:
        self._close_picker()
        return "break"

    def _close_picker(self) -> None:
        if self.finished:
            return
        self.finished = True
        try:
            self.destroy()
        except tk.TclError:
            pass
        self._release_dialog()


class TuningPanel(tk.Toplevel):
    """目录/进度、文字外观、颜色、背景与翻页设置。"""

    def __init__(self, host: Any):
        master = host.level if host.level is not None and host.level.winfo_exists() else host.window
        super().__init__(master)
        self.host = host
        self.dropper: ScreenDropper | None = None
        self.chips: dict[str, tk.Label] = {}
        self.heartbeat_job: str | None = None
        self.visible_sections: list[int] = []
        self.matches: list[Any] = []
        self.visible_trails: list[int] = []
        self.inputs: dict[str, tk.Variable] = {}
        self.title(f"{APP_NAME} · 偷学控制台")
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        panel_w = min(800, max(680, screen_w - 80))
        panel_h = min(740, max(620, screen_h - 120))
        left_x: int | None = None
        stage = host.level
        if stage is not None and stage.winfo_exists():
            try:
                if stage.state() != "withdrawn":
                    stage_x = int(stage.winfo_rootx())
                    stage_w = int(stage.winfo_width() or host.prefs.canvas.width_px)
                    room_left = max(0, stage_x - 20)
                    room_right = max(0, screen_w - (stage_x + stage_w) - 20)
                    if room_left >= panel_w:
                        left_x = 20
                    elif room_right >= panel_w:
                        left_x = screen_w - panel_w - 20
                    elif room_left >= room_right:
                        if room_left >= 620:
                            panel_w = max(620, min(panel_w, room_left))
                        left_x = 20
                    else:
                        if room_right >= 620:
                            panel_w = max(620, min(panel_w, room_right))
                        left_x = max(20, screen_w - panel_w - 20)
            except tk.TclError:
                left_x = None
        if left_x is None:
            left_x = max(20, (screen_w - panel_w) // 2)
        top_y = max(30, (screen_h - panel_h) // 2)
        self.geometry(f"{panel_w}x{panel_h}+{int(left_x)}+{int(top_y)}")
        self.minsize(620, 560)
        self.protocol("WM_DELETE_WINDOW", self.dismiss)
        try:
            self.transient(master)
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        self._assemble()
        self._populate(host.prefs)
        self.sync_reader_summary()
        self.heartbeat_job = self.after(250, self._heartbeat)

    # -------------------------- 控件搭建 --------------------------
    def _register_input(self, slot: str, initial: Any) -> tk.Variable:
        variable: tk.Variable
        if isinstance(initial, bool):
            variable = tk.BooleanVar(master=self, value=initial)
        else:
            variable = tk.StringVar(master=self, value=str(initial))
        self.inputs[slot] = variable
        return variable

    def _assemble(self) -> None:
        shell = ttk.Frame(self, padding=14)
        shell.pack(fill="both", expand=True)
        banner = ttk.Frame(shell)
        banner.pack(fill="x")
        ttk.Label(
            banner,
            text=f"{APP_NAME} · 偷学控制台",
            font=("TkDefaultFont", 16, "bold"),
        ).pack(side="left")
        self.top_exit_button = ttk.Button(
            banner,
            text="退出程序",
            command=self._close_app,
            width=12,
            style="Delete.TButton",
        )
        self.top_exit_button.pack(side="right")
        ttk.Label(
            shell,
            text="偷学守则：阅读时平时隐藏；按住 Shift 移入文字框显形并锁存，松开 Shift 只要指针仍在框内就保持，可右击/滚轮翻页；移出框立即隐藏并解除锁存。偷学控制台打开期间文字常显，关闭后恢复隐身。",
            style="Cue.TLabel",
        ).pack(anchor="w", pady=(2, 10))
        self.notebook = ttk.Notebook(shell)
        self.notebook.pack(fill="both", expand=True)

        reading_tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(reading_tab, text="目录 / 进度")
        self._make_reading_area(reading_tab)

        type_tab = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(type_tab, text="文字与尺寸")
        self._field_row(type_tab, 0, "字体系列", self._register_input("font_face", ""), kind="face")
        self._field_row(type_tab, 1, "字号（pt）", self._register_input("font_pt", 16), kind="spin", frm=6, to=120, inc=1)
        self._field_row(type_tab, 2, "行距（px）", self._register_input("leading_px", 5), kind="spin", frm=0, to=160, inc=1)
        self._field_row(type_tab, 3, "窗口宽度（px）", self._register_input("width_px", 520), kind="spin", frm=160, to=4000, inc=10)
        self._field_row(type_tab, 4, "窗口高度（px）", self._register_input("height_px", 104), kind="spin", frm=24, to=3000, inc=2)
        ttk.Checkbutton(type_tab, text="字体加粗", variable=self._register_input("bold", False)).grid(row=5, column=1, sticky="w", pady=6)
        ttk.Checkbutton(type_tab, text="字体斜体", variable=self._register_input("italic", False)).grid(row=6, column=1, sticky="w", pady=6)
        ttk.Label(type_tab, text="文字对齐").grid(row=7, column=0, sticky="w", pady=6)
        ttk.Combobox(
            type_tab,
            textvariable=self._register_input("anchor", "middle"),
            values=("middle", "left", "right"),
            state="readonly",
            width=16,
        ).grid(row=7, column=1, sticky="w")
        ttk.Label(
            type_tab,
            text="尺寸可在控制面板改宽高；文字框右下角有约 18×18px 的不可见缩放热区，按住拖动可改大小。颜色可在“颜色与透明”页用调色盘或屏幕取色器设置。",
            style="Cue.TLabel",
            wraplength=700,
            justify="left",
        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(14, 0))

        color_tab = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(color_tab, text="颜色与透明")
        self._register_input("clear_wash", False)
        ttk.Checkbutton(
            color_tab,
            text="背景透明（只显示前景文字；忽略背景色、背景图和底纹不透明度）",
            variable=self.inputs["clear_wash"],
        ).grid(row=0, column=1, sticky="w", pady=(0, 6))
        self._color_row(color_tab, 1, "背景色（半透明/不透明模式下使用）", "wash_hex")
        self._field_row(color_tab, 2, "底纹不透明度（0.01–1.0；背景透明时忽略）", self._register_input("wash_opacity", 0.86), kind="spin", frm=0.01, to=1.0, inc=0.02)
        self._color_row(color_tab, 3, "字体颜色", "ink_hex")
        self._field_row(color_tab, 4, "文字不透明度（0.05–1.0）", self._register_input("ink_opacity", 1.0), kind="spin", frm=0.05, to=1.0, inc=0.05)
        ttk.Label(
            color_tab,
            text="背景透明：勾选后不绘制底色/背景图，只显示字体颜色；文字不透明度仍生效。Windows 用透明色键抠背景；macOS 尝试 Tk -transparent，不支持时退化为半透明整窗。\n"
            "屏幕取色：点“屏幕取色”后控制面板暂时隐藏并截取当前屏幕，鼠标移动看 HUD、单击取色；右键或 Esc 取消。需要 Pillow；macOS 首次可能需授权屏幕录制。\n"
            "显示规则：Shift+移入显形并锁存，松开 Shift 只要指针仍在框内就保持；移出立即隐藏并解除锁存；控制面板打开期间文字常显。",
            style="Cue.TLabel",
            justify="left",
            wraplength=700,
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(16, 0))

        backdrop_tab = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(backdrop_tab, text="背景与边距")
        ttk.Label(backdrop_tab, text="背景图片").grid(row=0, column=0, sticky="w", pady=6)
        image_row = ttk.Frame(backdrop_tab)
        image_row.grid(row=0, column=1, sticky="we", pady=6)
        ttk.Entry(image_row, textvariable=self._register_input("backdrop", ""), width=42).pack(side="left", fill="x", expand=True)
        ttk.Button(image_row, text="选择…", command=self._pick_backdrop, width=8).pack(side="left", padx=(6, 0))
        ttk.Button(image_row, text="清除", command=lambda: self.inputs["backdrop"].set(""), width=6).pack(side="left", padx=(4, 0))
        ttk.Label(
            backdrop_tab,
            text="提示：背景图只在文字显示时出现（Shift+移入显形并锁存后松开仍保持，或控制面板打开期间）；勾选“背景透明”时忽略背景图。PNG/GIF 无需额外库，JPG/WebP 与高质量缩放需 Pillow。",
            style="Cue.TLabel",
            wraplength=700,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Label(backdrop_tab, text="适配方式").grid(row=2, column=0, sticky="w", pady=(12, 6))
        ttk.Combobox(
            backdrop_tab,
            textvariable=self._register_input("backdrop_fit", "contain"),
            values=("contain", "cover", "fill", "center"),
            state="readonly",
            width=18,
        ).grid(row=2, column=1, sticky="w", pady=(12, 6))
        padding_specs = [
            ("pad_left", "左"),
            ("pad_top", "上"),
            ("pad_right", "右"),
            ("pad_bottom", "下"),
        ]
        for offset, (key, label) in enumerate(padding_specs):
            ttk.Label(backdrop_tab, text=f"{label}边距（px）").grid(row=3 + offset, column=0, sticky="w", pady=5)
            ttk.Spinbox(
                backdrop_tab,
                textvariable=self._register_input(key, 6),
                from_=0,
                to=1000,
                increment=1,
                width=10,
            ).grid(row=3 + offset, column=1, sticky="w", pady=5)

        flow_tab = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(flow_tab, text="翻页与自动")
        ttk.Label(flow_tab, text="文字展示方式").grid(row=0, column=0, sticky="w", pady=6)
        self.row_mode_input = self._register_input("row_mode", ROW_MODE_LABELS[4])
        self.row_mode_box = ttk.Combobox(
            flow_tab,
            textvariable=self.row_mode_input,
            values=ROW_MODE_LABELS,
            state="readonly",
            width=32,
        )
        self.row_mode_box.current(4)
        self.row_mode_box.grid(row=0, column=1, sticky="w", pady=6)
        ttk.Checkbutton(flow_tab, text="按行滚动（取消则整页翻）", variable=self._register_input("advance_by_row", True)).grid(row=1, column=1, sticky="w", pady=6)
        ttk.Checkbutton(
            flow_tab,
            text="鼠标普通右击 = 下一页（Shift+悬停显形后松开 Shift 即可使用；按住 Shift 右击仍打开本面板）",
            variable=self._register_input("right_click_turns", True),
        ).grid(row=2, column=1, sticky="w", pady=6)
        ttk.Checkbutton(flow_tab, text="阅读条始终置顶", variable=self._register_input("always_on_top", True)).grid(row=3, column=1, sticky="w", pady=6)
        ttk.Separator(flow_tab, orient="horizontal").grid(row=4, column=0, columnspan=2, sticky="we", pady=12)
        ttk.Label(flow_tab, text="自动翻页间隔（秒）").grid(row=5, column=0, sticky="w", pady=6)
        ttk.Spinbox(
            flow_tab,
            textvariable=self._register_input("dwell_seconds", "15"),
            from_=0.8,
            to=3600,
            increment=0.5,
            width=10,
            format="%.1f",
        ).grid(row=5, column=1, sticky="w", pady=6)
        ttk.Label(
            flow_tab,
            text="阅读界面没有键盘快捷键。显示规则：平时只悬停不显示；按住 Shift 移入文字框才显形并锁存，松开 Shift 只要指针仍在框内就保持；移出立即隐藏并解除锁存，再入需重新 Shift+移入。\n"
            "控制面板打开期间文字强制常显、不响应翻页/自动翻页；关闭后恢复上述规则（指针在框外则隐藏）。\n"
            "鼠标操作：显形锁存后（可松开 Shift）普通右击=下一页、滚轮向下/向上=下一页/上一页；Shift+右击=打开控制面板。\n"
            "自动翻页启停按钮在“目录 / 进度”页，只在控制面板关闭、文字已显形且指针保持框内时推进；阅读条上不显示自动进度条。",
            style="Cue.TLabel",
            justify="left",
            wraplength=700,
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(16, 0))
        for tab in (type_tab, color_tab, backdrop_tab, flow_tab):
            tab.columnconfigure(1, weight=1)

        buttons = ttk.Frame(shell)
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="返回书库", command=self._return_shelf).pack(side="left")
        ttk.Button(buttons, text="退出程序", command=self._close_app).pack(side="left", padx=(8, 0))
        ttk.Button(buttons, text="恢复默认…", command=self._restore_defaults).pack(side="left", padx=(20, 0))
        ttk.Button(buttons, text="保存并应用", command=self._commit).pack(side="right")
        ttk.Button(buttons, text="取消", command=self.dismiss).pack(side="right", padx=(0, 8))

    def _make_reading_area(self, parent: ttk.Frame) -> None:
        self.reader_caption = tk.StringVar(master=self, value="")
        self.reader_stats = tk.StringVar(master=self, value="")
        self.reader_flow = tk.StringVar(master=self, value="")
        self.flow_button_text = tk.StringVar(master=self, value="开始自动翻页")
        summary = ttk.Frame(parent, padding=(4, 2))
        summary.pack(fill="x")
        ttk.Label(summary, textvariable=self.reader_caption, font=("TkDefaultFont", 14, "bold")).pack(anchor="w")
        ttk.Label(summary, textvariable=self.reader_stats).pack(anchor="w", pady=(4, 6))
        self.progress_meter = ttk.Progressbar(summary, maximum=100.0, mode="determinate")
        self.progress_meter.pack(fill="x", pady=(0, 8))
        flow_row = ttk.Frame(summary)
        flow_row.pack(fill="x")
        ttk.Label(
            flow_row,
            textvariable=self.reader_flow,
            style="Cue.TLabel",
            wraplength=560,
            justify="left",
        ).pack(side="left", fill="x", expand=True)
        self.flow_button = ttk.Button(
            flow_row,
            textvariable=self.flow_button_text,
            command=self._flip_flow,
            width=16,
        )
        self.flow_button.pack(side="right", padx=(8, 0))

        subviews = ttk.Notebook(parent)
        subviews.pack(fill="both", expand=True, pady=(10, 0))

        directory_tab = ttk.Frame(subviews, padding=8)
        subviews.add(directory_tab, text="目录")
        filter_bar = ttk.Frame(directory_tab)
        filter_bar.pack(fill="x", pady=(0, 6))
        ttk.Label(filter_bar, text="筛选章节").pack(side="left")
        self.section_filter = tk.StringVar(master=self, value="")
        section_entry = ttk.Entry(filter_bar, textvariable=self.section_filter, width=28)
        section_entry.pack(side="left", padx=(8, 0))
        section_entry.bind("<KeyRelease>", self.reload_sections)
        self.section_status = tk.StringVar(master=self, value="")
        ttk.Label(filter_bar, textvariable=self.section_status, style="Cue.TLabel").pack(side="left", padx=(10, 0))
        directory_wrap = ttk.Frame(directory_tab)
        directory_wrap.pack(fill="both", expand=True)
        self.section_list = tk.Listbox(
            directory_wrap,
            exportselection=False,
            activestyle="dotbox",
            selectmode="browse",
            height=8,
        )
        directory_scroll = ttk.Scrollbar(directory_wrap, orient="vertical", command=self.section_list.yview)
        self.section_list.configure(yscrollcommand=directory_scroll.set)
        self.section_list.pack(side="left", fill="both", expand=True)
        directory_scroll.pack(side="right", fill="y")
        self.section_list.bind("<Double-1>", lambda _event: self._go_section())
        directory_actions = ttk.Frame(directory_tab)
        directory_actions.pack(fill="x", pady=(6, 0))
        ttk.Button(directory_actions, text="跳转到所选章节", command=self._go_section).pack(side="right")

        search_tab = ttk.Frame(subviews, padding=8)
        subviews.add(search_tab, text="搜索正文")
        search_bar = ttk.Frame(search_tab)
        search_bar.pack(fill="x", pady=(0, 6))
        ttk.Label(search_bar, text="关键词").pack(side="left")
        self.query_text = tk.StringVar(master=self, value="")
        self.query_entry = ttk.Entry(search_bar, textvariable=self.query_text, width=32)
        self.query_entry.pack(side="left", padx=(8, 0))
        self.query_entry.bind("<Return>", lambda _event: self.run_search())
        ttk.Button(search_bar, text="搜索", command=self.run_search, width=8).pack(side="left", padx=(8, 0))
        self.search_status = tk.StringVar(
            master=self,
            value="输入关键词后回车；不区分英文字母大小写，最多显示 500 条。",
        )
        ttk.Label(search_bar, textvariable=self.search_status, style="Cue.TLabel").pack(side="left", padx=(10, 0))
        search_wrap = ttk.Frame(search_tab)
        search_wrap.pack(fill="both", expand=True)
        self.match_list = tk.Listbox(
            search_wrap,
            exportselection=False,
            activestyle="dotbox",
            selectmode="browse",
            height=8,
        )
        search_scroll = ttk.Scrollbar(search_wrap, orient="vertical", command=self.match_list.yview)
        self.match_list.configure(yscrollcommand=search_scroll.set)
        self.match_list.pack(side="left", fill="both", expand=True)
        search_scroll.pack(side="right", fill="y")
        self.match_list.bind("<Double-1>", lambda _event: self._go_match())
        search_actions = ttk.Frame(search_tab)
        search_actions.pack(fill="x", pady=(6, 0))
        ttk.Button(search_actions, text="跳转到所选命中位置", command=self._go_match).pack(side="right")

        trail_tab = ttk.Frame(subviews, padding=8)
        subviews.add(trail_tab, text="历史位置")
        self.trail_status = tk.StringVar(master=self, value="")
        ttk.Label(trail_tab, textvariable=self.trail_status, style="Cue.TLabel").pack(anchor="w", pady=(0, 6))
        trail_wrap = ttk.Frame(trail_tab)
        trail_wrap.pack(fill="both", expand=True)
        self.trail_list = tk.Listbox(
            trail_wrap,
            exportselection=False,
            activestyle="dotbox",
            selectmode="browse",
            height=8,
        )
        trail_scroll = ttk.Scrollbar(trail_wrap, orient="vertical", command=self.trail_list.yview)
        self.trail_list.configure(yscrollcommand=trail_scroll.set)
        self.trail_list.pack(side="left", fill="both", expand=True)
        trail_scroll.pack(side="right", fill="y")
        self.trail_list.bind("<Double-1>", lambda _event: self._go_trail())
        trail_actions = ttk.Frame(trail_tab)
        trail_actions.pack(fill="x", pady=(6, 0))
        ttk.Label(
            trail_actions,
            text="每次翻页自动留痕；双击或选中后点按钮回到当时那一屏。",
            style="Cue.TLabel",
        ).pack(side="left")
        ttk.Button(trail_actions, text="跳转到该历史位置", command=self._go_trail).pack(side="right")

    # -------------------------- 目录 / 检索 / 轨迹 --------------------------
    def sync_reader_summary(self) -> None:
        reader = self.host.companion
        try:
            if reader is None:
                self.reader_caption.set("尚未打开书籍")
                self.reader_stats.set("请从书库双击一本书进入阅读；阅读时 Shift+右击打开本面板。")
                self.reader_flow.set("自动翻页：未开始")
                self.flow_button_text.set("开始自动翻页")
                self.flow_button.state(["disabled"])
                self.progress_meter.configure(value=0.0)
                return
            section = reader.active_section()
            percent = reader.progress_pct
            self.reader_caption.set(f"《{reader.volume.caption}》")
            self.reader_stats.set(
                f"阅读进度 {percent:5.1f}%   ·   当前章节 / 目录位置：{section.caption}   ·   字符 {reader.cursor_at:,} / {len(reader.stream):,}"
            )
            self.progress_meter.configure(value=percent)
            self.flow_button.state(["!disabled"])
            if self.host.flow_running:
                dwell = max(1, self.host.prefs.flow.dwell_ms) / 1000.0
                elapsed = limit_number(self.host.flow_elapsed_ms / 1000.0, 0.0, dwell)
                if self.host._tuning_shown():
                    state = "控制面板打开中，自动翻页已暂停"
                elif (
                    self.host.hovering
                    and not self.host.veiled
                    and not self.host.freeze_presence
                ):
                    state = f"文字已显形且鼠标在文字框上，正在计时 {elapsed:.1f}/{dwell:.1f} 秒"
                else:
                    state = "文字未显形或鼠标不在文字框上，已暂停计时"
                self.reader_flow.set(f"自动翻页：运行中（每 {dwell:g} 秒翻一页；{state}）")
                self.flow_button_text.set("停止自动翻页")
            else:
                self.reader_flow.set(
                    "自动翻页：已停止（点击右侧按钮开始；需要先用 Shift+移入显形并保持鼠标在文字框上；控制面板打开期间暂停）"
                )
                self.flow_button_text.set("开始自动翻页")
        except tk.TclError:
            pass

    def refresh_all(self) -> None:
        try:
            self.sync_reader_summary()
            self.reload_sections()
            self.reload_trails()
        except tk.TclError:
            pass

    def _heartbeat(self) -> None:
        self.heartbeat_job = None
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self.sync_reader_summary()
        try:
            self.heartbeat_job = self.after(250, self._heartbeat)
        except tk.TclError:
            pass

    def _flip_flow(self) -> None:
        if self.host.companion is None:
            return
        self.host.toggle_flow()
        self.sync_reader_summary()

    def reload_sections(self, _event: Any = None) -> None:
        reader = self.host.companion
        if reader is None or not hasattr(self, "section_list"):
            return
        needle = self.section_filter.get().strip().casefold()
        self.section_list.delete(0, "end")
        self.visible_sections = []
        for index, section in enumerate(reader.sections):
            if needle and needle not in section.caption.casefold():
                continue
            self.visible_sections.append(index)
            self.section_list.insert("end", f"{index + 1:>5}   {section.caption}")
        shown = len(self.visible_sections)
        self.section_status.set(f"显示 {shown} / {len(reader.sections)} 章")
        if shown:
            self.section_list.selection_set(0)

    def _pick_index(self, box: tk.Listbox, mapping: list[Any]) -> Any:
        selected = box.curselection()
        if not selected:
            return None
        index = int(selected[0])
        return mapping[index] if 0 <= index < len(mapping) else None

    def _go_section(self) -> None:
        index = self._pick_index(self.section_list, self.visible_sections)
        if index is None or self.host.companion is None:
            return
        self.host.seek_to(self.host.companion.sections[index].first_at)

    def run_search(self, _event: Any = None) -> None:
        reader = self.host.companion
        if reader is None:
            return
        phrase = self.query_text.get().strip()
        self.match_list.delete(0, "end")
        self.matches = []
        if not phrase:
            self.search_status.set("请输入关键词。")
            return
        found = reader.query(phrase, cap=500)
        self.matches = found
        for item in found:
            self.match_list.insert("end", f"{item.at:>10}   {item.excerpt}")
        if found:
            self.match_list.selection_set(0)
            self.search_status.set(f"共 {len(found)} 条命中（最多 500 条）；双击跳转。")
        else:
            self.search_status.set("没有找到匹配。")

    def _go_match(self) -> None:
        match = self._pick_index(self.match_list, self.matches)
        if match is None:
            return
        self.host.seek_to(int(match.at))

    def reload_trails(self) -> None:
        reader = self.host.companion
        if reader is None or not hasattr(self, "trail_list"):
            return
        self.trail_list.delete(0, "end")
        self.visible_trails = []
        total = len(reader.memo.trail)
        for index, mark in enumerate(reader.memo.trail[:1000]):
            self.visible_trails.append(index)
            when = (mark.stamp or "").replace("T", " ")[:19]
            self.trail_list.insert(
                "end",
                f"{index + 1:>4}  {when:<19}  @{mark.at:>9}  {mark.excerpt}",
            )
        self.trail_status.set(
            f"共 {total} 条历史位置" + ("；这里只列出最新 1000 条" if total > 1000 else "") + "。"
        )
        if self.visible_trails:
            self.trail_list.selection_set(0)

    def _go_trail(self) -> None:
        index = self._pick_index(self.trail_list, self.visible_trails)
        if index is None or self.host.companion is None or not (0 <= index < len(self.host.companion.memo.trail)):
            return
        self.host.seek_to(self.host.companion.memo.trail[index].at)

    # -------------------------- 设置控件 --------------------------
    def _field_row(
        self,
        parent: ttk.Frame,
        row: int,
        label: str,
        variable: tk.Variable,
        *,
        kind: str = "entry",
        **settings: Any,
    ) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=6)
        if kind == "spin":
            widget = ttk.Spinbox(
                parent,
                textvariable=variable,
                from_=float(settings.get("frm", 0)),
                to=float(settings.get("to", 100)),
                increment=settings.get("inc", 1),
                width=12,
            )
            widget.grid(row=row, column=1, sticky="w", pady=6)
        elif kind == "face":
            try:
                families = sorted(tkfont.families(parent))
            except tk.TclError:
                families = []
            widget = ttk.Combobox(parent, textvariable=variable, values=families, width=34)
            widget.grid(row=row, column=1, sticky="w", pady=6)
        else:
            ttk.Entry(parent, textvariable=variable, width=36).grid(row=row, column=1, sticky="w", pady=6)

    def _color_row(self, parent: ttk.Frame, row: int, label: str, slot: str) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=6)
        holder = ttk.Frame(parent)
        holder.grid(row=row, column=1, sticky="w", pady=6)
        variable = self._register_input(slot, "#000000")
        chip = tk.Label(
            holder,
            width=3,
            relief="solid",
            bd=1,
            bg=sanitize_color(str(variable.get()), "#000000"),
        )
        chip.pack(side="left", padx=(0, 4))
        self.chips[slot] = chip
        variable.trace_add("write", lambda *_args, key=slot: self._repaint_chip(key))
        ttk.Entry(holder, textvariable=variable, width=10).pack(side="left")
        ttk.Button(holder, text="调色盘", command=lambda key=slot: self._palette_for(key), width=7).pack(side="left", padx=(6, 0))
        ttk.Button(holder, text="屏幕取色", command=lambda key=slot: self._dropper_for(key), width=9).pack(side="left", padx=(4, 0))

    def _repaint_chip(self, slot: str) -> None:
        chip = self.chips.get(slot)
        variable = self.inputs.get(slot)
        if chip is None or variable is None:
            return
        try:
            chip.configure(bg=sanitize_color(str(variable.get()), "#000000"))
        except tk.TclError:
            pass

    def _palette_for(self, slot: str) -> None:
        variable = self.inputs.get(slot)
        if variable is None:
            return
        try:
            picked = colorchooser.askcolor(color=str(variable.get()), parent=self, title="选择颜色")
        except tk.TclError:
            return
        if picked and picked[1]:
            variable.set(picked[1].upper())

    def _dropper_for(self, slot: str) -> None:
        if self.dropper is not None and self.dropper.winfo_exists():
            return
        self.dropper = ScreenDropper(self, slot)

    def _pick_backdrop(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="选择背景图片",
            filetypes=[("图片", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"), ("所有文件", "*.*")],
        )
        if path and "backdrop" in self.inputs:
            self.inputs["backdrop"].set(path)

    def _populate(self, preferences: Preferences) -> None:
        style = preferences.canvas
        dock = preferences.dock
        flow = preferences.flow
        values: dict[str, Any] = {
            "font_face": style.font_face,
            "font_pt": style.font_pt,
            "leading_px": style.leading_px,
            "width_px": style.width_px,
            "height_px": style.height_px,
            "bold": style.bold,
            "italic": style.italic,
            "anchor": style.anchor,
            "wash_hex": style.wash_hex,
            "wash_opacity": f"{style.wash_opacity:.2f}",
            "clear_wash": style.clear_wash,
            "ink_hex": style.ink_hex,
            "ink_opacity": f"{style.ink_opacity:.2f}",
            "backdrop": style.backdrop or "",
            "backdrop_fit": style.backdrop_fit,
            "pad_left": style.pad_left,
            "pad_top": style.pad_top,
            "pad_right": style.pad_right,
            "pad_bottom": style.pad_bottom,
            "advance_by_row": dock.advance_by_row,
            "right_click_turns": dock.right_click_turns,
            "always_on_top": dock.always_on_top,
            "dwell_seconds": f"{flow.dwell_ms / 1000.0:g}",
        }
        for slot, value in values.items():
            variable = self.inputs.get(slot)
            if variable is not None:
                variable.set(value)
        if hasattr(self, "row_mode_box"):
            ceiling = dock.row_ceiling
            mode_index = 4 if ceiling == 0 else max(0, min(3, ceiling - 1))
            self.row_mode_box.current(mode_index)
            if "row_mode" in self.inputs:
                self.inputs["row_mode"].set(ROW_MODE_LABELS[mode_index])
        for slot in list(self.chips):
            self._repaint_chip(slot)

    def _restore_defaults(self) -> None:
        self._populate(Preferences().tidy())
        self.sync_reader_summary()

    def _commit(self) -> None:
        style = self.host.prefs.canvas
        dock = self.host.prefs.dock
        flow = self.host.prefs.flow
        try:
            updated_style = {
                "font_face": str(self.inputs["font_face"].get()).strip(),
                "font_pt": int(float(self.inputs["font_pt"].get())),
                "leading_px": int(float(self.inputs["leading_px"].get())),
                "width_px": int(float(self.inputs["width_px"].get())),
                "height_px": int(float(self.inputs["height_px"].get())),
                "bold": bool(self.inputs["bold"].get()),
                "italic": bool(self.inputs["italic"].get()),
                "anchor": str(self.inputs["anchor"].get()),
                "wash_hex": sanitize_color(self.inputs["wash_hex"].get(), style.wash_hex),
                "wash_opacity": float(self.inputs["wash_opacity"].get()),
                "clear_wash": bool(self.inputs["clear_wash"].get()),
                "ink_hex": sanitize_color(self.inputs["ink_hex"].get(), style.ink_hex),
                "ink_opacity": float(self.inputs["ink_opacity"].get()),
                "backdrop": str(self.inputs["backdrop"].get()).strip() or None,
                "backdrop_fit": str(self.inputs["backdrop_fit"].get()),
                "pad_left": int(float(self.inputs["pad_left"].get())),
                "pad_top": int(float(self.inputs["pad_top"].get())),
                "pad_right": int(float(self.inputs["pad_right"].get())),
                "pad_bottom": int(float(self.inputs["pad_bottom"].get())),
            }
            current_mode = self.row_mode_box.current()
            updated_dock = {
                "advance_by_row": bool(self.inputs["advance_by_row"].get()),
                "right_click_turns": bool(self.inputs["right_click_turns"].get()),
                "always_on_top": bool(self.inputs["always_on_top"].get()),
                "row_ceiling": 0 if current_mode == 4 else current_mode + 1,
            }
            next_dwell = int(round(float(self.inputs["dwell_seconds"].get()) * 1000))
        except (ValueError, TypeError) as exc:
            messagebox.showerror("设置格式有误", f"请检查数值是否填写正确：\n{exc}", parent=self)
            return
        for field_name, value in updated_style.items():
            setattr(style, field_name, value)
        for field_name, value in updated_dock.items():
            setattr(dock, field_name, value)
        flow.dwell_ms = next_dwell
        self.host.prefs.tidy()
        if not self.host.commit_tuning():
            return
        self.dismiss()

    # -------------------------- 底部按钮 --------------------------
    def _return_shelf(self) -> None:
        self.dismiss()
        self.host.open_library()

    def _close_app(self) -> None:
        self.dismiss()
        self.host.shutdown()

    def dismiss(self) -> None:
        if self.heartbeat_job is not None:
            try:
                self.after_cancel(self.heartbeat_job)
            except tk.TclError:
                pass
            self.heartbeat_job = None
        if self.dropper is not None and self.dropper.winfo_exists():
            try:
                self.dropper.destroy()
            except tk.TclError:
                pass
            self.host.freeze_presence = False
            self.dropper = None
        self.host.panel = None
        try:
            self.destroy()
        except tk.TclError:
            pass
        try:
            self.host._poll_presence(reschedule=False)
        except Exception:
            pass
