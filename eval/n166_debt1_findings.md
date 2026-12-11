# N166 工程债调查①：N84 夹注残渣现状——定位残留位置与影响面

- 开始时间：2026-12-12 01:15:20　结束时间：2026-12-12 01:57 前后（最后一次对时 01:54:44，因主会话限流中断一次后收敛范围收尾）
- 性质：只读调查。未改任何已有文件；未跑改状态的 git 命令；未往 SHIFT_LOG.md 写。
- 实测锚点：HEAD＝dcfa415（N165）。产物：`eval/n166_debt1_scan.py`（可复跑）、`eval/n166_debt1_scan_out.txt`（最终版生成于 01:50:21–01:51:28，exit 0，569 行）、`eval/n166_debt1_probe_out.txt`（数据结构探针）。
- 隔离：`KANBUN_DB` 指向系统临时目录（仓库根 `kanbun.db` 时间戳仍为 Dec 10 11:50，未触碰）；pop 掉 `KANBUN_LLM_API_KEY/BASE_URL/MODEL` 三个变量（另三个 FALLBACK 变量环境中本就不存在）；未加载 OCR 模型。
- 口径说明：凡写「实测」的均有脚本输出或 grep 行号支撑；其余一律列入 E 节。

---

## A. 机制

### A1. 「夹注」指什么

本项目里「夹注」专指 **kanbun.info 系白文行里「漢文＋（ruby 読み）」交织形中的全角括号读法注记**（例：`太公（たいこう）曰（いわ）く`）。

- 定义出处：`backend/main.py:164-167`（N84 注释块）、`REPORT_NIGHT84.md:5`、`:31`。
- 判定式（项目口径）：`RUBY_SPAN_RE = （[^（）]*[ぁ-ゖー][^（）]*）`，`backend/main.py:199`——**只认「配对的全角括号＋括号内含平假名（ぁ-ゖ）或 ー」**。
- 另有一个近义但不等同的概念：OCR 侧的**割注（双行小注）**，只做阅读顺序重排，不识别也不剥离内容（见 A3）。

### A2. 管线在哪一步处理（`/api/kundoku` 端点，`backend/main.py:422-601`）

| 步骤 | 位置 | 做什么 |
|---|---|---|
| 分流 | `backend/main.py:147-161` `detect_text_type` | 括号「（）」排除出分母（:157），括号内假名计入分子（:160）→ 夹注行假名占比 >0.3 被判 `kana` |
| N84 尾段 fallback | `backend/main.py:177-189` `_ruby_tail_kanbun`；调用 `:450` | 取最后一个「）」之后的文本并剥掉前置假名残段；尾段 ≤8 字白文直出（`:452`、`:476-479`）；>8 字分段重跑（`:463-475`）；无尾段保持空串（`:509-522`） |
| N116 剥离（仅 engine 分支） | `backend/main.py:202-204` `has_ruby_annotation`、`:207-209` `strip_annotation`；调用 `:534-538` | engine 分支进规则链前剥掉全部含平假名的全角 span |

**覆盖了哪些形式 / 没覆盖哪些：**

- 覆盖：A 类＝含平假名/ー 的配对全角括号（golden_8165 实测 251 行、13419 个 span）。
- **不覆盖**（`has_ruby_annotation` 返回 False、`strip_annotation` 原样返回）：仅片假名的 span、无假名的 `（…）`、空 `（）`、无开括号的 `N）` 编号、嵌套括号、ASCII `(…)`。代码注释自述这些「corpus 实测均 0 行」（`backend/main.py:197-198`），与 golden_8165 今晚实测一致（见 C1），但**不等于真实输入里不存在**（见 C2、C3）。
- **口径不一致**：N84 的 ruby 证据用 `\u3041-\u30ff`（平假名＋片假名，`backend/main.py:182`），而 `RUBY_SPAN_RE` 只认平假名（`:199`）→ 仅片假名的 span 会触发 N84 尾段路径却不会被 N116 剥离（实测见 C3 的 B1）。

**剥下来的东西去向：**

- **丢弃**。`backend/main.py:537` 把 `text` 重新赋值为剥后文本，原文只保留在局部变量 `hakubun_orig`（`:534`）。
- 返回给前端的 `hakubun` 是**原文**（`:593`）；`note` 带 N116 提示（`:538`、`:599`）。
- modern／glossary／落库用的是**剥后文本**（注释 `:532-533`；`db.save_kundoku(text, …)` 在 `:570-571`）。
- N84 的 kana 分支则落库原文（`:485-486`），返回原文（`:499`）。

### A3. 整本导入路径不经过上述处理（关键发现）

- `_run_book_import_job`（`backend/main.py:1245`）：OCR 文本 `hakubun = r["text"]`（`:1320`）→ **直接** `_kundoku_result_for(hakubun, merge=True, ortho=True, use_cache=True)`（`:1354-1356`）→ 写入 book.md（`:1365-1372`、`:1387`）。
- 这条路径**不调用 `detect_text_type`、不调用 `_ruby_tail_kanbun`、不调用 `strip_annotation`**（`git grep` 显示 `_kundoku_result_for` 的调用点只有 `backend/main.py:464`、`:552`、`:1354` 三处）。
- OCR 侧对割注只有顺序重排：`reorder_warichu_slots`（`backend/ocr_layout.py:192-225`，调用 `backend/ocr_engine.py:197-203`）；版面/头注几何过滤 `judge_layout`（`ocr_layout.py:132-152`，调用 `ocr_engine.py:288`）、`judge_headnote_strip`（`ocr_layout.py:97-129`，调用 `ocr_engine.py:298`）；逐行后处理 `postprocess_line`（`backend/ocr_postfix.py:91`，调用 `ocr_engine.py:351`）——对三个 OCR 文件 grep `（`/`）`/小注/割注/ruby/annotation，`ocr_postfix.py` 与 `ocr_layout.py` **无任何括号/注记处理命中**（仅 `ocr_engine.py` 的注释里有）。

---

## B. N84 当时怎么说的

### B1. N84 原话（`REPORT_NIGHT84.md`）

- `:5`：「根因＝**我方管线** `detect_text_type` 把（…）ruby 夹注内假名计入分子、括号本身排除出分母……修法＝kana 分支 ruby 尾段 fallback」
- `:17`：「249/249 含全角（…）ruby 夹注＋夹注内假名；语料含（）257 行中 249 空串……但（）不是充分条件（rikutou59-2／soji07-6 等 8 行假名占比 ≤0.3 幸存）」
- `:49`：「剥夹注后整行入引擎重跑……放弃（无一行变差门）」
- **`:69`（§8 移交）**：「含（）但假名占比 ≤0.3 的行（rikutou59-2／soji07-6 等 8 行）在 kanbun 分支仍带夹注残渣出力（got 内残留（そう）等）——**本夜不动**（动则破坏逐位一致）；若要让夹注行全面走「剥夹注」管线，属**另一个拍板**（需改 detect_text_type 口径＋全量回归）。」

即：N84 的「残渣」特指 **engine 分支（假名占比 ≤0.3）的夹注行，括号被引擎卷进插助词加工后出现在書き下し文里**；N84 当夜标为**未决／移交**。

### B2. 之后的处理链

| 夜 | 位置 | 内容 |
|---|---|---|
| N98 | `REPORT_NIGHT98.md:47`、`:49` | 实测残渣＝**2 行**（rikutou59-2・soji07-6）；N84 报告文字「8 行」被判为口径混写（8＝含括号幸存行总数） |
| N109／N113 | `REPORT_NIGHT109.md:48`、`:73`；`REPORT_NIGHT113.md:58`、`:85` | 状态「在庫」，残渣仍 2 行 |
| N115（设计夜） | `REPORT_NIGHT115.md:5`、`:49`、`:52`、`:100`、`:122`、`:131` | 形态分类；设计「只剥 engine 分支」；明确 echo/rerun 的 expected 是尾段对齐，全文走引擎必败 |
| N116（实施夜） | `REPORT_NIGHT116.md:5`、`:58` | 「在庫→已実施」：Δ−82／8165，rikutou59-2 224→155、soji07-6 36→23；「剥夹注管线的救济域是注记残渣仅、对齐ずれは语料整形别课题」 |
| N117 | `REPORT_NIGHT117.md:5` | 合并进 master |
| N124 | `REPORT_NIGHT124.md:12`、`:91` | `:12`「N84 夹注残渣（N116 剥夹注実施・残差＝対齐ずれ语料整形別課題）」；`:91` 表内状态＝**「已閉鎖」（N116 実施）** |

登记位置：`ROADMAP.md:130`（N84）、`:136`（N98）、`:143`（N109）、`:145`（N113）、`:146`（N115）、`:147`（N116）、`:153`（N124）；`README.md:20-21`。
**遗留的过期注释**：`backend/kundoku_rules.py:1030`、`:1125` 仍写「N84 遗留（夹注残渣/echo）——別拍板」。

---

## C. 现状实测（今晚真跑）

判定标准（脚本内明文定义，输出文件头 :5-8）：
- 输入侧：P1 `ruby_hira`＝全角 span 含平假名/ー；P2 `kata_only`＝span 含假名但无平假名；P3 `nokana`＝span 无假名；P4 `empty`＝`（）`；P5 `dangling_close`＝`）`多于`（`（P5n＝纯数字编号）；P6 `dangling_open`；P7 `nested`；P8 `ascii_kana`＝ASCII 括号内含假名；P9＝`【】〔〕［］`。
- 输出侧：O1＝got 含 P1 span（即 night98_audit B9 判定式）；O2＝got 含任意全角 span；O3＝got 全角括号字符数；O4＝got ASCII 括号字符数。

### C1. 评测集 JSON（`eval/n166_debt1_scan_out.txt:11-111`）

| 文件 | 含全角括号行 | 归类 | 路由推演 |
|---|---|---|---|
| golden_1000/2000/3000/4000/7908、golden_rongo、golden_rongo_full、night122_results_4000 | **0** | — | — |
| golden_8165.json | **257** | A_ruby_hira **251**＋E_dangling_only **6** | kana-echo 30／kana-rerun 218／engine-strip 2／no_tail 1／engine-pass 6 |
| night122_results_8165.json | 257 | 同上 | got 含括号 **6 行、6 字符**（全是 rongo 编号 `N）`） |

- golden_8165 的 P1 span 总数 **13419**；P2/P3/P4/P6/P7/P8 **均 0 行**（P5＝6 行、P9＝1 行）。
- **输出侧残渣（night122_results_8165，N124 口径的最新归档）＝恰 6 行**，全部是 rongo 编号被原样带进書き下し文：`eval/night122_results_8165.json:73436`（rongo1125-1）、`:73445`、`:73454`、`:73463`、`:73472`、`:73481`（rongo1125f-1），got 均以「N）」开头。
- **P1 类残渣在 got 里＝0 行**（O1＝0、O2＝0）——N116 对「engine 分支 P1 夹注」的剥离在最新归档里生效。
- 抽样（白文）：`eval/golden_8165.json:47451`（nekowoma-3）、`:47457`（toushisen006-10）、`:47469`（toushisen007-2）、`:48957`（rongo1125-1）等。

### C2. 整本导入 OCR 文本 `eval/**/book.md`（`n166_debt1_scan_out.txt:114-337`）

10 个文件：已跟踪 9 个（import_pid_10301438／1033232／11892692／1287221／1288060／781192／781193／9973821／import_rongo），未跟踪 1 个（import_pid_123456）。已跟踪白文行合计 **48345**。

| 模式 | 行数 | 所在文件 |
|---|---|---|
| 白文含全角括号（全部是 E_dangling_only＝只剩半个闭括号） | **9** | import_pid_1033232（1 个文件） |
| 白文 ASCII 括号内含假名（P8） | **84**（85 个） | import_pid_1033232 **83**＋import_pid_781192 **1**（2 个文件） |
| 白文含任意 ASCII 括号且无全角括号 | 140／49／32 | import_pid_1033232／781192／781193 |
| 書き下し文块内含 ASCII 括号的行（O4） | **186**（355 字符） | import_pid_1033232 106＋781192 48＋781193 32（3 个文件） |
| 書き下し文块内含全角括号的行（O3） | **6**（6 字符） | import_pid_1033232 |

- 未跟踪的 import_pid_123456/book.md：2 行白文，无括号。
- 残渣集中位置（全角）：`eval/import_pid_1033232/book.md:5246`、`:24630`、`:32514`、`:32515`、`:32993`、`:38284`、`:41882`、`:42018`、`:70408`。形如 `池(しち）として飛ぶ交ふ。`、`胃(かつちう）となし、…`——原书双行小注的读音被 OCR 成「ASCII 左括号＋全角右括号」或只剩右括号。
- ASCII 括号抽样：`import_pid_1033232/book.md:1426`、`:2813`、`:5244`、`:5397`、`:6813`、`:6822`、`:6837-6839`、`:8724`、`:8725`、`:10426`；`import_pid_781192/book.md:113`、`:117`、`:118`、`:124-126`、`:130`、`:131`、`:133`、`:137`、`:138`、`:189`；`import_pid_781193/book.md:75`、`:77`、`:79`、`:81`、`:83`、`:84`、`:87`、`:90-94`。
- 白文→書き下し文内容一致的可读对（索引对齐）：`:5244` `ゐやは儉なるものに與(く` → `ゐやは儉してなるものにとも(く`；`:5397` `つとめて修整(ととのふ)` → `つとめてが整するを修するは(ととのふ)`；`:6813` `竹席(たかむしろ)の上に寢て` → `竹は席(たかむしろ)の上に寢て`。括号读音**原样留在書き下し文里**，且被引擎插了助词。
- **注意**：book.md 的白文行与書き下し文行**不能可靠地按行号对齐**（引擎输出行数会多于/少于输入行）。输出 `:228-229` 的「書き下し文含括号 188 行、其中白文无括号 102 行」**不可当作残渣行数引用**，那 102 行是对齐错位的假象（例：`:1430` 白文「美しくのどか」被配到了 `:1426` 的输出）。可信的是上面的**文件级行数**与内容一致的样本。

### C3. 引擎实跑（项目自己的 udkundoku；19 条样本；`n166_debt1_scan_out.txt:340-567`）

两条路径：路径①＝整本导入旁路（`_kundoku_result_for(..., use_cache=True)`，同 `backend/main.py:1354`）；路径②＝`/api/kundoku` 完整链（TestClient）。引擎加载 18.1s，S3 段 26.6s，访客配额占用 1358 有效字符。

**端点路径 19 条里输出仍含括号的 5 条**：`A:rongo1125-1`、`A:rongo1125b-1`、`B2_nokana_span`、`B5_dangling_num`、`B6_empty_paren`。

| 样本 | 路由 | 路径①（旁路）残渣 | 路径②（端点）输出 |
|---|---|---|---|
| rikutou59-2（201 字） | engine-strip | O1 **12**／括号 28 字符，如 `太公が（たいこうは）（いわと曰いて）く` | 0 残渣；hakubun 返原文；note 带 N116 |
| soji07-6 | engine-strip | O1 3／6 字符，`漁（ぎょ）父は（ほは）（いわを曰いて）く` | 0 残渣；note 带 N116 |
| goshi00_jo-2（416 字） | kana-rerun | O1 **38**／括号 88 字符 | 0 残渣；只输出尾段；note 带 N84 |
| goshi00_jo-3 | kana-rerun | O1 24／50 字符 | 同上 |
| nekowoma-3、toushisen006-10 | kana-echo | O2 5／4 | 0 残渣；只输出尾段白文（`祭与飯与魚`、`借問大将誰`） |
| sonshi09-38 | no_tail | O1 4／8 字符 | `kakikudashi=""`，note 是通用「假名为主的文本…不适用」——**不带 N84/N116 字样** |
| rongo1125-1、rongo1125b-1 | engine-pass | `N）` 1 字符 | `N）` **原样进書き下し文**，note 为空 |
| B2 `子曰（孔子）學而時習之、不亦説乎。` | engine-pass | `子は（孔子に）…` | **残渣**：`子は（孔子に）学ぶと…`，note 为空 |
| B5 `1）子路…` | engine-pass | `1）` | `1）` 原样 |
| B6 `楚人（）有鬥楯與矛者。` | engine-pass | `楚人（）楯矛ともを…` | **残渣**：`楚人（）楯矛ともを…` |
| B1 `太公（タイコウ）曰、騎有十勝。` | kana-echo（N84 认、N116 不剥） | `太公は（タイコウ）曰く` | 只输出 `曰、騎有十勝。`（无残渣） |
| B3 嵌套 `太公（たいこう（呂尚））曰…` | kana-echo（不剥） | `（たいこう（呂尚は））` | 只输出 `曰、騎有十勝。` |
| B4 ASCII `太公(たいこう)曰…` | no_tail | `(たいこう)` 2 字符 | `""`＋通用假名 note |
| B7 语注 `（習は習ふなり、説は悦なり）` | kana-echo | 残渣 | 只输出 `不亦説乎。` |
| book.md `:5246` `み）するとなり。` | no_tail | `みは）するとなり。`（**与 book.md 记录逐位一致**） | `""`＋通用假名 note |
| book.md `:24630`、`:32514` | no_tail | 括号原留（记录行对不上＝对齐错位） | `""`＋通用假名 note |

**落库与 EPUB（S3.4，`:530-566`）**：
- 残渣 5 条：`/api/history` 的 hakubun＝原文；`GET /api/export/epub?ids=` 生成的 XHTML 里**書き下し文段括号字符＝1／1／2／1／2**——残渣一路进到 EPUB。
- kana 分支 4 条（nekowoma-3、toushisen006-10、goshi00_jo-2、goshi00_jo-3）：history 的 hakubun＝**原文（未剥）**；EPUB **白文段**括号字符＝10／8／88／50，書き下し文段＝0。

### C4. 小结

| 模式 | 输入侧行数 | 输出侧残渣 | 涉及文件 |
|---|---|---|---|
| P1 ruby 夹注（N84/N116 口径） | golden_8165 251 | 端点 **0**；旁路路径实跑 8/8 条有残渣（golden 真实行 7＋人工 B7） | eval/golden_8165.json |
| rongo `N）` 编号 | 6 | 端点 **6**（归档实测） | eval/night122_results_8165.json |
| 无假名 `（）`／空括号 | 语料 0（仅人工样本） | 端点实跑 **2/2** 残渣 | — |
| OCR 括号读音（ASCII／半边全角） | book.md 84＋9 | 書き下し文块 186＋6 行 | import_pid_1033232／781192／781193 的 book.md |

---

## D. 影响面

残渣流经的环节（文件:行号）：

1. **OCR 后处理**：`backend/ocr_engine.py:197-203`（割注只排序）→ `:351` `postprocess_line`（`backend/ocr_postfix.py:91`，无括号处理）→ 括号读音留在白文。实测证据见 C2。
2. **訓読（端点）**：`backend/main.py:445`（分流）→ `:450`（N84 尾段）→ `:536-538`（N116，只剥 P1、只在 engine 分支）。未覆盖形态（无假名括号、`N）`、空括号）从 `:552` 原样进引擎。
3. **訓読（整本导入）**：`backend/main.py:1354` **完全绕过** 1、2 两步的夹注处理。
4. **落库／历史翻回**：kana 分支存原文（`:485-486`）；engine 分支存的是 `:537` 重新赋值后的剥后文本（`:570-571`）；历史接口 `:604-615`；前端翻回 `frontend/src/App.tsx:986`。
5. **前端显示**：`frontend/src/App.tsx:672-675`——`text_type === 'kana'` 时 `setResult(null)`、只把 `note` 当错误提示显示；即 N84 尾段输出（echo 30＋rerun 218＋no_tail 1）在 UI 上不作为结果显示。`kanbun` 行的書き下し文在 `App.tsx:1447` 渲染（B2/B5/B6 这类残渣会显示出来）。
6. **EPUB 导出**：GET 版 `backend/main.py:879-920`（`:906`/`:912` 取库内行、`:914` 过滤）→ `backend/epub_export.py:210` `build_epub` → `:191-206` `_chapter_xhtml`（白文段 `:197-198`、書き下し文段 `:203-205`，只做 HTML escape）。POST 版 `backend/main.py:934-958` 把客户端文本原样成章。

**现有测试对夹注处理的覆盖：**

- `tests/test_night84_empty_got.py`：`test_ruby_tail_kanbun_extraction`（:38）、`test_kana_classification_unchanged`（:52）、`test_ruby_short_tail_echo`（:68）、`test_ruby_long_tail_engine_rerun`（:80）、`test_true_kana_text_unchanged`（:93）、`test_plain_kanbun_untouched`（:103）、`test_ruby_fallback_idempotent`（:113）。
- `tests/test_night115_strip.py`：`test_has_ruby_annotation_true_false`（:79）、`test_strip_idempotent_and_shape`（:92）、`test_strip_identity_non_annotation_rows`（:107）、`test_dangling_and_empty_parens_preserved`（:120）、`test_detect_text_type_untouched`（:132）、`test_residue_rows_annotation_stripped_end_to_end`（:151）、`test_engine_rows_without_annotation_byte_identical`（:169）、`test_kana_branch_untouched_end_to_end`（:184）。
- 名字相关但未读内容：`tests/test_golden_8165.py:44` `test_golden_8165_new_rows_nonempty_and_paren_provenance`、`tests/test_ocr_night48.py:57` `test_t3_unpaired_contains_real_warichu`。

**有没有测试覆盖「残渣」：**

- 有，但只有一条且只管 P1：`test_residue_rows_annotation_stripped_end_to_end`（`tests/test_night115_strip.py:151-166`，`:160` 断言两残渣行 got 无 `RUBY_SPAN_RE` span）。
- **没有测试覆盖**：无假名括号残渣、`N）` 编号进書き下し文、空括号、ASCII 括号、整本导入旁路。相反，`test_dangling_and_empty_parens_preserved`（`:120-129`）与 `NO_KANA_PARENS` 样本（`:42`、`:84`、`:123`）把「这些形态不剥」**锁成了期望行为**。
- `tests/test_books_import.py` 从 docstring（`:5-10`）看测的是参数校验／进度／取消；是否含夹注断言未逐行核对（见 E）。

---

## E. 未实测／不确定

1. **未跑 pytest**：上述两个测试文件今晚未执行，通过状态未复核（按约束留给主会话）。
2. **book.md 行级对齐不可靠**：`n166_debt1_scan_out.txt:228-229` 的「188 行／102 行」不可引用；只有 `import_pid_1033232/book.md:5246` 经引擎复跑确认对齐（`path1==recorded: True`）。`:5244`／`:5397`／`:6813` 三对是内容一致推断，未复跑确认。
3. **未加载 OCR 真模型**；OCR 文本里**没有括号标记的割注／头注**无法用本次扫描识别。`kana_lines_import_bypass`＝26913/48347 只是 `detect_text_type(行)=='kana'` 的启发式代理，主要反映假名文学书（竹取 430/432、やしま 207/225），**不等于夹注行数**。
4. **历史翻回是否丢失夹注（engine 分支）未实测**：S3.4 的 9 条上限没轮到 rikutou59-2／soji07-6；仅凭代码阅读（`backend/main.py:537`、`:570-571`）推断落库的是剥后文本。
5. **EPUB POST 版**（`backend/main.py:934-958`）未实测。
6. **前端未在浏览器里运行**；`frontend/src/App.tsx` 的行号来自 grep/sed 摘录，未通读渲染代码。批量 OCR 结果如何送进 `/api/kundoku`（`App.tsx:729-730`）未追踪。
7. **P2／P3／P4／P6／P7／P8 在评测集里 0 行**，这些形态的端点行为只有**人工最小样本**（B1–B7）支撑；真实 OCR 括号行经端点只跑了 3 条（全是 no_tail → 空串）。
8. 「`_kundoku_result_for` 的 `ortho` 形参未被使用、book.md 标着 merge+ortho 却没做新字体化」只是旁证：rongo1125b-1 路径①输出 `對/乘/國/攝`、路径②输出 `対/乗/国/摂`（`n166_debt1_scan_out.txt:420` vs `:423`），且函数体 `backend/main.py:376-419` 内无 `ortho` 引用。属夹注范围外的顺带观察，未专门验证。
9. `eval/import_pid_9973821/book.md` 有未提交的工作区改动，本次按工作区内容扫描；`eval/import_pid_123456/book.md` 未跟踪（标题为「测试汉籍书简」）。
10. 按约束未对 `eval/` 其余文件做全量 grep；`tools/night115_*.py`、`tools/night98_audit.py` 等只看了 grep 命中行。
11. 扫描过程留痕：首跑（01:31）book.md 的書き下し文块没解析到（脚本缺陷，已修）；第二次（01:40）在末尾汇总行抛 `UnboundLocalError`（`n_res` 先用后定义，已做一行顺序修正）；**最终输出文件来自第三次（01:50–01:51，exit 0）**。S1 段三次运行的汇总行逐字一致。
12. 工作区状态提示：收尾时 `git status` 多出 `README.md`、`docs/auth_deploy_checklist.md` 两条已修改（开工时只有 `SHIFT_LOG.md` 与 `eval/import_pid_9973821/book.md`）。本调查的所有命令只写过 `eval/n166_debt1_*` 文件，这两处改动不是本调查产生的。

---

## F. 可选处置方案（只列选项，不替用户做决定）

| 方案 | 要动的文件 | 大致代价 | 风险 |
|---|---|---|---|
| F1 保持现状 | 无 | 0 | 端点仍有 3 类括号残渣进書き下し文与 EPUB；整本导入继续绕过夹注处理；`ROADMAP.md:153`／`REPORT_NIGHT124.md:91` 的「已閉鎖」只对 P1＋engine 分支成立 |
| F2 扩大端点剥离范围（无假名括号／`N）`／空括号） | `backend/main.py:199-209`、`:536-538`；`tests/test_night115_strip.py:42`、`:84`、`:120-129`（现行断言要改写） | 1 夜：改规则＋全量回归（pytest、golden 4000/8165、verify） | golden 距离会变（rongo 6 行的 expected 是否含 `N）` 未查）；破坏 N116「非注记行 byte-identical」门；误剥正文里合法的括号 |
| F3 整本导入对齐端点（导入前走分流＋剥离） | `backend/main.py:1354` 附近；`tests/test_books_import.py` | 1 夜 | 假名文学页会从「硬训读」变成「不出结果」，属行为变更；历史 book.md 与新输出不可比 |
| F4 OCR 后处理归一括号（ASCII→全角／成对修复） | `backend/ocr_postfix.py:91`；OCR 评测脚本（如 `tools/eval_ocr_gt.py`）需同步 | 半夜到 1 夜 | 会改动所有 OCR 输出，影响既有 OCR 评测口径；半边括号修复规则易误伤 |
| F5 只补测试（把现状锁住） | `tests/` 下新增一个文件 | 半夜 | 不修问题，只防止静默变化 |
| F6 只收口文档与注释 | `backend/kundoku_rules.py:1030`、`:1125`；`ROADMAP.md`、`README.md` 的「已閉鎖」措辞 | 很小 | 无运行时风险；需注意 README 数字行有 verify 门 |
| F7 语料整形（sonshi09-38、rikutou59-2／soji07-6 的 expected 对齐） | `eval/golden_*.json` | 另立任务 | N115/N116 已判定为「管線外・別課題」，会改期望评测输出 |

F2–F4 彼此不互斥；是否把 F3/F4 纳入「N84 夹注残渣」这条工程债，需用户拍板。
