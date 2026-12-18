# Night 169 报告：假名主导文本给現代語訳＋語釈

**日期**：2026-12-13
**性质**：实施夜（续跑）。任务书在本会话链第 1 轮续跑下达；进场时上一会话（01:34–02:00）已完成主体实现并留证，但报告／SHIFT_LOG／提交三缺。本轮＝复核实现→修缺陷→终测→验收门→报告→一次提交。
**会话起点**：master `c8df9c9`（N167+N168）＝`origin/master`（ahead 0，用户已推）。

## 0. 结论

任务书改动清单 5 项全部落地并通过验收：离线全量 pytest **709→715 passed**；verify **28/28**；tsc／`npm run build` 退出码 0；验收门 7 项＝5 PASS／1 SKIP／repo_clean FAIL（提交前试跑与提交后复跑各一次，见 §5）。**一个 commit，不 push。**

行为变化（任务书预期内，用户可见）：真·假名／訓読体输入不再返回空结果，而是 kakikudashi＝原文直出＋現代語訳＋語釈；同时**该路径从免费变为计费**（配额预占/结算、落库、调 LLM）。kanbun 路径零改动——程序化审计证明 llm.py 的 kanbun 模板常量与 6 个底层函数相对 HEAD 逐字一致（§4）。

## 1. 起点锚与进场状态

| 项 | 实测值 |
|---|---|
| HEAD | `c8df9c9d9b1869d31082dae1b9f28e637acc156f`（N167+N168） |
| origin/master..HEAD / HEAD..origin/master | 0 / 0 |
| 基线 pytest | 709 passed in 98.58s（`eval/n169_pytest_baseline.txt`，01:34:11，env 已清 KANBUN_LLM_*） |
| 进场已跟踪改动 | 上一会话的 N169 文件 9 个＋既有 `eval/import_pid_9973821/book.md`（原样保留、不纳入提交） |

上一会话已完成（进场实测，非凭记忆）：`backend/llm.py`（input_mode="kana" 双模板）、`backend/main.py`（无尾段 kana 路径＝配额→直出→LLM→落库）、`frontend/src/App.tsx`（KANA_NOTE 新文案＋kana 响应上屏）、`tests/test_night169_kana_llm.py`（5 条）、`tests/test_api.py`／`tests/test_night115_strip.py`／`tests/test_night84_empty_got.py`（旧断言随行为更新）、`tools/accept_night.py`（假名冒烟期望更新）、README（714）；存证 pytest 714／verify 28/28／npm build；验收门 01:55（fail=2）与 02:00（fail=1）两行已入 ACCEPT_LOG。

进场发现并处理的三个问题：

1. **`eval/accept_night_169.json` 损坏**：165,515 B，严格 json 解析在 char 512 报 `Invalid control character`——门自身的控制台输出（`=== accept_night.py Night 169 ===`…）从 JSON 串值中段拼入。成因未留痕（推断为上一会话把门的标准输出重定向到了同名文件，PowerShell 流式写与门自身的文件写叠加）。本轮重跑门已重写为合法 JSON（167,298 B）。
2. **kana 提示词措辞三处**：①「假名混じり」用了简体「假」（日语应为「仮」）；②两模板共用一个含「…訳すこと」的 hint，对語釈模板是误导任务句；③模板只说「訓読体」，未覆盖任务书的「訓読体/假名文」。→ 拆成共用说明段 `_KANA_MODE_CONTEXT`＋各模板自己的任务句（§2.1）。
3. **前端三情形判别缺陷（本轮复核发现并修复）**：判别键从「kakikudashi 是否为空」改成「有无返り点」后，N84 短尾段直出（无返り点、kakikudashi＝尾段）被误判为纯假名，`KANA_RUBY_PASSTHROUGH_NOTE` 成死分支（§2.3）。

另：HEAD 的 README「テスト」行停在 679（N167/N168 实数 709 未回填），本夜随 715 一并修正。

## 2. 改动清单

### 2.1 backend/llm.py（+57 −9）
- `modern_translate(hakubun, kakikudashi, input_mode="kanbun")`／`glossary(hakubun, kakikudashi="", input_mode="kanbun")`：加可选参，默认 kanbun。
- kana 模式用 `MODERN_PROMPT_TEMPLATE_KANA`／`GLOSSARY_PROMPT_TEMPLATE_KANA`（`{hakubun}` 槽填原文，**无書き下し文槽**），共用说明段 `_KANA_MODE_CONTEXT`＝「入力は漢文訓読体または仮名文（かなを主とする原文）で、白文と書き下し文の区別がない。書き下し文への変換は行わないこと。」；現代語訳模板任务句＝「原文をそのまま現代日本語の自然な文に訳すこと」，語釈模板任务句＝「原文から語を選ぶこと」。
- kanbun 分支提示词与底层（guardrail／_chat／fallback／JSON 洗浄）一字未动（§4 审计）；离线分支（无 key→modern 占位／glossary 查词库）一字未动。

### 2.2 backend/main.py（+41 −7）
- 无尾段 kana 路径（原 518-531 直接 return、三字段全空、不计费）改为：`count_effective_chars(text)`→`db.reserve_quota` 预占（429 形状与引擎分支逐字段同：message/limit/used/requested/reset_at）→ `kakikudashi=text` 直出、kaeriten 空 → `llm.modern_translate(text, text, input_mode="kana")`／`llm.glossary(text, text, input_mode="kana")` → `db.save_kundoku(text, "", text, …)`（失败只记日志、API 照常返回）→ note 新文案＋DISCLAIMER。`text_type` 仍 `"kana"`，响应形状不变（`request_id` 由空变为有值）。
- LLM 段异常时 `db.release_quota` 并返 500；llm 函数自身吞异常（返回错误串/错误条目），故实际几乎不会触发 release——与 N84 尾段路径「先 commit 后调 LLM」不同，本路径 commit 在 LLM 之后，语义见 §3。
- N84 尾段路径（459-517）与 engine 分支（567+）零改动；`KANBUN_TIMING` 日志行措辞随行为更新；过时注释「无尾段（真·假名文本）保持原行为：空串」改为指向 N169 路径。

### 2.3 frontend/src/App.tsx（+15 −6）
- kana 响应改为上屏：`setResult(data)`＋`setLastRequestId(data.request_id)`——①返り点／②書き下し文（原文直出）／③現代語訳／④語釈全部展示。此前（N167 起）kana 一律 `setResult(null)` 只显示红字说明，后端已算好的结果（含 N84 尾段訓読结果）不上屏。
- 红字 `KANA_NOTE` 改口径：「かなを主とするテキスト…は漢文訓読の対象外のため、訓読変換は行いません（書き下し文は原文のまま表示）。代わりに現代語訳と語釈のみ表示しています。」
- 三情形判别（不读后端中文 note，按返回形状）：**无返り点且 `kakikudashi === hakubun`**＝纯假名→KANA_NOTE；**有返り点**→KANA_RUBY_KUNDOKU_NOTE；**无返り点但 kakikudashi 只是尾段**→KANA_RUBY_PASSTHROUGH_NOTE。node 直测 App.tsx 源码：4 种后端返回形状全对、三分支均可达（§4）。

### 2.4 tests（净增 6 条＝715；既有 3 处随行为更新）
- `tests/test_night169_kana_llm.py`（新，6 条）：①kana 样例响应（kakikudashi＝原文、modern/glossary＝mock 值、request_id 非空、两 LLM 以 `input_mode="kana"` 各调一次）；②配额扣费（committed＝有效字符数、reserved 归零）；③额度不足 429（形状逐字段断言）且不调 LLM；④纯漢文回归走引擎；⑤kana 提示词单元（KANA 模板、只填原文槽、无「書き下し文:\n」槽；kanbun 模式仍走白文/書き下し文模板）；⑥离线口径（无 key：modern＝占位、glossary 走词库且 `_chat` 不被调用、仍扣配额并落库）。⑤为上一会话 5 条＋本轮补的槽位断言，⑥为本轮新增。
- `test_api.py::test_kana_routing`、`test_night84_empty_got.py::test_true_kana_text_unchanged`、`test_night115_strip.py`：旧断言 `kakikudashi == ""` 更新为原文直出（任务书明示的行为变更）；N84 ruby 路径断言一字未动。

### 2.5 tools/accept_night.py（+3 −1）
- 引擎冒烟的假名分流期望 `kk == ""` 更新为 `kk == 原文`（验收门与新行为对齐）。

### 2.6 README（4 行）
- 「テスト」行 679→**715 passed**（N169 で 6 件追加；回填 N167/N168 漏更的 709）；`tests/ pytest 715 条`；`KANBUN_KANA_RATIO` 行与「既知の限界」#4 改为新口径（訓読しない＝書き下し文は原文のまま＋現代語訳・語釈のみ提供）。

### 2.7 SHIFT_LOG / ACCEPT_LOG
- SHIFT_LOG 按 N169 追加开工心跳（13:32）与收工心跳；追加为字节安全（前缀逐字节不变断言、byte807=41 守恒、236,559 B→追加）。
- ACCEPT_LOG 追加 3 行：01:55:43 fail=2、02:00:41 fail=1（均为上一会话提交前试跑）、13:38:02 fail=1（本轮提交前试跑，最终代码）；§5.2 的提交后复跑行随 amend 一并入库。

## 3. 行为变化与风险（用户可见）

| 场景 | N168 及以前 | N169 起 |
|---|---|---|
| 真·假名／訓読体输入（无 ruby 尾段） | kakikudashi/modern/glossary 全空，前端只有红字说明 | kakikudashi＝原文直出、現代語訳＋語釈上屏，request_id 落库入履歴 |
| 配额 | 免费（不预占、不落库） | 按有效字符预占/结算（同引擎分支口径）；不足返 429（含 reset_at） |
| 离线（无 LLM key） | — | modern＝「LLM 未接続（準備中）」占位、glossary＝词库命中，**仍扣配额**——生产如实口径 |
| N84 短尾段直出／引擎返空兜底 | 前端只有红字（结果不上屏） | 结果上屏＋红字（§2.3 副作用，如实写） |
| 履歴 | kana 请求不留记录 | kana 请求入履歴（書き下し文栏＝原文、返り点栏空） |

风险与边界（如实写）：
- 输入约 ≥3,900 有效字符时，llm 层 Guardrail（单次 4,000 字符）把 LLM 调用拒绝成错误串/错误条目，但配额照扣——与 kanbun 路径既有行为一致，本夜未改。
- kana 路径不走行级缓存：同文重复提交重复计费（此前免费路径无缓存概念，保持简单）。
- kakikudashi＝原文直出，不做旧字体→新字体显示转换（`ortho` 参数对 kana 路径不生效，与 hakubun 回显一致）；是否对直出文本做显示转换待拍板。
- 語釈离线词库按子串匹配，假名文本可能命中单字/误命中（实测「取（と）」命中「竹取」）——既有词库行为非本夜引入，LLM 提示词中仅作参考。
- 配额语义差异：N84 尾段路径先 commit 再调 LLM，N169 路径 LLM 返回错误串也算成功后 commit（llm 不抛异常，release 分支实际不可达）。

## 4. 验证（全部实测存证）

| 项 | 结果 | 存证 |
|---|---|---|
| 离线全量 pytest | **715 passed** in 95.17s（基线 709；env 已清 KANBUN_LLM_*；stderr 0 B） | `eval/n169_pytest_final2.txt`（基线 `eval/n169_pytest_baseline.txt`） |
| verify（README 数字对照） | **28/28 对上**（含「**715 passed**」） | `eval/n169_verify2.txt` |
| `tsc --noEmit` | 退出码 0 | `eval/n169_tsc.txt` |
| `npm run build` | 退出码 0；JS `index-Do2Wot7u.js` **261,690 B**（gzip 80.92 kB）／CSS 6,818 B／index.html 394 B | `eval/n169_npm_build.txt` |
| kana 端到端冒烟（临时库＋桩 LLM，`python -I`） | 200；kakikudashi＝原文；modern/glossary＝桩值；request_id=1；配额 committed=20/5000；离线词库 [遠, 我]；全部断言过 | `eval/n169_kana_smoke.txt` |
| 提示词审计（AST 对照 HEAD） | kanbun 侧：模板 2＋常量 8＋函数 6 逐字一致（A_OK=True）；kana 提示词全文落盘、无書き下し文槽、≤4,000 字符；离线不触达 `_chat` | `eval/n169_prompt_audit.txt` |
| 前端 note 映射核对（node 直测 App.tsx 源码切片） | 纯假名／ruby 重訓読／引擎返空兜底／N84 短尾段 4 形状全对；三分支均可达 | `eval/n169_note_mapping.txt` |

## 5. 验收门 tools/accept_night.py 169

### 5.1 提交前试跑（13:38:02，最终后端代码）
verdict **FAIL（fail=1 skip=1，95.7s）**：`repo_clean` FAIL＝本夜 9 个待提交文件＋既有 book.md（验收门自身产物 ACCEPT_LOG.md 不计脏）；`pytest` PASS（715 passed＝715 collected，65.8s）；`eval_integrity` SKIP（未登记评测归档，与 N164–N168 一致）；`rule_regression`／`engine_smoke`（含假名分流新期望）／`perf_envelope`（短句中位 9ms）／`order_rate`（off 98.57%／on 98.63%，基线差 +0.00pp）全 PASS。

历史行（如实）：01:55:43 fail=2（repo_clean＋1 项；推断为假名分流期望未更新——`tools/accept_night.py` 的修改时间 01:57:34 夹在两次运行之间，无直接存证，推断已注明）；02:00:41 fail=1（repo_clean）。

### 5.2 提交后复跑（13:49:47，工作树＝提交内容＋既有 book.md）
verdict **FAIL（fail=1 skip=1，98.4s）**：唯一 FAIL 仍为 `repo_clean`，但已跟踪未提交改动从 10 个降到 **1 个**（既有 `eval/import_pid_9973821/book.md`）——即本提交完整、交付文件全部入库；其余 6 项同 §5.1（pytest 715＝715 collected，76.0s；perf 短句中位 11ms）。本行与重写的 `eval/accept_night_169.json`（166,583 B）已随同一提交 amend 入库。

## 6. 文件变更（git diff --numstat，提交内容）

| 文件 | +added | −removed | 备注 |
|---|---|---|---|
| backend/llm.py | 57 | 9 | input_mode＋kana 双模板 |
| backend/main.py | 41 | 7 | 无尾段 kana 路径重写 |
| frontend/src/App.tsx | 15 | 6 | kana 上屏＋文案＋判别修复 |
| tests/test_api.py | 2 | 3 | kana 断言随行为更新 |
| tests/test_night115_strip.py | 4 | 2 | 同上（只锁 ruby 路径） |
| tests/test_night84_empty_got.py | 5 | 2 | 同上 |
| tests/test_night169_kana_llm.py | 新 7,828 B | — | 6 条新测试 |
| tools/accept_night.py | 3 | 1 | 假名冒烟期望 |
| README.md | 4 | 4 | 数字＋两处口径 |
| ACCEPT_LOG.md | 4 | 0 | 门运行记录（01:55／02:00／13:38／13:49） |
| SHIFT_LOG.md | 4 | 0 | 开工＋收工心跳各一对（分隔行＋内容行） |
| REPORT_NIGHT169.md | 新 | — | 本报告 |
| eval/accept_night_169.json | 新 167,298 B | — | 门机器读产物（随提交入库） |
| eval/import_pid_9973821/book.md | — | — | 既有未提交改动，**不纳入提交** |

关键文件 SHA-256（工作树，报告定稿时）：

| 文件 | 字节 | SHA-256 |
|---|---|---|
| backend/llm.py | 12,541 | `12a8712aadb9508dbea5a18d213a067ca63696445b49493f39a6ba90527b9fc0` |
| backend/main.py | 73,543 | `82d79d2364ddec974cfc1a4b404d92457ba846218a6e83d73d78511d614f4804` |
| frontend/src/App.tsx | 75,356 | `0267cfea0d58c4235309a85c08af9e39ff6db218e0262122f2289c71a1bb73d2` |
| tests/test_night169_kana_llm.py | 7,828 | `22f42fc76ef8351fc23e079d23d5a367ccd1b1b82f44690eca3ca479cfe48ca5` |
| tests/test_api.py | 9,813 | `82860707aa540a7daee592eda38a5775f40e4f5c7e32a1967c33aafcf83acb1c` |
| tests/test_night115_strip.py | 9,140 | `a074b15334d409bd5bccb589eacd5f7b3d3da297a2d68654538aef57d3a6f5c5` |
| tests/test_night84_empty_got.py | 6,462 | `8ff2a32b3a492ec63fc2c55508213b1d63ebafd173d2435a0ff5f040656e7e25` |
| tools/accept_night.py | 46,350 | `ef898182dcbc0ad0d2ed996f58d73273889428844e50d6d7d9dde942d06c2f11` |
| README.md | 26,674 | `e9a201708151673d970b29c3832df2c2fc64d9606882da397d50a764a42d449b` |

## 7. 未做与遗留（待拍板）

- 未做浏览器实开：渲染逻辑以代码走读＋node 直测 App.tsx 源码代替；tsc／npm build 通过。
- 待拍板：①kana 直出文本是否做新字体显示转换（ortho 现不生效）；②LLM Guardrail 拒绝（≥4,000 字符）时是否退还配额（两路径同）；③語釈离线词库的子串误命中（如「取」←「竹取」）是否收紧。
- README「テスト」行 N167/N168 漏更（679 vs 实数 709），本夜回填——后续夜注意该行与 `tests/` 行同步。
- 上一会话的 `eval/n169_pytest_after.txt`／`n169_pytest_final.txt`（714）保留作过程存证；最终口径以 `n169_pytest_final2.txt`（715）为准。

## 8. 交付

一个 commit `N169: …`（代码＋测试＋README＋ACCEPT_LOG＋`eval/accept_night_169.json`＋本报告＋SHIFT_LOG 心跳），不 push。全程未触碰：规则/词库/golden expected/`detect_text_type` 阈值/N84 尾段路径/engine 分支。
