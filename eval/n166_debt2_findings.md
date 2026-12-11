# N166 工程债调查（只读）：死条目清单——词库中疑似无引用的条目

- **开始**：2026-12-12 01:15:27 +0800　**结束**：2026-12-12 02:16 +0800（最终一次扫描 02:13:51–02:14:52，见 scan_out 首末行）
- 仓库 HEAD `dcfa415`（master）；词库 3 个源文件工作区干净（与 HEAD 一致，扫描输出第 2 行）。
- 性质：**只读调查。没有删除、修改任何词库／规则／golden／测试文件**，没有写入 `SHIFT_LOG.md`，没有跑改状态的 git 命令。
  新增文件只有 4 个：`eval/n166_debt2_scan.py`、`eval/n166_debt2_scan_out.txt`、`eval/n166_debt2_dead_entries.txt`、本文件。
- **一句话结论**：2071 条里 **L1（白文零命中）203 条、L2（不可达／被遮蔽）0 条、L3（数据可疑）43 条，并集 235 条（11.3%）**。
  词库在「代码可达性」上没有死条目（2071 条全部进了运行时查找结构，词头全唯一）；疑似无引用的条目集中在「语料里没出现过」和「字段质量」两类。
  更窄的口径：白文和訓読**都**零命中的只有 24 条（全在 core_old）；按生产调用形抽样，2047 条有候选单位的条目里 2019 条被返回过（§B 的 L1′ 与 R2）。
- 数字来源：凡写「实测」的均来自 `eval/n166_debt2_scan_out.txt`（脚本 `eval/n166_debt2_scan.py` 的输出）；带 `文件:行号` 的来自读源码。
  没实测的写在 §E。

---

## A. 词库／字典的结构

### A.1 来源与条数（import 实测，scan_out 第 6–8 行）

| 来源代号 | 文件 | 定义形式 | 条数 | 进入运行时的路径 |
|---|---|---|---|---|
| core_old | `backend/glossary_lexicon.py:21-239` | `GLOSSARY_LEXICON` 列表里的 dict 字面量 | **207** | 直接是 `_BASE_LEXICON` 的前段（`_OLD_SIZE`，`glossary_lexicon.py:264`） |
| extra | `backend/glossary_lexicon_extra.py:15/45/161/258/295` | 五个分组的元组列表 `PROPER/NOUNS/VERBS/MODIFIERS/FUNCTION` | **291** | `as_dicts()`（`:326-343`）→ `glossary_lexicon.py:245,265` 追加到 `GLOSSARY_LEXICON` 尾部 |
| extra2 | `backend/glossary_lexicon_extra2.py:33…1616` | 同格式五个分组 | **1573** | `as_dicts()`（`:1622-1635`）→ `LEXICON_EXTRA2`（`:1638`） |
| 合计 | | | **2071** | `_ORDERED_ALL`（`glossary_lexicon_extra2.py:1655`） |

- `len(GLOSSARY_LEXICON)=498`（=207+291），`len(LEXICON_EXTRA2)=1573`，`len(_ORDERED_ALL)=2071`，唯一词头 2071。
- AST 源码字面量条数同样是 207／291／1573；「源码有而运行时无」0 条，「运行时有而源码无」0 条。
- **一条条目的字段**：`word`（词头，文本中出现的表记）／`reading`（现代假名遣读音）／`meaning`（简明释义），见 `glossary_lexicon.py:20`；
  extra／extra2 的元组顺序为（词形／読み／释义），`as_dicts()` 再加 `kind`（`content`／`function`）。core_old 只对 `_OLD_FUNCTION_WORDS`（`glossary_lexicon.py:249-259`）里的词头打 `kind="function"`（`:260-262`），其余 124 条没有 `kind`，查找时按内容词处理。
- 来源声明：`LEXICON_SOURCE`（`glossary_lexicon.py:17-18`）、`LEXICON_EXTRA_SOURCE`（`glossary_lexicon_extra.py:12`）、`LEXICON_EXTRA2_SOURCE`（`glossary_lexicon_extra2.py:21-28`），均注明「agent 整理、未人工校对」。
- **运行时不读任何数据文件**：三个词库模块里没有 `open(`/`json.load`/`os.path`（`git grep` 只在 `backend/llm.py:131-132,188-216` 命中，那是 LLM 的 HTTP 与 JSON 解析）。
- **构建期「字典扩展」数据**（只在生成词库时用，不参与运行时查找）：
  `eval/lexicon_extra_src.txt`（extra 的生成源，`glossary_lexicon_extra.py:4`）、`eval/night79_candidates.json`、`eval/night137_jisho_validated.json`（N137 的 Jisho 双证据，`tests/test_night137_dict_expand.py:57-69` 校验它）、`eval/night127_decisions_dead.json`、`eval/night76_dict_cache/`（已跟踪 9 个 weblio 缓存文件）；
  写入工具 `tools/night137_register.py:50-80`（`append_to_extra2`）、`tools/build_lexicon_extra.py`、`tools/night79_build.py`、`tools/night129_build.py`。

### A.2 装配

1. `glossary_lexicon.py:265`　`GLOSSARY_LEXICON = GLOSSARY_LEXICON + _extra_dicts()` → 498。
2. `glossary_lexicon_extra2.py:1644`　`from backend.glossary_lexicon import GLOSSARY_LEXICON as _BASE_LEXICON`。
3. `glossary_lexicon_extra2.py:1647-1652`　`_ordered_all()`：`list(_BASE_LEXICON) + LEXICON_EXTRA2` → 内容词（`kind != "function"`）在前、功能词在后，组内按词头长度降序（稳定排序，等长时「本体先、extra2 后」）。
4. `glossary_lexicon_extra2.py:1655`　`_ORDERED_ALL = _ordered_all()`，模块导入时算一次，共 2071。

### A.3 查找

- 调用点：`backend/main.py:481`（`llm.glossary(tail, kakikudashi)`）与 `backend/main.py:564`（`llm.glossary(text, kakikudashi)`）。
- 入口：`backend/llm.py:219-223`，无 `KANBUN_LLM_API_KEY` 时走离线分支
  `find_in_lexicon2((hakubun or "") + " " + (kakikudashi or ""), max_hits=5)`；有 key 时（`:225`）同样先查词库，再把命中拼进 prompt（`:226-233`）。两种模式都查同一份 `_ORDERED_ALL`。
- 匹配逻辑 `find_in_lexicon2`（`glossary_lexicon_extra2.py:1658-1707`）：
  1. 按 `_ORDERED_ALL` 顺序遍历（`:1670`）；
  2. 词头为空或已在 `seen` 里的跳过（`:1672-1673`）——所以**同词头只有最靠前的一条能被返回**；
  3. `text.find(w)`（`:1674`）——**子串精确匹配**：按码点逐字相等，没有词边界、没有活用形展开；
  4. 命中位置若整体落在已命中的更长词条范围内则跳过（`:1678-1686`，`:1694-1695` 的 `covered` 掩码）；
  5. 满 `max_hits=5` 后不再追加（`:1693`）；特例 `無爲`：被截断时顶替第 5 条（`:1667-1668`、`:1697-1705`）。
- **归一化／大小写**：三个词库模块和 `llm.py` 里 `normalize|NFC|casefold|.lower(|.upper(` 零命中（`git grep -n -i`，exit 1）。
  即**不做 Unicode NFC／NFKC，也不转大小写**，理论上区分大小写、对归一化敏感。今晚实测：非 NFC 词头 0 条（H5），读法含 ASCII 0 条（S3），所以目前没有实际影响。
- **匹配方式一句话**：对「白文＋空格＋書き下し文」做区分大小写、不做 NFC 的子串精确匹配，内容词先、长词先，已覆盖位置不重复命中，最多返回 5 条。
- 本体版 `find_in_lexicon`（`glossary_lexicon.py:282-321`，只查 498 条）在 `llm.py:19` 被 import，但 `llm.py` 里实际调用的两处（`:222`、`:225`）都是 `find_in_lexicon2`；`LEXICON_SOURCE` 也只被 import 未使用。
- 顺带看到的注释漂移（不是条目问题，未处置）：`glossary_lexicon.py:3` 仍写「NIGHT8，200 条」；`glossary_lexicon_extra2.py:17` 写「500+324 条」；`backend/main.py:561` 写「500 条文语词库」。

---

## B. 「疑似无引用」的分层计数（今晚实跑）

### B.0 语料（scan_out 第 10–40 行）

| 组 | 文件数 | 单位数 | 白文字数 | 訓読字数 | 说明 |
|---|---|---|---|---|---|
| golden | 8 | 26,688 | 597,224 | 851,471 | `eval/golden_{1000,2000,3000,4000,7908,8165,rongo,rongo_full}.json`；6 个 `*_stats.json` 是统计不是语料，已排除 |
| night122 | 2 | 12,165 | 304,003 | 371,455 | `eval/night122_results_{4000,8165}.json` 的 `results`，訓読取系统输出 `udkundoku_kakikudashi` |
| book | 9 | 120,673 | 1,584,445 | 0 | 已跟踪的 `eval/import_pid_*/book.md`、`eval/import_rongo/book.md`，每个非空行 1 单位（含空行总行数 124,631） |
| 合计 | **19** | **159,526** | **2,485,672** | 1,222,926 | |

- 扫描实际用去重后的单位：不同白文 111,660 个，不同（白文,訓読）对 **119,791** 个（重复行不影响「零命中」判定）。
- `eval/import_pid_123456/book.md` 未跟踪，已排除。`eval/import_pid_9973821/book.md` 工作区是已修改状态（M），用的是工作区版本。

### B.1 分层计数（比例分母＝该来源条数）

| 口径 | core_old (207) | extra (291) | extra2 (1573) | 合计 |
|---|---|---|---|---|
| **L1 白文零命中** | 61 (29.5%) | 0 (0.0%) | 142 (9.0%) | **203** |
| **L2a 不在运行时结构／来源不明** | 0 | 0 | 0 | **0** |
| **L2b 被同词头条目遮蔽** | 0 | 0 | 0 | **0** |
| **L3 数据可疑（硬∪软）** | 10 (4.8%) | 2 (0.7%) | 31 (2.0%) | **43** |
| L1∩L2 | 0 | 0 | 0 | **0** |
| L1∩L3 | 6 | 0 | 5 | **11** |
| L2∩L3 | 0 | 0 | 0 | **0** |
| L1∩L2∩L3 | 0 | 0 | 0 | **0** |
| **并集 L1∪L2∪L3** | 65 (31.4%) | 2 (0.7%) | 168 (10.7%) | **235** |

**L1（203 条）**
- 判定原语＝`glossary_lexicon_extra2.py:1674` 的 `text.find(w)`，对每个语料单位的白文做子串匹配，一次都没出现的入 L1。
- 自检：零命中条目全部用 `big.find(w)` 复核，另每 25 条抽 1 条非零条目复核——复核 301 次，不一致 0 次（scan_out 第 105 行）。
- 只看 golden+night122 的零命中是 352 条（core_old 138／extra2 214）；只看 book 的零命中是 737 条（72／7／658）。两组都不是 L1 的子集，是两个独立的「子语料零命中」口径。
- 构成：词头带假名（送り仮名形，如「策うちて」「相謂いて」「収拾す」）45 条（core_old 43、extra2 2）；全汉字 158 条（core_old 18、extra2 140）。
- 按白文命中单位数的分布：0 单位 203、1 单位 21、2–4 单位 312、5–19 单位 745、≥20 单位 790。**只命中 1–4 个单位的 333 条是「准死条目」**，不在上面任何一层里，列在这里备查（全量数字在清单文件之外，可复跑脚本取得）。
- 补充口径 L1′（白文＋訓読都零命中）：**24 条，全部在 core_old**。其余 179 条 L1 虽然白文里没有，但会经書き下し文命中（例如带假名的词头只在訓読文本里出现）——**运行时它们并非完全不可达**。

**L2（0 条）**
- L2a：AST 源码字面量 2071 条 ↔ `_ORDERED_ALL` 2071 个对象，一一对应，没有「定义了但没装进运行时结构」的条目。
- L2b：`_ORDERED_ALL` 中重复词头 0 组，所以没有被 `seen` 遮蔽的条目；NFKC＋casefold 归一后同形的组也是 0。
- 附带核实：`_OLD_FUNCTION_WORDS` 83 个成员全部对应到词头（0 个死成员）。
- 仅供参考（不算遮蔽）：core_old 26 条、extra 226 条、extra2 27 条是别的词头的子串，只在「同一位置被更长词条盖住」时让位，别处仍可命中。

**L3（43 条；硬信号 4 条，仅软信号 39 条）**

| 信号 | 级 | 判定标准 | core_old | extra | extra2 | 合计 |
|---|---|---|---|---|---|---|
| H4 | 硬 | 词头含空白或控制字符 | 1 | 0 | 0 | 1 |
| H7 | 硬 | 释义不含任何假名或汉字（纯 ASCII） | 0 | 0 | 3 | 3 |
| S2 | 软 | 读法含历史假名（ゐゑヰヱ） | 0 | 1 | 0 | 1 |
| S5a | 软 | 释义含简体字嫌疑汉字（非 JIS X 0208、可 GB2312、不可 Big5） | 4 | 0 | 12 | 16 |
| S5b | 软 | 释义含其它非 JIS X 0208 汉字（繁体・异体・生僻字，多为正当用法） | 5 | 1 | 16 | 22 |
| H1/H2/H3 | 硬 | 词头为空／读法为空／释义为空 | 0 | 0 | 0 | 0 |
| H5 | 硬 | 词头非 NFC 形 | 0 | 0 | 0 | 0 |
| H6 | 硬 | 读法完全不含假名 | 0 | 0 | 0 | 0 |
| S1/S3/S4 | 软 | 读法含汉字／含 ASCII／平片假名混用 | 0 | 0 | 0 | 0 |
| S6/S7 | 软 | 释义为占位／读法＝释义 | 0 | 0 | 0 | 0 |

- H4：`backend/glossary_lexicon.py:183` 词头「␠得べからず」带前导空格——它只能匹配「空格＋得べからず」，实际语料里 0 命中（L1）。
- H7：`backend/glossary_lexicon_extra2.py:1470-1472`「既往不咎」「駟不及舌」「粒粒皆辛苦」的释义是 Jisho 的英文词性串（如 `Expressions (phrases, clauses, etc.); …`），不是日语释义。
- S2：`backend/glossary_lexicon_extra.py:197`「居」读法 `ゐ`（文件声明是现代假名遣）。
- S5a 涉及字：诗 义 刚 创 尧 强 汉 爱 绝 荫 蔷 语 锣 问 颜 驭；S5b 涉及字多为正当的繁体／生僻字（淝 顓 簞 屢 闚 顥 鬐 等，全表见 scan_out 第 80–81 行）。**S5a/S5b 只是字面信号，是否该改由用户判断。**
- 软信号条目里有 32 条同时在 L1 外（正常命中），即 L3 大多是「在用但字段有瑕疵」，不是死条目。

**补充口径 R2：运行时露出（生产调用形，定向抽样；不计入 L1／L2／L3）**
- 做法：对「白文＋空格＋訓読」含该词头的候选单位，每条最多取 6 个等距候选，逐个调用生产入口 `llm.glossary(hakubun, kakikudashi)`（与 `main.py:481/564` 同一调用形）；至少 1 次进入返回的 hits 记为「露出过」。共调用 2734 次，测完 2047 条，超时未测 0 条（scan_out 第 104 行）。

| 口径 | core_old | extra | extra2 | 合计 |
|---|---|---|---|---|
| 有候选单位且露出过 | 174 | 288 | 1557 | **2019** |
| 有候选单位但从未露出 | 9 | 3 | 16 | **28** |
| 　其中：白文有命中（非 L1）却从未露出 | 8 | 3 | 13 | 24 |
| 　其中：L1（仅经訓読命中）且从未露出 | 1 | 0 | 3 | 4 |
| 无候选单位（＝L1′） | 24 | 0 | 0 | 24 |

- 读法：2047 条有候选单位的条目里 98.6% 在生产调用形下至少被返回过一次——词库的「实际可达率」很高。
  L1 的 203 条 = 24 条白文和訓読都零命中 + 175 条经訓読文本露出过 + 4 条有候选但从未露出。
  「从未露出」的 28 条明细在 scan_out 末尾；其中 24 条不在 L1，所以**不在全量清单文件里**。

---

## C. 抽样与全量清单

- 全量清单：`eval/n166_debt2_dead_entries.txt`（UTF-8，TSV，**235 行数据**，每行一条至少命中一层的条目）。
  列：层、来源、分组、kind、`文件:行号`、列号、`_ORDERED_ALL` 序号、词头、读法、释义、词头字数、白文命中单位数（合计／golden／night122／book）、白文＋訓読命中单位数、候选单位数、运行时实测／露出、运行时状态、信号标记、遮蔽者。
- 词库顺序＝`_ORDERED_ALL` 的运行时查找顺序（内容词先、长词先）。

**S1　清单按词库顺序的前 20 条**（清单共 235 条，取 `_ORDERED_ALL` 序号最小的 20 条）

| 序号 | `文件:行号` | 词头 | 读法 | 白文命中单位 | R2 | 层 |
|---|---|---|---|---|---|---|
| 0 | `backend/glossary_lexicon.py:136` | 苛政は虎よりも猛し | かせいはとらよりもたけし | 0 | 无候选（＝L1′） | L1 |
| 1 | `backend/glossary_lexicon.py:211` | 敢えて死を問う | あえてしをとう | 0 | 露出 | L1 |
| 2 | `backend/glossary_lexicon.py:126` | 管鮑の交わり | かんぼうのまじわり | 0 | 无候选（＝L1′） | L1 |
| 3 | `backend/glossary_lexicon.py:127` | 刎頸の交わり | ふんけいのまじわり | 0 | 露出 | L1 |
| 4 | `backend/glossary_lexicon.py:202` | 孰か学を好む | いずれかがくをこのむ | 0 | 露出 | L1 |
| 5 | `backend/glossary_lexicon_extra2.py:1452` | 一挙手一投足 | いっきょしゅいっとうそく | 0 | 露出 | L1 |
| 6 | `backend/glossary_lexicon.py:133` | 梁上の君子 | りょうじょうのくんじ | 0 | 露出 | L1 |
| 7 | `backend/glossary_lexicon.py:232` | 五十歩百歩 | ごじゅっぽひゃっぽ | 0 | 无候选（＝L1′） | L1 |
| 8 | `backend/glossary_lexicon_extra2.py:1472` | 粒粒皆辛苦 | りゅうりゅうしんく | 4 | 露出 | L3 |
| 9 | `backend/glossary_lexicon.py:103` | 策うちて | むちうちて | 0 | 露出 | L1 |
| 10 | `backend/glossary_lexicon.py:114` | 相謂いて | あいいいて | 0 | 露出 | L1 |
| 11 | `backend/glossary_lexicon.py:124` | 臥薪嘗胆 | がしんしょうたん | 0 | 无候选（＝L1′） | L1 |
| 12 | `backend/glossary_lexicon.py:128` | 蟷螂の斧 | とうろうのおの | 0 | 无候选（＝L1′） | L1 |
| 13 | `backend/glossary_lexicon.py:129` | 晏子の御 | あんしのぎょ | 0 | 无候选（＝L1′） | L1 |
| 14 | `backend/glossary_lexicon.py:130` | 糟糠の妻 | そうこうのつま | 0 | 露出 | L1 |
| 15 | `backend/glossary_lexicon.py:131` | 鼓腹撃壌 | こふくげきじょう | 0 | 无候选（＝L1′） | L1 |
| 16 | `backend/glossary_lexicon.py:134` | 朝三暮四 | ちょうさんぼし | 0 | 无候选（＝L1′） | L1 |
| 17 | `backend/glossary_lexicon.py:135` | 漁父の利 | ぎょふのり | 0 | 无候选（＝L1′） | L1 |
| 21 | `backend/glossary_lexicon.py:216` | うつくし | うつくし | 15 | 露出 | L3 |
| 22 | `backend/glossary_lexicon.py:230` | 塞翁が馬 | さいおうがうま | 0 | 无候选（＝L1′） | L1 |

S1 的直观印象：core_old 的 L1 以带假名的書き下し文形词头为主（61 条里 43 条，如「管鮑の交わり」「策うちて」「収拾す」），这类词头天然不会出现在白文里；其中一部分在訓読文本里也没出现过（＝L1′）。

**S2　清单等距抽样 20 条**（序号 round(i×234/19)，i=0..19）

| 序号 | `文件:行号` | 词头 | 读法 | 白文命中单位 | R2 | 层 |
|---|---|---|---|---|---|---|
| 0 | `backend/glossary_lexicon.py:136` | 苛政は虎よりも猛し | かせいはとらよりもたけし | 0 | 无候选 | L1 |
| 12 | `backend/glossary_lexicon.py:128` | 蟷螂の斧 | とうろうのおの | 0 | 无候选 | L1 |
| 28 | `backend/glossary_lexicon.py:238` | 酔生夢死 | すいせいむし | 0 | 无候选 | L1 |
| 65 | `backend/glossary_lexicon.py:163` | 収拾す | しゅうしゅうす | 0 | 无候选 | L1 |
| 95 | `backend/glossary_lexicon_extra2.py:175` | 黄鶴楼 | こうかくろう | 0 | 露出 | L1 |
| 150 | `backend/glossary_lexicon.py:203` | 顔回 | がんかい | 0 | 露出 | L1;L3 |
| 248 | `backend/glossary_lexicon_extra2.py:100` | 漢武 | かんぶ | 8 | 露出 | L3 |
| 293 | `backend/glossary_lexicon_extra2.py:149` | 虞舜 | ぐしゅん | 8 | 露出 | L3 |
| 630 | `backend/glossary_lexicon_extra2.py:502` | 嬰児 | えいじ | 0 | 露出 | L1 |
| 764 | `backend/glossary_lexicon_extra2.py:639` | 変動 | へんどう | 0 | 露出 | L1 |
| 895 | `backend/glossary_lexicon_extra2.py:770` | 胡馬 | こば | 6 | 露出 | L3 |
| 961 | `backend/glossary_lexicon_extra2.py:839` | 一瓢 | いっぴょう | 30 | 露出 | L3 |
| 1051 | `backend/glossary_lexicon_extra2.py:929` | 労苦 | ろうく | 0 | 露出 | L1 |
| 1182 | `backend/glossary_lexicon_extra2.py:1060` | 意気 | いき | 0 | 露出 | L1 |
| 1267 | `backend/glossary_lexicon_extra2.py:1145` | 殺気 | さっき | 0 | 露出 | L1 |
| 1421 | `backend/glossary_lexicon_extra2.py:1299` | 腰間 | ようかん | 0 | 露出 | L1 |
| 1501 | `backend/glossary_lexicon_extra2.py:1379` | 郷関 | きょうかん | 0 | 露出 | L1 |
| 1605 | `backend/glossary_lexicon_extra2.py:1504` | 哀号 | あいごう | 0 | 露出 | L1 |
| 1701 | `backend/glossary_lexicon_extra2.py:1605` | 遅遅 | ちち | 0 | 露出 | L1 |
| 2004 | `backend/glossary_lexicon.py:85` | 犹ほ | なおほ | 0 | 无候选 | L1 |

S2 的直观印象：extra2 的 L1 是两字汉语词（嬰児・変動・労苦・意気・殺気・腰間・郷関・哀号・遅遅 等），白文里没出现过，但都在訓読文本里出现过并会被返回；L3 多是释义里混进简体字的在用条目。

> 「露出」＝R2 在抽样的候选单位里至少被返回 1 次；「无候选」＝白文和訓読都零命中（L1′）。全库前 20 条的对照表见 scan_out 的 S3。

---

## D. 局限

1. **「评测语料零命中」不等于「无用」**。语料只是仓库里的 19 个文件、约 249 万字白文，以 kanbun.info 的故事・論語等为主；生僻词、别体字、只在特定篇章出现的词天然覆盖不到。
2. **L1 里有 179 条会经書き下し文命中**（L1′ 只有 24 条），运行时查找文本是「白文＋訓読」，所以 L1 的多数条目对用户仍可能是可达的。
3. **语料本身的质量未校验**：book.md 的 OCR 行原样使用，没有去掉 markdown 标记、ruby 夹注或 OCR 噪声；异体字（如「戰／战」「堂堂／堂々」）会使词头匹配漏掉。
4. **匹配是子串精确匹配**：单字词头（如「人」「不」）几乎必然命中，两字以上词头只要语料里出现过一次就不算 L1。所以 L1 的比例（9.8%）是「语料覆盖」的下界信号，不是词条价值的度量。
5. **L3 只收能自动判定的字面信号**；读音、释义内容是否正确完全不在本次范围（全部词库都标注「未人工校对」）。
6. R2 是定向抽样（每条最多 6 个候选单位），不是全量；它衡量的是「在这批语料上生产入口是否返回过该词」，与线上真实输入的分布无关。

---

## E. 未实测／不确定

1. **全量 pytest 未跑**（按要求留给主会话）。`len(LEXICON_EXTRA2)==1573`、`len(_ORDERED_ALL)==2071` 两处断言只亲读了 `tests/test_night137_dict_expand.py:25-26`；其余引用词库符号的测试（`tests/test_night75/77/79/80/82/89/127/129_batch1-6/129_totals/130/138`）只做了文件级 grep 确认「有引用」，**没有逐条读它们的断言值**。
2. **`tools/verify_readme_facts.py` 的期望值未读源码**。只 grep 了 `2071|1573|lexicon|_ORDERED_ALL|glossary`，0 命中；不确定它是否以别的写法间接依赖词库条数。
3. `tools/accept_night.py` 只看到注释里的「词库 2071」（`:104`、`:106`），未确认是否有可执行的数值校验。
4. **L1 条目「是否真的无用」未做人工判断**：没有逐条查辞书、没有判断是否生僻词。
5. 前端是否另有一份词库或字典数据：未排查。
6. `eval/import_pid_9973821/book.md` 用的是工作区已修改版本，与 HEAD 的差异未查看。
7. S5a／S5b 的 GB2312／Big5 判别是启发式，个别字归类可能有误（例如「异」「晚」落在 S5b，但它们也是简体或异体形）。
8. 生产调用的输入粒度未实测：R2 以「1 个语料单位＝1 次调用」近似，用户整段输入时 top-5 截断会更强。
9. 没有加载 OCR 模型，没有对外发请求（进程内 `socket.connect` 与 `llm._chat_request` 被替换为直接抛错；`llm._has_key()` 为 False）。
10. 过程说明：扫描脚本共跑了 7 次，前 6 次的产物已被覆盖——第 1 次（01:32–01:39）的 S4 把读法分隔符「・」误判成片假名（多报 110 条）；第 2 次因语法错误中止；第 3 次因抽样格式串类型错误中止；第 4 次的 R2 候选单位因偏移量错位而无效；第 5 次因注释行吞掉下一行语句中止；第 6 次成功；第 7 次只是在末尾追加 R2 明细。**现在盘上的两个输出文件由最终脚本一次跑出**（scan_out 首行是开始时间、末行是结束时间）。L1／L2 与 L1′ 的数字在第 1 次和最终次的输出里一致（203／0／0 与 24）；L3 因修正 S4 由 150 变为 43。
11. 用时超出 35 分钟预算（实际约 61 分钟，01:15–02:16），主要花在扫描脚本的修正与重跑上（单次扫描 2.5–7 分钟）。

---

## F. 可选处置方案（只列选项，不替用户做决定）

| 方案 | 要动的文件 | 牵连 |
|---|---|---|
| **F1 保持现状** | 无 | 无。L1 的 203 条继续留在词库里（其中 179 条仍可经訓読文本命中）；L3 的 43 条字段瑕疵继续存在 |
| **F2 只出清单归档** | 只决定是否 `git add` 这 4 个 `n166_debt2_` 文件 | 代码、测试、README 都不动；清单会随语料变化过期，需复跑脚本刷新 |
| **F3 只修 L3 的字段值（条数不变）** | `backend/glossary_lexicon.py:183`（前导空格）、`backend/glossary_lexicon_extra2.py:1470-1472`（英文释义）、`backend/glossary_lexicon_extra.py:197`（ゐ）、S5a 的 16 条释义 | 不触发 `len(_ORDERED_ALL)` 类断言。但 `glossary_lexicon_extra.py:2` 与 `glossary_lexicon_extra2.py:2` 都写明「自动生成，请勿手改」：extra 的生成源是 `eval/lexicon_extra_src.txt`＋`tools/build_lexicon_extra.py`，extra2 是 `tools/night79_build.py`／`night129_build.py`；N137 三条另在 `eval/night137_jisho_validated.json`，`tools/night137_register.py:148-149` 有释义 round-trip 比对。只改生成物不改生成源，下次重建会被冲掉 |
| **F4 低频词移到单独文件、延迟加载** | 新建一个词库模块；`backend/glossary_lexicon.py`（迁出条目、`_OLD_SIZE:264`）；`backend/glossary_lexicon_extra2.py:1647-1652`（`_ordered_all` 装配）；`backend/llm.py`（按需合并） | 条数断言全部要改：`tests/test_night137_dict_expand.py:25-26`（1573／2071）；README 的「2071」三处（`README.md:10/28/149`）；`tools/accept_night.py` 注释；历史报告里的 2071／498／207。`tools/night127_dead_build.py`、`night129_build.py` 这类「字节精确重建」工具假定条目都在原文件，需逐个确认（未实测） |
| **F5 删除全部 L1（203 条）** | 三个词库文件（core_old 61、extra2 142） | 除 F4 的牵连外，条数变成 207→146、1573→1431、`_ORDERED_ALL` 2071→1868，所有写死条数的测试与文档数字都要连锁修改。extra2 是 N79→N137 逐批追加的生成物，删条目会让各批次的条数断言（`test_night79/80/82/89/129_totals`，未逐条读；`test_night137_dict_expand.py:25-26` 已读）一起失效；extra 的 291 条 L1 为 0，不受影响 |
| **F6 只删「白文＋訓読都零命中」的 24 条** | `backend/glossary_lexicon.py`（全部在 core_old） | 最小的删除集，但牵连同类：`len(GLOSSARY_LEXICON)` 498→474、`_OLD_SIZE` 207→183、`_ORDERED_ALL` 2071→2047，对应的测试断言与 README 数字都要改（N127 删 2 条时就是逐个置换断言的先例，见 `REPORT_NIGHT127.md:64`） |

**本次没有执行以上任何一项。**
