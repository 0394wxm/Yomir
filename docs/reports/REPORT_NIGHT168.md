# Night 168 报告：上线前安全加固

**日期**：2026-12-12  
**会话起点**：master `af886b9`（N165 复核提交），比 `origin/master` ahead 4，未推；已跟踪改动仅 `eval/import_pid_9973821/book.md`（保持未提交、未触碰、不纳入提交）。

## 0. 结论

N168 任务书要求的 14 项改动全部完成并进入工作树；代码、测试、文档均通过验收。**未推送到 origin**。未闭合的 B1（SMTP）/ B2（HTTPS）状态与 Night 166 拍板一致——按「前端可用、注册关闭」上线，闭合前不得开放注册。

## 1. 起点锚核对（提交前）

| 项 | 实测值 |
|---|---|
| HEAD | `af886b9f68f60946d88e44c20f88118c6a87839d` |
| HEAD 主题 | `N165 复核: 任务书重复下达、起点锚不符，不重做——当前 HEAD 复测＋报告补 §13` |
| origin/master..HEAD | 4（N164、N165、N166、N165 复核） |
| HEAD..origin/master | 0 |
| 已跟踪未提交改动 | 18 个文件 + 1 个 staged deletion（`eval/n164_golden_live.py`，见 §10） |

**证据**：`eval/n168_gitstatus_baseline.txt`（或本会话 `git log -1` + `git rev-list --count origin/master..HEAD` 重跑结果）。

## 2. 改动清单

### 2.1 安全加固（N168 主项）

#### N1：注册关闭开关 `KANBUN_REGISTRATION_ENABLED`

- 实现：`backend/auth.py:58-65` 新增 `is_registration_enabled()`；环境变量设为 `"0"` 时直接返回 `False`，其它值（含未设置、`"1"`）沿用旧行为。
- 调用点：`backend/main.py:644-645`（注册）与 `:716-717`（重发验证邮件）返回 `503`，文案统一为 `"注册暂未开放"`；`:871` 与 `:874` 的 `/api/auth/me` 暴露 `registration_open` 给前端。
- 前端：`frontend/src/App.tsx:281` 的 `fetchAuthState` 回 `registrationOpen`，`:501` 用 `registrationOpen` 控制 tab 显隐（关闭时隐藏「新規登録」tab），`:545-549` 启动时拉取状态；`frontend/index.html:6` `<title>訓読堂</title>`。
- 文档：`docs/auth_deploy_checklist.md:194` 新增变量说明；`:219` 上线 checklist 要求 `KANBUN_REGISTRATION_ENABLED=0`；`:25` 拍板记录保留。
- 冒烟清单：`docs/prod_smoke_checklist.md:8` 更新 S09/S10/S13/S16/S27 说明；S09 预期 503 + `{"detail":"注册暂未开放"}`；S10 预期隐藏「新規登録」tab 并显示该文案。
- 测试：`tests/test_night168_security.py:220-240` `test_n1_*` 共 3 条。

#### N2：EPUB 导出 20000 字/章 + IP 限流 10/60s

- 实现：`backend/main.py:950-991` 的 `POST /api/export/epub`：
  - `:962-964` IP 限流 `epub_ip:<ip>`，`max_attempts=10`，`window_seconds=60`，通过校验后 `:984` 记账（400/413/429 拒绝不计）。
  - `:976-979` 单章字符 `len(hakubun)+len(kakikudashi)+len(kaeriten_text) > 20000` 返回 `413`。
- 加固：`backend/epub_export.py:94` 新增 `_DIFFLIB_MAX_CHARS = 6000`；`:112-113` source/target 任一超过阈值时跳过 `difflib.SequenceMatcher`，避免长且重复文本 O(n²) 卡死导出。
- 测试：`tests/test_night168_security.py:275-313` `test_n2_*` 共 4 条（含 `test_n2_epub_get_difflib_threshold`）。

#### N8：訓読单请求有效字符上限 10000

- 实现：`backend/main.py:440-447`，在配额预占之前用 `count_effective_chars(text)`（NFC、去空白）校验；超过 10000 返回 `413`，body 为 `{"message":"1回あたりの有効文字数が上限(10000字)を超えました","limit":10000,"requested":...}`。
- 测试：`tests/test_night168_security.py:332-388` `test_n8_*` 共 4 条（超限、恰好、假名分支、空白处理一致）。

#### P7：批量 OCR 按图片数权重限流 60/60s

- 实现：`backend/auth.py:95-116` 的 `RateLimiter` 支持 `weight`：`is_rate_limited` 判定为 `len(timestamps) + weight > max_attempts`；`record_attempt` 按 `[now] * weight` 展开，缺省 `weight=1` 与旧行为完全一致。
- 调用点：`backend/main.py:1032-1036`（同步 `/api/ocr/batch`）与 `:1224-1227`（异步 `/api/ocr/batch/async`）均使用 `batch_key = f"ocr_batch_ip:{client_ip}"`，`max_attempts=60, weight=img_count`。
- 原则：所有拒绝（400/413/415/429）在 `:1044-1054`/`:1234-1238` 校验之后才 `record_attempt`；拒绝不计入限流预算。
- 测试：`tests/test_night168_security.py:393-480` `test_p7_*` 共 4 条（加权超限、同步/异步同一桶、拒绝不计费、单图端点不变）。

#### P8：非图片文件按魔数字节拒绝

- 实现：`backend/main.py:994-1014` `_is_valid_image_magic` 校验 PNG（8 字节完整签名 `\x89PNG\r\n\x1a\n`）、JPEG（`\xff\xd8\xff`）、RIFF/WebP、GIF87a/89a、BMP `BM`、TIFF `II*\0`/`MM\0*`。
- 行为：同步 `/api/ocr/batch` `:1049-1054` 对非图片文件返回 `status="unsupported_type"`、请求仍 200；异步 `/api/ocr/batch/async` `:1236-1238` 建作业前整体返回 `415` 并点名文件。
- 修复：`tests/test_ocr_batch_progress.py:55-59` 的 fixture 补全 8 字节 PNG 头，修复因 P8 魔数校验引起的 4 条全量失败。
- 测试：`tests/test_night168_security.py:482-538` `test_p8_*` 共 5 条。

### 2.2 网络与鉴权修漏（P9/P10/P12）

#### P9：IPv4-mapped IPv6 解映射

- 实现：`backend/auth.py:342-360` `_unmap_ipv4` 对 `::ffff:a.b.c.d` 调用 `ipaddress.ip_address(...).ipv4_mapped` 返回纯 IPv4；`:399-400` `get_client_ip` 在比对可信代理前调用。
- 测试：`tests/test_night168_security.py:541-583` `test_p9_*` 共 2 条。

#### P10：job 404 文案统一

- 实现：`backend/main.py:1286-1293`、`:1302`、`:1313`、`:1552`、`:1575`、`:1607` 的未知 job 全部返回 `404 detail="job 不存在"`；`tests/test_ocr_batch_progress.py:146-149` 已同步断言该文案。
- 测试：`tests/test_night168_security.py:586-612` `test_p10_*` 共 2 条。

#### P12：裸 IPv6 可信代理视为 /128

- 实现：`backend/auth.py:404-405` 解析 `KANBUN_TRUSTED_PROXIES` 时，单个 IP 按 IPv4→`/32`、IPv6→`/128` 处理。
- 测试：`tests/test_night168_security.py:615-645` `test_p12_*` 共 2 条。

### 2.3 小修（N5、P3、N167 遗留）

#### N5：4 条词库坏数据

- `backend/glossary_lexicon.py:183`：去首空格 `" 得べからず"` → `"得べからず"`。
- `backend/glossary_lexicon_extra2.py:1470-1472`：既往不咎 / 駟不及舌 / 粒粒皆辛苦 的英文释义改为日文。
- 测试：`tests/test_night168_security.py:649-678` `test_n5_glossary_fixes_verified`。

#### P3：`tools/accept_night.py` 自动剥离 LLM 环境变量

- 实现：`tools/accept_night.py:45-58` 定义 `_LLM_ENV_KEYS`（6 个 key），启动时 `os.environ.pop(...)` 清除；main 不再依赖手动 `env -u`。
- 测试：`tests/test_night168_security.py:706-727` `test_accept_night_strips_llm_env`。

#### 167-1：LLM 占位/失败文案日语化

- 实现：`backend/llm.py:24` `MODERN_PLACEHOLDER = "LLM 未接続（準備中）"`；`:181` 失败返回 `"LLM 呼び出し失敗: %r"`。
- 测试：`tests/test_night168_security.py:680-693` `test_167_1_llm_placeholder_japanese`。

#### 167-2：訓読成功后刷新额度

- 实现：`frontend/src/App.tsx:631`（`runKundoku` success 分支）调用 `fetchQuota()` 并 `setQuota(q)`；入口启动 `:545-549` 与 60s 定时 `:559` 保持不变。

#### 167-5：Tauri 窗口标题

- 实现：`frontend/src-tauri/src/main.rs:165` `.title("訓読堂")`。
- 测试：`tests/test_night168_security.py:695-704` `test_167_5_window_title`。

### 2.4 README 数字

- `README.md:93`、`:163` 更新为 `**709 passed**` / `pytest 709 条`；`:94` 命令行注释同步。

## 3. 测试结果

| 命令 | 结果 | 证据文件 |
|---|---|---|
| `python -X utf8 -m pytest tests -q`（离线，env 剥离 LLM） | **709 passed in 84.92s** | `eval/n168_full_pytest.txt`（842 B，SHA256 `74bd413e82a79b1aefdec7bdd2255b44109ca47af376ee902e51096fb8b31474`） |
| `pytest tests/test_night168_security.py -q` | **30 passed in 37.79s** | `eval/n168_night168_tests.txt`（102 B，SHA256 `9a6886cb1064f37869cf55b526296f0149b800cc524be4e73504c41d9ed29f4e`） |
| `pytest tests/test_night168_security.py -q`（env 剥离后重跑） | **30 passed in 21.59s**，EXIT=0 | `eval/n168_pytest.txt`（109 B，SHA256 `8a35d4e482b037a8cc04f493c5073cd97f4ac5f288c0175bb4ffd197efdb8ff8`） |
| `python tools/verify_readme_facts.py` | **28/28 对上** | `eval/n168_verify.txt`（3453 B，SHA256 `7268b78edc9294ea3c2767e3a83d42396bd4d75a8ffd1adf49474c1787b49071`） |
| 前端 `npx tsc --noEmit` | 退出码 0 | `eval/n168_tsc.txt`（11 B，SHA256 `8ee5d01b9c54d43cdbb6b8249604198851957fac9821b34dda3513161dd892e7`） |
| 前端 `npm run build` | 退出码 0；`index.html 0.39 kB`；`css 6.82 kB`；`js 261.57 kB`（gzip 80.85 kB） | `eval/n168_npm_build.txt`（614 B，SHA256 `9df781d3c73d389a88381b7a15f61e84a7da14049d614367e019fa950aef2026`） |

## 4. 验收门 `tools/accept_night.py 168`

**实测 verdict：FAIL（fail=1，skip=1，耗时 228.3s）**，json 为 `eval/accept_night_168.json`（165764 B，SHA256 `34c0666d64e260f71d55a540c9b34e39418dd2032f0be7a4faa83288708bdaff`）。

| 门 | 结果 | 说明 |
|---|---|---|
| `repo_clean` | FAIL | 18 个已跟踪文件未提交 + 大量未跟踪产物；ACCEPT_LOG.md 本身不计脏。符合预期（N168 工作树未提交）。 |
| `pytest` | PASS | **709 passed = 709 collected**（123.9s，收集 44.5s）。 |
| `eval_integrity` | SKIP | Night 168 未登记评测归档文件，只查 golden.json：golden_2000 2000 条、id 唯一、前 1000 条与 golden_1000 逐字段一致。 |
| `rule_regression` | PASS | Rule C' 护栏正常；ふ→う/は曰く 正常；正字化幂等；合并词表 21 条。 |
| `engine_smoke` | PASS | 健康检查/经典句/合并/正字化/假名分流/空输入全部符合约定。 |
| `perf_envelope` | PASS | 短句中位 43ms（包络 3000ms）。 |
| `order_rate` | PASS（只测量） | off 481/488=98.57%；on 503/510=98.63%；严格层 100%；退化页 0。阈值待用户拍板。 |

**说明**：`repo_clean` 的 FAIL 是因为 N168 交付物尚未提交，不是功能失败；提交后本项会变为 PASS。未登记 N168 评测归档导致 `eval_integrity` SKIP，与前几夜一致。

## 5. 文件变更 SHA-256（工作树）

| 文件 | 字节 | SHA-256 |
|---|---|---|
| `backend/auth.py` | 18369 | `9e6c1533cbc2969d8bb6e35ae140b931bf07b0dcd5392f4514f567dd5553f848` |
| `backend/main.py` | 71621 | `53f7ba0f4b42bcb5f89227385d8cb2442a9e2b3e6c5853f05c56408e6fa0c922` |
| `backend/epub_export.py` | 10768 | `3a22ba30f82e3461d44d82964d99f590edb9045c013c19ea282dea7c948469b7` |
| `backend/llm.py` | 9414 | `ea619ed462984694ae0f692194c5c3ff3ae485f6028de8f9943b888ac59904a7` |
| `backend/glossary_lexicon.py` | 30574 | `3d
