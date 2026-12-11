# REPORT_NIGHT164 — 上线前全量验证＋工程债小项（周末三夜之 1）

执行：ZCode 单会话（GLM-5.4）。开工 2026-12-11 23:02（+0800），收工 2026-12-12 00:03。工作目录 D:\kanbun-kakikudashi。
本夜只做验证与文档/测试债，不开新功能；词库／规则／golden／期望评测输出一字未动。

## 0. 结论

| 项 | 结果 |
| --- | --- |
| 起点锚 | master＝0858c0a，与 origin/master 同步（ahead 0 / behind 0）；已跟踪改动只有 `eval/import_pid_9973821/book.md` —— 与任务书一致 |
| 第 1 步 全量验证 | 离线 pytest **659 passed**；verify **28/28**；accept 164 **FAIL（fail=1 skip=1）＝仅 repo_clean FAIL、eval_integrity SKIP** —— 三项均与预期一致 |
| 第 2 步 README 头部 | 只改第 14 行时效行；改后 verify 仍 28/28 |
| 第 3 步 ROADMAP | 补 Night 123、125 两行（报告文件都在） |
| 第 4 步 flaky | 已复现并修复，修法①（隔离 LLM 调用），结果是 **pass 不是 skip**；带假值跑 `tests/test_api.py` 16 passed；离线全量仍 659 passed |
| 提交 | 一次提交到 master，不推；book.md 不在提交里 |

**三处与任务书字面不一致，请先看这里：**

1. **flaky 不是 `test_db_persistence` 一条的问题，作用域因此比任务书写的大。** 带假值复现时，该文件里排在它前面的 `test_kundoku_classic`、`test_kanbun_not_misrouted` 各挂 85 秒，`test_ortho_shinjitai`、`test_merge_proper_noun` 各挂 171 秒。原因是 `/api/kundoku` 每次成功请求都会调 LLM，全套 9 个文件至少 42 处调用都受影响。只修一条测试达不到任务书自己的验收（「带 dummy 变量跑该测试文件不挂」），所以我把隔离放在了根 `conftest.py`（整套测试与宿主 LLM 变量无关），而不是只改这一条测试。详见 §5.3；如果你只要文件级，把那段从 `conftest.py` 挪进 `tests/test_api.py` 即可。
2. **`tools/verify_readme.py` 不存在。** 实际文件是 `tools/verify_readme_facts.py`，28/28 就是它跑出来的。
3. **golden 13.453 做了引擎现跑**（任务书第 1 步只列三项，这条是起点锚里的数，按「不许抄旧数」补测）。现有工具 `tools/night135_golden_vs_n122.py` 我没有直接用：按代码（`backend/db.py:538-540`，访客日配额 5000 字）推断它跑几百行就会被 N162 加的配额打成 429，而且不隔离数据库——这是读代码的推断，没有实跑验证。所以另写了 `eval/n164_golden_live.py`（临时库＋配额记账置空，训读链路原样）。结果见 §2.4。

## 1. 起点锚核对（23:02）

| 项 | 实测 |
| --- | --- |
| HEAD | `0858c0a0e3d7d4230ed4d41e12f8c4d0c58100cc` N163: 前端收口与上线准备 |
| 与远端 | `git rev-list --left-right --count origin/master...master` ＝ `0 0` |
| 已跟踪改动 | 仅 ` M eval/import_pid_9973821/book.md`（整夜未碰，保持未提交） |
| 未跟踪条目 | 1327（开工时） |
| git 身份 | wang / wang@local |

shell 实际是 Git Bash，不是 PowerShell；命令用 `export PATH="/d/Python312:/d/Python312/Scripts:/d/Git/cmd:…$PATH"`，效果与任务书的 PowerShell 前缀相同。

## 2. 第 1 步 全量验证

全部在改动任何文件之前跑，环境均为 `env -u KANBUN_LLM_API_KEY -u KANBUN_LLM_BASE_URL -u KANBUN_LLM_MODEL`。

### 2.1 离线全量 pytest

- 命令：`python -m pytest tests -q`，23:05:08 → 23:07:20
- 输出末行：`659 passed in 113.33s (0:01:53)`，退出码 0
- 证据：`eval/n164_pytest_offline.txt`

### 2.2 verify

- 命令：`python tools/verify_readme_facts.py`（任务书写的 `tools/verify_readme.py` 不存在），23:07:50 → 23:08:06
- 输出：`pytest --collect-only: 659 tests`；`README 比对: 28/28 对上`，退出码 0
- 证据：`eval/n164_verify_readme_step1.txt`

### 2.3 accept 164

- 命令：`python tools/accept_night.py 164`，23:08:08 → 23:10:12
- 输出：`verdict: FAIL  (fail=1 skip=1, 123.0s)`

| 门 | 状态 | 实测 |
| --- | --- | --- |
| repo_clean | FAIL | 已跟踪文件有未提交改动 1 个 ＝ `eval/import_pid_9973821/book.md`（accept JSON 的 `tracked_changes` 里只有这一条） |
| pytest | PASS | 659 passed = 659 collected（91.4s，收集 15.2s） |
| eval_integrity | SKIP | Night 164 未登记评测归档文件；golden_2000 2000 条、id 唯一、前 1000 条与 golden_1000 逐字段一致 |
| rule_regression | PASS | Rule C' 护栏正常；ふ→う／は曰く 正常；正字化幂等；合并词表 21 条 |
| engine_smoke | PASS | 健康检查／经典句／合并／正字化／假名分流／空输入全部符合约定 |
| perf_envelope | PASS | 短句中位 11ms（三次 13.0／11.0／7.0；包络 3000ms） |
| order_rate | PASS（只测量） | off 481/488 ＝ 98.57%（基线 98.57%）；on 503/510 ＝ 98.63%（基线 98.63%）；严格层 296/296 ＝ 100% |

- 按任务书，`repo_clean` FAIL 与 `eval_integrity` SKIP 都在预期内，未做任何处理，没有删 ACCEPT_LOG 行。
- 本夜没有登记 `NIGHT_ARTIFACTS[164]`，没有改 `tools/accept_night.py`。
- 新增一行：`| 2026-12-11T23:10:12 | 164 | FAIL | fail=1 skip=1 | 123.0s | accept_night_164.json |`
- 产物：`eval/accept_night_164.json`（153808 字节，SHA-256 `443c1c0ba5b335aac4914595f12a3cee77f38ae7376ac79acdbc524361ec690d`）；终端输出 `eval/n164_accept_stdout.txt`

### 2.4 起点锚里的另外两个数（补测）

- **词库 2071**：`len(_ORDERED_ALL)` ＝ 2071，唯一词形 2071（与 `tests/test_night137_dict_expand.py:26` 的断言同口径）。证据 `eval/n164_lexicon_count_out.txt`。
- **golden 13.453**：
  - 归档口径（verify 读 `eval/night122_results_4000.json` 重算）：`total=4000 n=4000 exact=24 avgDist=13.453 errors=0`。
  - 引擎现跑 golden_4000（23:45:51 → 23:49:13，201.5s）：HTTP 200 ×4000；`engine OK 4000 / error 0 / exact 24/4000 / avgDist 13.453 / sum 53813 / diffs vs night122=0`，与归档 summary（n 4000／exact 24／avg 13.453／sum 53813）逐项相同。证据 `eval/n164_golden_live_4000.txt`。
  - 引擎现跑 golden_8165（23:50:55 → 23:58:09，434.2s）：HTTP 200 ×8165；`engine OK 8165 / error 0 / exact 30/8165 / avgDist 13.453 / sum 109843 / diffs vs night122=0`，与归档 summary（n 8165／exact 30／avg 13.453／sum 109843）逐项相同。证据 `eval/n164_golden_live_8165.txt`。
  - N140–N163 的报告里，有「引擎现跑、与 night122 归档 diff 0」记录的最近一夜是 N152（12-05）；N153–N163 的报告里没有现跑记录，accept 的 `eval_integrity` 都是 SKIP，所以补了这一项。

## 3. 第 2 步 README 头部

只改 `README.md` 第 14 行，正文数字表没动：

- 改前：`## 数字（2026-12-02 時点、Night 133（分支 night132-u7232-followup、wrap-up a42bce3）のコード／アーカイブから実測）`
- 改后：`## 数字（2026-12-11 時点、Night 164（起点 master 0858c0a）のコード／アーカイブから実測。pytest 全量 **659 passed** は同日オフライン実測）`

- `git diff --numstat README.md` ＝ 1 增 1 删。
- 数字表里的「テスト」行本来就是 **659 passed**，与今晚实测一致，无需改。
- 改后 verify：`README 比对: 28/28 对上`，退出码 0（`eval/n164_verify_readme_postfix.txt`）。
- 头部写的是起点 0858c0a 而不是本夜提交号（提交号在提交前不存在）。

## 4. 第 3 步 ROADMAP

`REPORT_NIGHT123.md`、`REPORT_NIGHT125.md` 都在，两行都补了：

| 行 | 插入位置 | 字节 | 内容来源 |
| --- | --- | --- | --- |
| Night 123 | 第 152 行（Night 122 与 124 之间） | 1577 | REPORT_NIGHT123.md |
| Night 125 | 第 154 行（Night 124 与 126 之间） | 1685 | REPORT_NIGHT125.md |

- 行首格式与相邻行一致（`- 状態: DONE - Night 123(2026-11-29,…):…`）。
- `ROADMAP.md` 107445 → 110711 字节；`git diff --numstat` ＝ 2 增 0 删；工作区仍是 CRLF。
- 用字节级脚本插入（`eval/n164_roadmap_rows.py`），断言「去掉这两行后与原文件逐字节相同」后才写盘。
- 两行里的数字（pytest 526、golden 13.453 等）是那两夜报告里的历史数字，**按报告转述，今晚没有重测也无法重测**。

需要你知道的一点：N123、N125 都是合并夜，而 ROADMAP 一直有「合并夜不写自夜行」的惯例（REPORT_NIGHT123 §4 坑位④、REPORT_NIGHT125 §0-3）。现状核对：合并夜 100/101/105/106/108/110/112/114/117/120/128 同样没有行，Night 130 之后一行都没有。本夜只按任务书补这两行，其余没动——要不要把其余合并夜也补上，见 §8。

## 5. 第 4 步 flaky

### 5.1 复现（修复前）

假值：`KANBUN_LLM_API_KEY=dummy-n164-key`、`KANBUN_LLM_MODEL=dummy-n164-model`，基地址分两种「不可达」：

- 超时型：`http://192.0.2.1:9/v1`（RFC 5737 文档地址，连接挂到超时）
- 被拒型：`http://127.0.0.1:9/v1`（本机无监听端口，连接被拒）

**比任务书多设了一个变量**：`KANBUN_LLM_FALLBACK_BASE_URL` 也指到同一个假地址。原因是 `backend/llm.py:_chat` 在主路由失败后会回落到真实的 Kaggle 网关，只设三个变量的话，带假 key 的请求会打出去。真 key 在子进程环境里先剥掉、未使用。驱动脚本是 `eval/n164_repro.py`（带墙钟上限、逐测试计时，被杀也能留下卡点）。

| # | 范围 | 假基地址 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| R2 | 单跑 `test_db_persistence` | 超时型 | **PASSED，但该测试耗时 96.95s** | `eval/n164_repro_R2_single_timeout.txt` |
| R3 | 整个 `tests/test_api.py` | 超时型 | 560s 被杀。`test_health` 16.4s（引擎加载）→ `test_kundoku_classic` **85.50s** → `test_kanbun_not_misrouted` **85.21s** → `test_ortho_shinjitai` **171.49s** → `test_merge_proper_noun` **170.90s** → 前面这些合计 529.5s 后才轮到 `test_db_persistence`，它跑了 12.6s 时被杀 | `eval/n164_repro_R3_file_timeout.txt` |
| R4 | 整个 `tests/test_api.py` | 被拒型 | 16 passed in 136.27s；每个打接口的测试 8.4–27.1s | `eval/n164_repro_R4_file_refused.txt` |
| R1 | 单跑 `test_db_persistence` | 被拒型 | PASSED，该测试 24.67s | `eval/n164_repro_R1_single_refused.txt` |

结论：它不是「失败」，也不是只有一条测试慢，而是**每个 `/api/kundoku` 请求都在等网络**。任务书里「挂在 test_db_persistence」对应 R3：整文件跑时确实停在那一条上，但它前面已经有四个测试各空等了 85–171 秒。

### 5.2 根因

- `backend/main.py:563-564`（kana 分支是 480-481）：每次请求依次调 `llm.modern_translate` 和 `llm.glossary`。
- `backend/llm.py`：`_has_key()` 为真时，`_chat` 先连主路由，失败再连回落路由；两个函数各走一遍 ＝ **每个请求 4 次连接尝试**。
- 超时型每个请求约 85–97 秒 ＝ 4 次连接 × 约 21–24 秒（R3 的 85.5s ÷ 4、R2 的 96.95s ÷ 4）；被拒型单次连接约 2.1–2.5 秒（`eval/n164_netprobe_out.txt` 实测），每个请求 8.4 秒以上（被拒型单次连接实测 2.55 秒；R4 里单请求的测试 8.37s ÷ 4 ≈ 2.1 秒）。
- 受影响面：按 `post\(\s*"/api/kundoku` 静态统计至少 42 处，分布在 9 个文件——`test_api.py` 16、`test_night162_quota.py` 8、`test_night84_empty_got.py` 8、`test_night115_strip.py` 4、`test_night67_aux_ying.py` 2、各 1 的四个文件：`test_night79_lexicon_expand.py`、`test_night80_lexicon_expand2.py`、`test_night82_lexicon_expand3.py`、`test_night89_lexicon_freq2.py`。
- 不只是慢：`test_night79/80/82/89` 断言的是「`llm.glossary` 离线路径命中词库新词」，变量一泄入就改走 LLM，断言会失败（N163 首次跑 accept 得 fail=2 就是这个）。

### 5.3 修法（取①）

- 改动只在根 `conftest.py`（+25 行，0 删）：import 时把 6 个 `KANBUN_LLM_*` 变量（API_KEY／BASE_URL／MODEL 及 FALLBACK 三个）从测试进程环境里 `pop` 掉。
- 效果：整套测试恒为离线 LLM 口径（modern 占位、語釈查词库），与官方验收口径一致；`backend/llm.py` 没动；需要在线分支的单测自己 `monkeypatch.setenv`（`tests/test_night140_switchyard_llm.py` 就是这么写的，不受影响）。
- 没选②（skip）的原因：②只能救一条测试，而且 skip 会让 `accept_night.py` 的 pytest 门出现「通过数 < 收集数」而 FAIL。
- 没有删测试，没有改任何断言；没有新增测试（新增会让计数变 660，连带要改 README 数字表，与第 2 步「不动正文数字表」冲突），所以这段隔离本身没有回归锁。
- 为什么放在 `conftest.py` 而不是某条测试里：见 §0 第 1 点。离线默认跑时这些变量本来就不存在，这段是空操作。

### 5.4 验收（修复后）

| 范围 | 条件 | 结果 | 证据 |
| --- | --- | --- | --- |
| `tests/test_api.py` | 假值，超时型 | **16 passed in 17.73s，0 卡顿**；`test_db_persistence` 0.09s（修复前 96.95s） | `eval/n164_repro_R5a_file_timeout_fixed.txt` |
| `tests/test_api.py` | 假值，被拒型 | 16 passed in 13.83s | `eval/n164_repro_R5b_file_refused_fixed.txt` |
| 全套 `tests` | 假值，超时型 | **659 passed in 97.43s**，659 起跑 659 跑完 | `eval/n164_repro_R5c_full_timeout_fixed.txt` |
| 全套 `tests` | 离线（官方口径） | **659 passed in 80.64s**，退出码 0 | `eval/n164_pytest_offline_postfix.txt` |
| verify | 离线 | 28/28，退出码 0 | `eval/n164_verify_readme_postfix.txt` |

- 任务书问的「pass 还是 skip」：**是 pass**。
- 离线全量 659 passed 这一项按任务书要求，是在不带 LLM 变量的环境下跑的。

## 6. 提交

- 分支 master，一次提交，不推。book.md 不在提交里。
- 按路径 `git add` 的文件见下表；提交号以 `git log -1` 为准。

| 文件 | 变化 |
| --- | --- |
| `conftest.py` | +25 |
| `README.md` | +1 −1 |
| `ROADMAP.md` | +2 |
| `ACCEPT_LOG.md` | +1（accept 164 那一行） |
| `SHIFT_LOG.md` | +2 行（进度心跳、收工心跳，每行前留一个空行；numstat 4 增 0 删） |
| `REPORT_NIGHT164.md` | 新增 |
| `eval/accept_night_164.json` | 新增（验收门产物） |
| `eval/n164_pytest_offline.txt`、`n164_pytest_offline_postfix.txt`、`n164_verify_readme_step1.txt`、`n164_verify_readme_postfix.txt`、`n164_accept_stdout.txt` | 新增（验证证据） |
| `eval/n164_repro_R1…R5c*.txt` | 新增（flaky 复现与验收证据，7 份） |
| `eval/n164_repro.py`、`n164_pytest_progress.py` | 新增（复现驱动与计时插件） |
| `eval/n164_golden_live.py`、`n164_golden_live_4000.txt`、`n164_golden_live_8165.txt` | 新增（golden 现跑） |
| `eval/n164_lexicon_count_out.txt` | 新增（词库计数证据） |

- 没进提交的今晚草稿（留在 eval/ 未跟踪）：`n164_grep.py`、`n164_shift_inspect.py`、`n164_netprobe.py`、`n164_lexicon_count.py`、`n164_roadmap_rows.py`、`n164_hb.py`、`n164_out*.txt`、`n164_grep_out*.txt`、`n164_repro_*.txt.progress`。
- 禁区自查：`backend/`、`tools/accept_night.py`、`tools/verify_readme_facts.py`、词库、golden、`tests/` 均无改动（`git status` 里已跟踪改动只有 book.md ＋ 上表文件）。

## 7. 未实测／跳过项

1. **accept 164 只在改动前跑了一次。** 改动后再跑会给 ACCEPT_LOG 追加一行并改写 JSON，而任务书要求一次提交；改后状态由「离线全量 pytest ＋ verify」覆盖。所以 accept JSON 里的 `repo_clean` 明细反映的是改动前（只有 book.md）。
2. **`tools/accept_night.py` 自身没有隔离。** 它不经 pytest，`pytest` 门与 `engine_smoke` 门仍继承宿主环境，带 LLM 变量直接跑 accept 还是会出问题——仍须 `env -u` 三个变量。
3. **没有用真 key 跑过任何测试**（任务书只许离线，复现用假值）。真环境下是「慢」还是「断言失败」本夜未实测，N163 报告的记录是后者。
4. 前端 `npm run build` 没跑（本夜未改前端）。
5. `docs/auth_deploy_checklist.md` 的 B1（生产 SMTP）、B2（生产 HTTPS）不在本夜范围，状态不变。
6. **golden 现跑不覆盖配额接线本身。** 现跑时配额记账（reserve／commit／release）被置空，它证明的是训读输出没有漂移；配额行为只由 `tests/test_night162_quota.py` 覆盖。
7. **`night135` 工具在 N162 之后是否真的会被 429** 是读代码的推断，没有实跑。

## 8. 待拍板

1. **flaky 隔离的作用域**：维持 `conftest.py` 全套隔离，还是收窄到 `tests/test_api.py`？（我建议维持：收窄后另外 8 个文件 26 处调用照样会挂，其中 4 个文件的离线词表断言照样会失败。）
2. **要不要给隔离加回归锁**：加一条测试（计数 659 → 660，需同步改 README 数字表和 verify 期望）。
3. **`tools/accept_night.py` 是否也做 LLM 隔离**，这样就不用每次记着 `env -u`。
4. **`tools/night135_golden_vs_n122.py` 已不能直接用**：N162 之后访客日配额 5000 字，跑几百行就 429。是给它加配额隔离，还是以后改用 `eval/n164_golden_live.py` 的做法？
5. **ROADMAP 其余合并夜（100/101/105/106/108/110/112/114/117/120/128）是否补行**，以及 130 之后要不要恢复按夜登记。
6. 沿用上夜：order_rate 阈值是否转成 FAIL 判据。

## 9. 证据文件哈希

见提交内容；主要产物：

| 文件 | 字节 | SHA-256（前 16 位） |
| --- | --- | --- |
| `eval/accept_night_164.json` | 153808 | `443c1c0ba5b335aa` |
| `eval/n164_pytest_offline.txt` | 1059 | `5cb6ef36527528d5` |
| `eval/n164_pytest_offline_postfix.txt` | 1061 | `267464823ecd4ed6` |
| `eval/n164_repro_R3_file_timeout.txt` | 2650 | `5a7df36be6d6af18` |
| `eval/n164_repro_R5a_file_timeout_fixed.txt` | 3855 | `521f8a0cc129874b` |
| `eval/n164_repro_R5c_full_timeout_fixed.txt` | 70133 | `1aeec10d65857e87` |
| `eval/n164_golden_live_4000.txt` | 1010 | `be96b8c3ee7ae867` |
| `eval/n164_golden_live_8165.txt` | 1187 | `09d289112ad18299` |
| `eval/n164_netprobe_out.txt` | 351 | `78dbd9caf5c95c39` |
