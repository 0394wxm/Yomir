# Night 155 报告：EPUB 真机验证（整本导入产物的真实阅读器检验）

## 概览
- **日期**：2026-12-06
- **分支**：`master` 直接（起点 HEAD `7ef319e`＝N154）；不切分支、不推送
- **范围**：只验证、不写功能；未改后端／前端／词库／规则／golden，未碰 README 数字，未安装任何软件
- **结论**：EPUB 文件结构 10 项检查 9 项 PASS、**1 项 FAIL（6 个章节页的样式表链接断链）**——这意味着在真实阅读器里章节页会回落横排；本机**没有任何专用 EPUB 阅读器**，Edge 实测不能打开 EPUB（触发下载），因此任务第 4 步「阅读器内 5 项实测」**未做**，等用户定阅读器。

## 1. 起点锚核对（先核对再动手）

| 项目 | 任务书 | 实测 | 结果 |
| --- | --- | --- | --- |
| master HEAD | N154 落袋后 `7ef319e` | `7ef319e N154: add whole-book import frontend` | 吻合 |
| origin/master | `7ef319e` | `7ef319e`；`rev-list` 双向 0/0 | 吻合 |
| pytest | 611 | 611 passed（全量 42.3s；验收内 611 passed = 611 collected） | 吻合 |
| 词库 | 2071 | `_ORDERED_ALL` 2071（旧区 207 ＋ 一区 291 ＋ 二区 1573） | 吻合 |
| NIGHT_ARTIFACTS | 到 154 | 最后一条是 **152**，无 153／154 条目 | **记录偏差**，按实记录；本夜登记 155 |

## 2. EPUB 来源与指纹

- **来源**：N154 实测下载物（浏览器下载目录），未重新生成、未跑导入（对 `eval/import_pid_9973821/book.md` 零触碰）。
  - 原文件：`C:\Users\Wang\Downloads\kundoku_book_9973821_2026-12-05-04-57-02.epub`
  - 字节数：**16,327**
  - SHA256：`218F8913E25CB00FA442B1CC56C4EC648D9C45FE6B187C3D7E7E6D34802F7DF6`
  - 修改时间：2026-12-05 12:57:12
- **工作副本**：复制为 `eval/n155_test.epub`（16,327 字节，SHA256 同上）；仓库里既有的未跟踪文件 `eval/n154_book.epub` 与之哈希相同。EPUB 文件不提交。
- 书名（content.opf `dc:title`）：《伊藤博文書簡　岩倉具視宛》（NDL PID 9973821，6 页）。

## 3. 结构验证（`tools/night155_epub_check.py`，纯标准库 zipfile＋ElementTree，不装新包）

结果文件：`eval/night155_epub_check.json`。总判定 **FAIL（fail=1）**，失败项只有 C8。

| 编号 | 检查项 | 结果 | 说明 |
| --- | --- | --- | --- |
| C1 | zip 可读、CRC 全过 | PASS | 11 个条目 |
| C2 | mimetype 首项且未压缩 | PASS | 首项 `mimetype`、ZIP_STORED、内容 `application/epub+zip`、extra 0 字节 |
| C3 | META-INF/container.xml | PASS | rootfile full-path＝`OEBPS/content.opf`，条目存在 |
| C4 | content.opf／spine 6 章 | PASS | EPUB 3.0；spine 7 项（nav＋6 章）；itemref 全部解析到 manifest；6 章文件全部在包内 |
| C5 | 每章 hakubun／kakikudashi／kaeriten | PASS | 6 章各有且仅有 3 个非空 div；`<title>` 与 `<h2>` 一致。API 字段名 `kaeriten_text`，EPUB 里 class＝`kaeriten`（命名差异，非缺陷） |
| C6 | nav.xhtml 目录 | PASS | 1 个 `epub:type="toc"`；6 个链接全部解析到包内章节；顺序＝spine；标签＝章 title（第1条…第6条） |
| C7 | style.css 含 vertical-rl | PASS | `body { writing-mode: vertical-rl; line-height: 2; margin: 1em; }` |
| **C8** | **每个 XHTML 的样式表链接在包内可达** | **FAIL** | **6/7 个 XHTML 断链**：`OEBPS/text/chapter-0N.xhtml` 的 `href="style.css"` 按自身目录解析为 `OEBPS/text/style.css`，包内不存在（只有 `OEBPS/style.css`）；nav.xhtml 在 `OEBPS/` 下所以正常 |
| C9 | 全文件 UTF-8 无乱码 | PASS | 10 个文本条目严格 UTF-8 可解码，无 U+FFFD、无 NUL，XML 声明齐全 |
| C10 | 章文本与导入结果逐页一致（无缺字／截断） | PASS | 6 页 hakubun／kakikudashi 与 `eval/import_pid_9973821/book.md` 逐字一致（kaeriten 无对照源，未比对） |
| I1 | 返り点是否用 `<ruby>` 标记（信息） | INFO | 章节内 `<ruby>` 标记 **0 个**；返り点（レ・一・二・三・上・下…）以普通字符内嵌在 `div.kaeriten` 文本里 |
| I2 | spine 是否含 nav（信息） | INFO | spine 第 1 项为 nav：阅读器可能把目录页显示为书的第一页（EPUB 3 允许） |

## 4. 真实阅读器盘点（只盘点、不安装）

本机（NEC）盘点结果：

- **找到**：Microsoft Edge **158.0.4370.61**（`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`，Chromium 内核，不是专用 EPUB 阅读器）。
- **未找到**：Calibre ebook-viewer、SumatraPDF、Thorium Reader、Adobe Digital Editions、Kindle for PC、FBReader、Kobo、Freda。查过的位置：已知安装路径、注册表 Uninstall 三处、开始菜单快捷方式、Appx 包（52 个，无阅读器）、`C:\Users\Wang`／`C:\Program Files`／`C:\Program Files (x86)`／`C:\ProgramData`／`D:\` 按可执行文件精确名递归搜索（深度 4）。
- `.epub` 文件关联：`HKCR\.epub` 只有 `Content Type=application/epub+zip`，没有默认打开程序；`HKCU\...\FileExts\.epub\UserChoice` 不存在。
- Edge 扩展 5 个（Canvas Blocker、Microsoft S/MIME、Google Docs Offline、Edge relevant text changes、划词翻译类），没有 EPUB 阅读器扩展；Chrome／Firefox 未安装。

**Edge 打开 EPUB 实测**（`tools/night155_reader_probe.py`，Playwright `channel="msedge"`，headless）：

- `page.goto(file:///…/eval/n155_test.epub)` → 报 `Download is starting`；download 事件 **1 次**（suggested_filename `n155_test.epub`，落盘 16,327 字节）；最终 URL `about:blank`。
- 结论：**Edge 不能作为 EPUB 阅读器**（不渲染，只下载）。截图：`eval/n155_reader_edge_epub_open.png`（about:blank 空白页）。
- 结果文件：`eval/night155_reader_probe.json`。

## 5. 阅读器内实测（任务第 4 步，5 项）

本机没有可用的 EPUB 阅读器（见 §4），按任务书「若 NEC 上一个都没有，停下报告、不要擅自下载安装」执行：**5 项均未在阅读器内实测**。下表如实区分「阅读器实测」与「结构层／浏览器诊断已能回答的部分」。

| 项目 | 阅读器实测 | 结构层／诊断已知 | 截图 |
| --- | --- | --- | --- |
| 能打开 | **未测**（无阅读器；Edge 只下载不渲染） | zip／EPUB 容器层可读（C1–C4） | `eval/n155_reader_edge_epub_open.png`（Edge 空白页） |
| 目录（TOC）6 章可点、跳转对 | **未测** | nav 6 个链接全部指向包内存在的章节，标签与章 title 一致、顺序与 spine 一致（C6） | — |
| 正文无乱码、无缺字 | **未测** | 10 个文本条目严格 UTF-8、无 U+FFFD（C9）；6 页 hakubun／kakikudashi 与 book.md 逐字一致（C10） | — |
| 纵排 vertical-rl 是否生效 | **未测**；**预期回落横排** | CSS 有声明（C7），但 6 个章节页样式表断链（C8）→ 章节页拿不到 vertical-rl。Edge 渲染诊断（非阅读器）：原样章节页 `writing-mode=horizontal-tb`、`.hakubun` 颜色 `rgb(0,0,0)`；临时副本把 href 改成 `../style.css` 后 `vertical-rl`、`rgb(51,51,51)` | `eval/n155_reader_edge_chapter01_asis.png`（横排）／`eval/n155_reader_edge_chapter01_fixedhref.png`（纵排） |
| 返り点 ruby 是否显示 | **未测** | EPUB 不使用 `<ruby>`（0 个），返り点以普通字符内嵌 `div.kaeriten`；阅读器只能按正文显示，不会呈现为注音（I1） | — |
| 翻页／滚动是否正常 | **未测** | — | — |

说明：Edge 渲染诊断把 EPUB 解到临时目录后直接打开第 1 章 XHTML，并在临时副本里修正 href 作对照，**只用于定位 C8 的影响，不是阅读器实测**，不改变仓库里的 EPUB。

## 6. 发现的问题（只记录、不修；修复排下一夜）

- **P1（FAIL）章节页样式表断链**。根因：`backend/epub_export.py` 的 `_XHTML_HEAD` 写死 `href="style.css"`，被 `OEBPS/nav.xhtml` 与 `OEBPS/text/chapter-NN.xhtml` 共用；章节文件在子目录 `text/` 下，相对路径解析到不存在的 `OEBPS/text/style.css`。影响：阅读器里 6 个章节页拿不到 `vertical-rl`／`.hakubun` 颜色／行高，回落阅读器默认横排；目录页正常。最小修法（供下一夜）：章节文件改用 `../style.css`（或把 `style.css` 放进 `text/`、或把章节文件放到 `OEBPS/` 根），并加一条测试断言「每个 XHTML 的样式表 href 在包内可达」（可直接复用 `night155_epub_check.py` 的 C8 逻辑）。
- **P2（信息）返り点不是 ruby 注音**。N52 起即以普通字符内嵌；若希望阅读器显示为注音，需要改成 `<ruby>` 标记，属功能改动，另拍板。
- **P3（信息）spine 第 1 项是 nav**。部分阅读器会把目录页当作书的第一页显示；EPUB 3 允许，是否改为 `linear="no"` 另议。
- **P4（信息）白文含 OCR 行尾 CRLF**。CSS 无 `white-space` 规则，阅读器里行尾折叠为空格，OCR 行边界不保留。
- **P5（信息）`dcterms:modified` 固定为 1980-01-01T00:00:00Z**。确定性导出设计，格式合法。
- **P6（信息）書き下し文可读性差**。本 PID 是草书书简，OCR 白文噪声大，逐字训读结果明显不通（「詮地聖の上益して御して暇して…」）；这是 OCR／训读内容质量，不是 EPUB 封装问题，不在本夜范围。

## 7. 验收（`python tools/accept_night.py 155`）

- **试跑** 2026-12-06T02:57:34：**FAIL（fail=1 skip=0，45.9s）**。
  - `repo_clean` FAIL：已跟踪文件 2 处未提交改动——`tools/accept_night.py`（本夜登记 155，提交前属设计行为）与 `eval/import_pid_9973821/book.md`（上夜遗留的工作区改动：耗时行被导入工具重跑覆盖，**非本夜所改，本夜未触碰**）。
  - `pytest` PASS（611 passed = 611 collected）；`eval_integrity` PASS（登记后实查 `night122_results_4000.json`，id 唯一、自报数一致、expected 未改）；`rule_regression`／`engine_smoke`／`perf_envelope`（短句中位 8ms）／`order_rate`（off 98.57%／on 98.63%，退化页 0）均 PASS。
- **终跑**（主提交 `a5d4397` 后）2026-12-06T03:00:20：**FAIL（fail=1 skip=0，47.6s）**。
  - `repo_clean` FAIL：已跟踪文件仅剩 **1 处**未提交改动——`eval/import_pid_9973821/book.md`（上夜遗留，非本夜所改，本夜未触碰；还原与否由用户定，见 §9）。本夜自身的登记已在主提交内。
  - 其余 6 门 PASS：`pytest` 611 passed = 611 collected（27.0s）；`eval_integrity` PASS（实查 `night122_results_4000.json`）；`rule_regression`／`engine_smoke`／`perf_envelope`（短句中位 13ms）／`order_rate`（off 98.57%／on 98.63%，退化页 0）。
  - 两次运行（FAIL／FAIL）均留在 `ACCEPT_LOG.md`；正式结果记为 **FAIL（1 fail / 0 skip）**，不表述为全项通过。

## 8. 提交链与超前数

- 主提交 `a5d4397`：报告＋`NIGHT_ARTIFACTS[155]` 登记（`night122_results_4000.json`，沿用 N133–N152 口径）＋`tools/night155_epub_check.py`＋`tools/night155_reader_probe.py`＋`eval/night155_epub_check.json`＋`eval/night155_reader_probe.json`＋`eval/accept_night_155.json`（试跑）＋`ACCEPT_LOG.md`。
- wrap-up（本提交）：`SHIFT_LOG.md` 收工心跳＋终跑的 `ACCEPT_LOG.md`／`eval/accept_night_155.json`＋本报告补记。
- 不提交：`eval/n155_test.epub`、`eval/n155_reader_*.png`（3 张）。
- 超前数（`git rev-list --count origin/master..master`，实测）：主提交后 **1**，wrap-up 后 **2**；未推送，等用户手推。

## 9. 待用户拍板

1. **阅读器**：本机无专用 EPUB 阅读器。可选：a) 用户自行安装 Calibre／SumatraPDF／Thorium 后补做第 4 步 5 项实测（`tools/night155_reader_probe.py` 可按需扩展）；b) 明确授权本助手安装（本夜未装任何软件）；c) 接受「结构验证＋Edge 负结果」为本夜结论。
2. **P1 修复**排下一夜（最小改法见 §6）。
3. `eval/import_pid_9973821/book.md` 的上夜遗留改动：保留（repo_clean 继续 FAIL）或还原（可 PASS），由用户定。
