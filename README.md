# 偷偷学英语

### 把英语藏进书页里，悄悄学进脑子里。

[在线主页](https://funw1n.github.io/toutou-english/) · [下载 v1.4.0 源码包](https://github.com/funw1n/toutou-english/releases/latest)

**偷偷学英语** 是一个本地优先、离线可用的桌面英语点词阅读器。它把正在读的英文文章放进一条透明悬浮的「隐身阅读条」里：平时藏起来，按住 `Shift` 移入才显形，鼠标移到框外就消失。想查词时，左键点一下英文单词，就在书页旁边弹出音标和中文释义；再点一次，收起卡片，继续读。

没有账号，没有广告，不联网，不上传阅读记录。把注意力留给阅读，把词汇悄悄留下。

![偷偷学英语 · 书库界面](docs/preview.png)

## 偷学指南

| 你想做什么 | 怎么做 |
|---|---|
| 让阅读条现身 | 打开英文书后它会预显 5 秒；之后按住 `Shift` 将鼠标移入文字框，文字显形并锁存，此时可以松开 `Shift` |
| 让它再次隐身 | 把鼠标移出文字框；文字与词义卡一起隐藏，下次需要重新 `Shift` + 移入 |
| 点词看释义 | 左键单击英文单词，出现音标与中文释义，并高亮该词；再次点击同一个词收起；点另一个词直接切换 |
| 翻页 | 显形后普通右击下一页；滚轮向上 / 向下翻页；自动翻页可在控制面板中启停，间隔 0.8–3600 秒 |
| 移动与缩放 | 按住左键拖动阅读条；拖动右下角约 18×18px 的不可见热区调整大小 |
| 打开偷学控制台 | `Shift` + 右击阅读条，调整文字、透明度、背景、翻页与外观，或返回书库 |

单击与拖动以 4px 位移区分：按下到松开移动不足 4px 才视为查词点击，所以拖窗时不会误触卡片。

## 核心能力

- **点词查义**：内置 239,918 条离线英汉词条，带现代 IPA 音标和中文释义；支持大小写归一、常见屈折形式与原形回退。
- **透明置顶阅读条**：可悬在浏览器、PDF 或文档旁；默认白色底纹可调，也可以开启真正的透明背景，只留下一行会显形的英文。
- **隐身显示状态机**：预显 → 隐藏 → `Shift` 唤出并锁存 → 移出即藏。阅读条不抢键盘焦点，不打断手头的工作流。
- **本地个人书库**：导入 TXT 自动识别 UTF-8 / UTF-16 / GB18030 / Big5 等编码，按正文去重，自动提取章节，保存阅读百分比、最近阅读时间与翻页轨迹。
- **不只是一层悬浮字**：章节筛选跳转、全文搜索、历史位置回跳、自动翻页、文字排版和背景图都能在控制台里调整。
- **隐私友好**：离线词典随包提供，书籍、阅读进度和偏好只保存在本机；不调用在线翻译，不需要注册或登录。

## 快速开始

要求 **Python 3.10+** 并带有 Tkinter。核心阅读与查词只依赖标准库；Pillow 为可选依赖，用于 JPG / WebP 背景、高质量缩放和屏幕取色。

### Windows

```powershell
# 进入仓库目录后（需要 powershell 已能找到 Python）
python -m toutou_english doctor

# 打开书库主界面
python -m toutou_english

# 导入随包英文样章，然后打开透明的隐身阅读条
python -m toutou_english import examples\reading_sample.txt --title "The Morning Library"
python -m toutou_english gui --book "The Morning Library"
```

也可以双击 `偷偷学英语.cmd`，或运行 `python run_toutou_english.py`。想用命令行快捷入口，可在虚拟环境里执行 `pip install -e ".[full]"`，然后直接运行 `toutou-english`。

### macOS / Linux

```bash
python3 -m toutou_english doctor
python3 -m toutou_english
```

macOS 可先执行 `bash install_macos.sh` 创建独立环境，之后双击 `偷偷学英语.command`。手动安装可选依赖可用 `pip install -e ".[full]"`。

### 便携模式

用 `--home` 或 `TOUTOU_ENGLISH_HOME` 指向自己的目录，书库和偏好不会写到默认位置：

```powershell
python -m toutou_english --home .\portable-data import examples\reading_sample.txt --title "The Morning Library"
python -m toutou_english --home .\portable-data gui --book "The Morning Library"
```

默认数据位置：

| 平台 | 目录 |
|---|---|
| Windows | `%APPDATA%\偷偷学英语\` |
| macOS | `~/Library/Application Support/偷偷学英语/` |
| Linux | `$XDG_DATA_HOME/偷偷学英语/`，未设置时为 `~/.local/share/偷偷学英语/` |

数据目录内，书籍正文、索引、进度彼此独立：

```text
shelf.index.json                   # 书架索引（格式标记 toutou_english.shelf/1）
volumes/vr-<15位散列>.utf8.txt      # 规范化后的 UTF-8 正文
cursors/vr-<15位散列>.json          # 当前位置、时间和阅读轨迹（最多保留最近 5000 条）
preferences.json                   # 排版、窗口、外观与自动翻页偏好
```

## 命令行速查

安装后可用 `toutou-english`，未安装时使用 `python -m toutou_english`，两者参数一致：

```text
toutou-english --help
toutou-english doctor
toutou-english import path\to\book.txt [--title 书名] [--author 作者] [--open]
toutou-english list
toutou-english read "书名或编号" [--start 0] [--cols 80] [--lines 20]
toutou-english search "书名或编号" "关键词"
toutou-english chapters "书名或编号"
toutou-english remove "书名或编号"
toutou-english lookup extraordinary
toutou-english gui [--manager | --resume | --book 书名或编号]
```

不带子命令时等同于 `gui`：先打开书库。`gui --resume` 或 `gui --book` 会直接打开上次或指定的书进入隐身阅读条。

## 项目结构

```text
toutou-english/
├─ toutou_english/
│  ├─ console.py                  # 命令行入口
│  ├─ runtime/
│  │  ├─ locations.py             # 平台数据目录与默认字体
│  │  ├─ persistence.py           # 暂存文件 + 原子替换
│  │  └─ textcodec.py             # BOM / UTF-8 / GB18030 / Big5 解码
│  ├─ books/
│  │  ├─ types.py                 # VolumeCard / DisplayRow / CursorMemo 等
│  │  ├─ typography.py            # 折行、章节、检索
│  │  └─ vault.py                 # 本地书库
│  ├─ reading/companion.py        # 行窗口与阅读会话
│  ├─ options/
│  │  ├─ model.py                 # 外观、显隐、自动翻页偏好
│  │  └─ store.py                 # preferences.json 读写
│  ├─ glossary/
│  │  ├─ database.py              # 只读离线词库
│  │  ├─ probe.py                 # 词元切分与像素命中
│  │  └─ card.py                  # 不抢焦点的释义浮卡
│  ├─ desktop/
│  │  ├─ shell.py                 # ToutouEnglishDesktop 组合根
│  │  ├─ shelf_view.py            # 书库主窗口
│  │  ├─ reading_surface.py       # 透明阅读条与显隐状态机
│  │  ├─ tuning_panel.py          # 偷学控制台与屏幕取色器
│  │  ├─ pointer_relay.py         # Windows 低级鼠标消息队列
│  │  ├─ backdrop.py              # 背景图缩放缓存
│  │  ├─ foundation.py            # Shift 探测与字体回退
│  │  └─ bootstrap.py             # 图形界面启动
│  └─ assets/
│     ├─ glossary.sqlite3         # 离线英汉词库（239,918 条）
│     └─ ECDICT-LICENSE.txt
├─ tools/export_glossary.py       # 从 ECDICT CSV 重建离线词库
├─ tests/                         # 逻辑单元测试与真实 Tk 集成测试
├─ examples/reading_sample.txt
├─ docs/preview.png
├─ run_toutou_english.py
├─ 偷偷学英语.cmd
├─ 偷偷学英语.command
├─ install_macos.sh
├─ pyproject.toml
└─ README.md
```

### 内部数据约定

- 排版行 `DisplayRow.fragment` 与区间 `[first_at, past_at)` 始终可回映到规范化正文；空白行不占用显示行。
- `RowViewport` 以 `anchor` 行号和 `capacity` 行数描述当前窗口；整页前进按 `capacity` 步进，后退回到规范页边界。
- `ReadingCompanion` 每次有效翻页或跳转通过 `_imprint()` 写 `CursorMemo.trail`，并立即原子保存到 `cursors/`。
- 颜色以 `#RRGGBB` 保存；`mix_tone` 把文字透明度折算成不透明显示色。
- 词库存于 `lexemes(lookup_key, headword, ipa, senses)`，元信息存于 `lexicon_info(k, v)`；只以 SQLite URI `mode=ro` 打开。
- 偏好、书架索引、游标与词库的模式标记统一使用 `toutou_english.*/1` 命名空间。

## 关于离线词库

中文释义与音标来自开源项目 [skywind3000/ECDICT](https://github.com/skywind3000/ECDICT)（MIT License），许可原件见 [`toutou_english/assets/ECDICT-LICENSE.txt`](toutou_english/assets/ECDICT-LICENSE.txt)。随包的是阅读向精选子集，而不是上游全量 CSV：

- 收录带考试、词频或词典标记且有中文释义的常用词，以及同时有释义与音标的小写词条；
- 按上游 `exchange` 字段补齐常用词的屈折变化，并收录常见缩写与连字符词；
- 统一现代 IPA（如 `^→ɡ`、`ә→ə`、`є→ɛ`），不可靠的记音标为缺失；
- 精确词条缺失时按保守规则还原常见原形并标注「原形」，无音标的变形可借用原形音标；
- 单个英文词（可含内部撇号或连字符）可点，多词短语拆成单词分别查询。

极生僻词、专名和网络新词可能未收录，卡片会显示「离线词库暂未收录该词」；源数据缺失音标的词条显示「暂缺」。全程离线，不调用在线翻译。

## 测试与可选依赖

```powershell
python -m unittest discover -s tests -v
```

测试覆盖编码识别、折行与章节定位、偏好校验、书库持久化与去重、翻页与轨迹、词库音标与词形、像素级词元命中、选中切换，以及真实 Tk 事件驱动的显隐 / 查词 / 拖动 / 翻页收起。没有图形会话时，Tk 集成用例会跳过。

- 不安装 Pillow：核心阅读、点词查义、调色盘、PNG / GIF 背景都可用。
- 安装 Pillow：可使用 JPG / WebP 背景、图像缩放和屏幕取色。
- 屏幕取色会暂时隐藏控制台并截取屏幕：单击取色，右键或 `Esc` 取消。macOS 首次可能需要在「系统设置 → 隐私与安全性 → 屏幕录制」中授权 Python 或终端。
