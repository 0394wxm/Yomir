# REPORT_NIGHT165 — OCR 限流与 async 上传边界补测（周末三夜之 2）

执行：ZCode 单会话（GLM-5.4）。开工 2026-12-12 00:18（+0800），收工 01:01。工作目录 D:\kanbun-kakikudashi。
本夜只补测试；测试暴露了 1 个真 bug，按任务书做了最小修复。词库／规则／golden／期望评测输出一字未动。

## 0. 结论

| 项 | 结果 |
| --- | --- |
| 起点锚 | master＝286616af（N164），比 origin/master ahead 1（N164 那次提交，未推）；已跟踪改动只有 `eval/import_pid_9973821/book.md` —— 与任务书一致 |
| 改动前基线 | 离线全量 pytest **659 passed**（150.71s） |
| 读代码定位 | IP 频率限制只有 `/api/ocr` 有；两条批量路由没有；三条路由都没有文件类型校验 |
| IP 频率限制测试 | `/api/ocr`：7 条全绿（含 2 条回归）。批量两条路由：没实现 → **停下该项，未写测试** |
| async 上传边界 | 6 条全绿（20MB／20 张两侧、超限文件不在首位、owner 隔离）。非图片文件：没实现上传期拒绝 → **停下该项，未写测试** |
| bug | 测试暴露 1 个真 bug：`get_client_ip` 不校验 peer 就读 `X-Forwarded-For`。最小修复 `backend/auth.py` **+12 −0** |
| 变异核对 | 12 处内存变异全部被新测试打红；13 条新测试每一条都红过至少一次 |
| 改动后验证 | 离线全量 pytest **672 passed**（162.92s）＝659＋13；verify **28/28**（收集 672） |
| 提交 | 一次提交到 master，不推；book.md 不在提交里 |

**四处与任务书字面不一致，请先看这里：**

1. **批量两条路由的 IP 限流「根本没实现」，按任务书停下了。** `/api/ocr/batch` 和 `/api/ocr/batch/async` 没有任何 IP 频率限制（HTTP 级实测见 §2.2）。所以「同 IP 超阈值被拒／不同 IP 互不影响／窗口过后恢复」只能对 `/api/ocr` 写。要不要给批量路由加、阈值多少，见 §11-1。
2. **「非图片文件拒绝」也没实现，同样停下。** 上传期只查张数和大小，没有 MIME／魔数校验；非图片字节会进作业，由引擎抛错后记成逐文件 `ocr_error`（真引擎实测见 §4.3）。见 §11-2。
3. **修了一个任务书没列的 bug，改动在 `backend/auth.py`，影响面超出 OCR 路由。** 写「不同 IP」测试时发现：配了 `KANBUN_TRUSTED_PROXIES` 之后，`get_client_ip` 不校验 peer，直连后端的客户端可以伪造 `X-Forwarded-For` 换 IP，绕过限流（实测连发 40 次全部 200）。两条回归测试在原代码上红、修复后绿。按任务书「测试暴露真 bug 时最小修复」处理：+12 行、0 删、没有重构。这个函数被 OCR 限流、访客配额、认证限速三处共用，行为变化只发生在「配置了可信代理网段、但 peer 不在网段内」这一种情形。详见 §5。
4. **README 只改了数字表一处**（第 18 行 659→672），另外三处仍写 659（第 14 行头部时效行、第 93 行、第 163 行）。按任务书「只改 pytest 数一处」没动，见 §11-6。

另外：`tools/accept_night.py 165` **没有跑**（任务书没要求，跑会给 ACCEPT_LOG 追加一行）。

## 1. 起点锚核对（00:18）

| 项 | 实测 |
| --- | --- |
| HEAD | `286616af48170935c9968c272b7c8571cee24e7e` N164: 上线前全量验证＋工程债小项 |
| 分支 | `master`；`git rev-list --left-right --count origin/master...master` ＝ `0 1` |
| 已跟踪改动 | 仅 ` M eval/import_pid_9973821/book.md`（整夜未碰，保持未提交） |
| 未跟踪条目 | 1364（开工时 `git status --porcelain`） |
| git 身份 | wang / wang@local |
| 改动前基线 | `env -u KANBUN_LLM_API_KEY -u KANBUN_LLM_BASE_URL -u KANBUN_LLM_MODEL python -m pytest tests -q`，00:26:02 → 00:28:45：`659 passed in 150.71s`，退出码 0 |

- 证据：`eval/n165_head.txt`、`eval/n165_status_tracked.txt`、`eval/n165_pytest_baseline.txt`。
- shell 实际是 Git Bash，不是 PowerShell；命令用 `export PATH="/d/Git/cmd:/d/Python312:/d/Python312/Scripts:…$PATH"`。

## 2. 读代码定位

行号以起点 286616af 为准；`backend/main.py` 本夜未改，行号仍然有效。

### 2.1 三条路由

| 路由 | 位置 | IP 频率限制 | 上传限制（20MB／20 张） |
| --- | --- | --- | --- |
| `POST /api/ocr` | `backend/main.py:1524-1566` | **有**，`:1530-1537`。键 `ocr_ip:<客户端 IP>`，每 IP **10 次／60 秒**。超限 **429**，响应体 `{"detail": "OCR 请求过于频繁，请稍后再试"}` | 单文件：整个 body 读完再判 `len(data) > 20*1024*1024` → **413** `{"detail": "上传文件过大（限制 20MB）"}`（`:1543-1544`）。空 body → 400（`:1540-1541`）。无张数概念，无类型校验 |
| `POST /api/ocr/batch` | `:961-1004` | **没有**。函数签名里没有 `Request`，全函数没有一处调用限速器 | 张数：`len(files) > 20` → **400** `{"detail": "批量 OCR 最多 20 张图片"}`（`:969-970`）。单文件超 20MB **不拒绝请求**：仍 200，该文件结果为 `{"status": "too_large", "note": "单文件超过 20MB 限制"}`（`:978-981`）。空文件结果 `status: "empty"`（`:975-977`）。无类型校验 |
| `POST /api/ocr/batch/async` | `:1136-1187` | **没有**。`request` 只用于 `:1154` 取 owner | 张数：`len(files) > 20` → **400**，文案同上（`:1144-1145`）。单文件：逐个读完，`> 20MB` → **413** `{"detail": "文件 <文件名> 超过 20MB 限制"}`（`:1147-1151`），在建作业之前抛出。无类型校验 |

配套实现：

- 限速器 `auth.RATE_LIMITER`（`backend/auth.py:87-110`）：进程内存滑动窗口；`is_rate_limited`（`:93-98`）只数窗口内的已记账时间戳，达到上限即拒；**先判后记**，被拒的请求不记账。
- 记账发生在读文件之前：后来被 413／400 拒掉的请求也占额度（现状，本夜未改）。
- 查询作业 `GET /api/ocr/batch/{job_id}`（`:1205-1213`）：owner 校验 `_check_job_owner`（`:1195-1202`），非 owner → 404 `{"detail": "job 不存在"}`。

### 2.2 HTTP 级实测佐证（改代码之前，桩引擎）

一次性探针 `eval/n165_probe_limits.py`，00:32:38 → 00:33:17，输出 `eval/n165_probe_limits.txt`：

| 探针 | 实测 |
| --- | --- |
| P1 `/api/ocr` 同 IP 连发 12 次 | `[200×10, 429, 429]`；第 13 次响应体 `{"detail": "OCR 请求过于频繁，请稍后再试"}` |
| P3 同一 IP 的 `/api/ocr` 已经 429 时 | `/api/ocr/batch` 连发 15 次：**全是 200**；`/api/ocr/batch/async` 连发 15 次：**全是 200** → 两条批量路由没有 IP 限流 |
| P4 async 恰好 20MB | 200，`{"job_id": …, "status": "queued", "total": 1}`；桩引擎收到 **20971520** 字节 |
| P4 async 20MB＋1 | 413 `{"detail": "文件 over.png 超过 20MB 限制"}` |
| P4 async 恰好 20 张／21 张 | 200 `total=20`／400 `{"detail": "批量 OCR 最多 20 张图片"}` |
| P2 转发头（§5 的 bug） | 见 §5.1 |

## 3. IP 频率限制测试（`/api/ocr`）

### 3.1 测试手段

- **假时钟**：`monkeypatch.setattr(auth, "time", 假时钟)`。`backend/auth.py` 全文只有限速器两处调用 `time.time()`（`:94`、`:101`），所以只接管限速器，其余 `time.*` 仍走真实模块。没有等真窗口，没有 sleep。
- **每条测试一个空限速器**：`monkeypatch.setattr(auth, "RATE_LIMITER", auth.RateLimiter())`，不与别的测试串状态。
- **不同 IP**：`TestClient(app, client=(ip, 50000))` 给出不同的 TCP peer，走**真实的** `auth.get_client_ip`，不替换它。N162 的测试夹具 `subjects` 注释写过「peer host 固定为 "testclient"（非 IP），无法按 x-forwarded-for 区分主体」——本机 starlette 1.10.0 的 `TestClient` 支持 `client=` 参数，可以直接给出不同 peer。`backend/requirements.txt` 只写了 `fastapi>=0.115`，更早的 starlette 我没有核对。
- **引擎用桩**：记下每个文件收到的字节数，不加载真模型。
- 阈值 10／60 在测试文件里写死，并在注释里指向 `main.py:1535`。

### 3.2 新测试清单（7 条，全部通过）

「被打红的是」见 §6 的变异核对。

| # | 用例 | 断言内容 | 被打红的是 |
| --- | --- | --- | --- |
| 1 | `test_ocr_same_ip_10_pass_then_429` | 同一 IP 连发 10 次：每次 200 且 `status == "ok"`，桩引擎收到 10 次 64 字节。第 11 次 **429**，响应体整体等于 `{"detail": "OCR 请求过于频繁，请稍后再试"}`；引擎调用数仍是 10 | M3、M5 |
| 2 | `test_ocr_rejected_requests_do_not_extend_window` | 打满 10 次后把时钟拨到 +30 秒，再打 5 次全是 429；拨到 +60 秒后下一次 200 且 `ok`。若被拒的 5 次也记账，封锁会拖到 +90 秒，这条就红 | M3、M4、M5 |
| 3 | `test_ocr_ip_limit_recovers_after_60s_window` | +59 秒仍 429；再拨 1 秒到**恰好 +60 秒** → 200 且 `ok`；这一次算新窗口的第 1 次，之后又能连续 9 次 200，第 11 次 429，响应体相同 | M3、M4、M5 |
| 4 | `test_ocr_ip_limit_is_per_ip` | A 打 10 次 200、第 11 次 429；B 此时 10 次全 200 且 `ok`；B 打满后 A 再打仍 429；B 第 11 次 429 且响应体相同；引擎总共被调用 20 次 | M3、M5、M9 |
| 5 | `test_ocr_ip_limit_behind_trusted_proxy_keys_by_forwarded_client` | 配 `KANBUN_TRUSTED_PROXIES=10.0.0.0/8`、peer＝10.0.0.1：转发头为 `198.51.100.7, 10.0.0.2` 的请求 10 次 200、第 11 次 429；换成 `198.51.100.8` 立刻 200 且 `ok`；前一个仍 429；时钟 +60 秒后恢复 200 | M3、M4、M5、M9 |
| 6 | `test_ocr_ip_limit_cannot_be_bypassed_by_forwarded_header`（回归） | 同样配可信网段，但 peer＝203.0.113.10（不在 10/8 内）：每次换一个 `X-Forwarded-For` 连发 10 次 200，第 11 次再换一个仍是 **429**，响应体相同，引擎只被调用 10 次 | §5 修复前的代码；另 M3、M5 |
| 7 | `test_get_client_ip_ignores_forwarded_header_from_untrusted_peer`（回归，函数级） | peer＝203.0.113.9 → 返回 `203.0.113.9`；peer＝`testclient` → 返回 `testclient`；peer＝10.0.0.1 → 返回转发头里的 `198.51.100.7` | §5 修复前的代码 |

实测：改代码之前 `11 passed / 2 failed`（失败的是第 6、7 条，见 §5.1）；修复之后 `13 passed in 15.65s`。

### 3.3 停下的项：批量两条路由

`/api/ocr/batch` 与 `/api/ocr/batch/async` 没有 IP 限流（§2.1、§2.2 P3）。这是任务书写的「根本没实现 → 停下该项、不现场发明新限流策略」的情形，所以**没有为它们写测试**——包括没有写「断言它们不限流」的测试，那会把一个多半要改的现状锁进测试。等拍板（§11-1）。

## 4. async 上传边界测试（`/api/ocr/batch/async`）

### 4.1 新测试清单（6 条，全部通过）

| # | 用例 | 断言内容 | 被打红的是 |
| --- | --- | --- | --- |
| 8 | `test_async_batch_exactly_20mb_is_accepted` | 上传**恰好 20971520** 字节：200，响应体只有 `job_id`／`total`／`status` 三项，`status == "queued"`、`total == 1`；作业线程结束后 `status == "done"`、结果 `["ok"]`；桩引擎收到的字节数列表等于 `[20971520]` | M1、M8 |
| 9 | `test_async_batch_20mb_plus_one_byte_is_rejected` | **20971521** 字节：413，响应体整体等于 `{"detail": "文件 over.png 超过 20MB 限制"}`；`_JOBS` 条数不变（没建作业）；引擎 0 次调用 | M10 |
| 10 | `test_async_batch_oversize_file_after_valid_one_rejects_whole_request` | 先放一个 16 字节合格文件、再放一个超限文件：413，错误体点名 `big1.png`；不建作业；引擎 0 次调用（前面那个合格的也不会被单独处理） | M10、M12 |
| 11 | `test_async_batch_exactly_20_files_is_accepted` | 20 个文件：200、`total == 20`；结束后 `done == 20`；结果文件名顺序与上传一致；状态全是 `ok`；引擎收到的字节数逐个等于上传的 16…35 | M2、M8 |
| 12 | `test_async_batch_21_files_is_rejected` | 21 个文件：400，响应体整体等于 `{"detail": "批量 OCR 最多 20 张图片"}`；不建作业；引擎 0 次调用 | M11 |
| 13 | `test_async_job_owner_isolation_end_to_end` | A 真实提交一个作业（桩引擎卡在一个 `Event` 上，作业保持 `running`）。B 查 → **404**，响应体等于 `{"detail": "job 不存在"}`；B 取消 → 同样 404 同样响应体；A 再查仍是 `running`（B 的取消没生效）；放行后 A 查到 `done`、结果 `["ok"]` | M6、M7、M8 |

- 边界文件在内存里构造（PNG 魔数＋填充），仓库里没有新增大文件。
- 等作业结束的办法是按线程名 `ocr-batch-<job_id>` 做 `join`，第 13 条用 `threading.Event` 同步；都没有 sleep。
- 第 13 条与 N162 的区别：N162 的 `test_job_owner_isolation_returns_404` 是直接往 `_JOBS` 里塞一条作业；本条走**真实提交路径**，所以能验证 owner 是在提交时记下的（M8）、且取消接口也校验 owner（M7）。状态码与响应体与 N162 一致。

### 4.2 与 N162 已有覆盖的关系

N162 的 `test_ocr_batch_limitations` 测的是：同步路由 21 张 → 400、单张路由 20MB＋1 → 413。本夜补的是 async 路由的两侧边界与 owner 隔离；同步路由没有碰（见 §10-3）。

### 4.3 停下的项：非图片文件

上传期没有任何类型校验（§2.1 三条路由都是）。真引擎一次性探针 `eval/n165_probe_nonimage.py`（不设桩，加载真模型；00:34:12 → 00:35:37，输出 `eval/n165_probe_nonimage.txt`）实测：

| 输入 | `POST /api/ocr` | `POST /api/ocr/batch/async` |
| --- | --- | --- |
| `note.txt`（UTF-8 文本，444 字节） | **200**，`{"hakubun": "", "status": "ocr_error", "note": "OCR 处理失败: UnidentifiedImageError('cannot identify image file …')"}` | 提交 200 `total=3`；作业最终 `status == "done"`、`done == 3`；该文件结果 `ocr_error` |
| `fake.png`（有 PNG 魔数，不是合法 PNG，264 字节） | 同上，200 ＋ `ocr_error` | 同上，`ocr_error` |
| `doc.pdf`（PDF 头＋垃圾，35 字节） | 同上，200 ＋ `ocr_error` | 同上，`ocr_error` |

- 样本字节数见 `eval/n165_payload_sizes.txt`。

- 首次调用 61.17 秒（含真模型加载），之后每次 0.02 秒；作业等了 0.33 秒。
- 拒绝发生在引擎层：`backend/ocr_engine.py:232` 的 `Image.open` 抛 `UnidentifiedImageError`，被路由的 `except Exception` 兜成 `ocr_error`（`main.py:1556-1558`、`:1114-1117`）。**没有 4xx**。
- **没有写测试**：要测「非图片 → `ocr_error`」只能用真引擎（慢、依赖 `ocr_runtime/`），或者让桩去抛错（那等于在测桩）。等拍板要不要加上传期校验（§11-2），届时连同校验一起写。

## 5. bug：`get_client_ip` 不校验 peer

### 5.1 现象

- 函数级探针 `eval/n165_probe_testclient.py`：`KANBUN_TRUSTED_PROXIES=10.0.0.0/8`，peer＝203.0.113.10（不在网段内）＋ `X-Forwarded-For: 198.51.100.7` → `get_client_ip` 返回 **`198.51.100.7`**。
- HTTP 级（`eval/n165_probe_limits.txt` 的 P2）：配了可信网段，同一个非代理 peer 每次换一个 `X-Forwarded-For`，连发 40 次 `/api/ocr` → **40 次 200、0 次 429**。对照组（同 peer 不带转发头）是 10 次 200 后 429。
- 新测试在原代码上：第 6 条 `assert 200 == 429` 失败，第 7 条 `'198.51.100.7' == '203.0.113.9'` 失败（`eval/n165_newtests_prefix.txt`，`2 failed, 11 passed in 24.11s`）。

### 5.2 根因

- `backend/auth.py:get_client_ip` 原来只判断 `KANBUN_TRUSTED_PROXIES` **是否非空**（原 `:357-358` 的 `if trusted:`），从头到尾没有判断 peer 是否落在可信网段内。
- 而它的 docstring（`:347`）、`docs/auth_quota_design.md:48`（「只信任显式配置的反向代理网段所提供的转发头……不得直接信任任意 `X-Forwarded-For`」）、`REPORT_NIGHT162.md:11`（「仅当 peer IP 命中 `KANBUN_TRUSTED_PROXIES` 配置时读取转发头」）写的都是「peer 命中才读」。代码与三处文字不一致。
- N162 的 `test_get_client_ip_trusted_proxies` 只覆盖了正向用例（可信 peer ＋ 转发头），没有反向用例，所以一直没被发现。

### 5.3 改动

`backend/auth.py`，`git diff --numstat` ＝ **12 增 0 删**（diff 存 `eval/n165_auth_diff.txt`）：

| 行 | 内容 |
| --- | --- |
| `:358` | 新增 `peer_is_trusted = False` |
| `:369-377` | 新增：解析 peer（不是 IP 字面量按不可信处理），判断是否落在任一可信网段 |
| `:379` | `if trusted:` → `if peer_is_trusted:` |

没有别的改动，没有重构。`backend/main.py` 未改。

### 5.4 影响面（需要你知道）

`get_client_ip` 被三处共用：OCR 限流（`main.py:1532`）、访客配额主体（`auth.py:292`）、认证四个端点的 IP 限速（`main.py:635`、`:704`、`:740`、`:797`）。

- **行为变化只发生在一种情形**：`KANBUN_TRUSTED_PROXIES` 非空，**且** peer 不在所列网段内。此前这种情况会读 `X-Forwarded-For`，现在不读、落回 peer 地址——也就是所有这样的客户端会被算成同一个 IP。
- 没配这个变量时（本机开发、vite 代理、sidecar 模式）走原来的尾部分支，行为一字不变。
- 部署含义：`KANBUN_TRUSTED_PROXIES` 现在**必须真的包含反向代理连到后端时的源地址**。清单 `docs/auth_deploy_checklist.md:101-102` 已经要求配代理网段，但没写「网段要含代理的源地址」；清单本夜未改，见 §11-3。
- 既有测试不受影响：`test_night162_quota.py` 的两条 `get_client_ip` 用例（无代理／可信 peer）在全量里照常通过。

### 5.5 发现了、但没顺手做的

- **IPv4-mapped IPv6 peer**：`::ffff:10.0.0.1` 不在 `10.0.0.0/8` 的匹配内（`eval/n165_ipaddr_check.txt` 实测 `in_nets=[False, False]`）。双栈监听（如 `uvicorn --host ::`）时，IPv4 反代就会以这种形式出现，修复后会被判为不可信、不读转发头。没有处理：README 与清单的部署写法是 `--host 127.0.0.1`，我也没有双栈环境可测。见 §11-4。
- **反代不追加真实客户端地址时仍可伪造**：修复解决的是「peer 不是代理却读转发头」。如果 peer 是可信代理、但反代把客户端自带的 `X-Forwarded-For` 原样转过来，应用取「右侧第一个非代理地址」取到的仍是伪造值。清单的反代要点（`:97-102`）只要求设置 `X-Forwarded-Proto`，没有要求处理 `X-Forwarded-For`。nginx 默认会把客户端的请求头原样转给上游——这是按 nginx 文档默认行为的判断，**本夜没有 nginx 环境、未实测**。见 §11-3。

## 6. 变异核对（回答「有没有凑数测试」）

做法：把被测代码在**内存里**改坏一处，在同一进程里跑新测试文件，看哪些用例变红。不落盘，工作区一个字节不动——`backend/main.py`、`backend/auth.py` 在变异前后的 SHA-256 相同（`eval/n165_sha_before_mutation.txt` 与 `…after…` 内容一致）。驱动 `eval/n165_mutation.py`，结果 `eval/n165_mutation.txt`，00:44:49 → 00:49:01。

| 变异 | 改了什么 | 变红的新测试 |
| --- | --- | --- |
| M1 | async 单文件上限 `>` 改 `>=` | #8 |
| M2 | async 张数上限 `> 20` 改 `>= 20` | #11 |
| M3 | 限流阈值 10 改 11 | #1、#2、#3、#4、#5、#6 |
| M4 | 窗口 60 改 61 | #2、#3、#5 |
| M5 | 被拒的请求也记账 | #1、#2、#3、#4、#5、#6 |
| M6 | 进度查询去掉 owner 校验 | #13 |
| M7 | 取消接口去掉 owner 校验 | #13 |
| M8 | 建作业时不记 owner | #8、#11、#13 |
| M9 | 限流不分 IP | #4、#5 |
| M10 | async 单文件上限放宽到 40MB | #9、#10 |
| M11 | async 张数上限放宽到 21 | #12 |
| M12 | async 只查第一个文件的大小 | #10 |

- 13 条新测试每一条都至少红过一次；#6、#7 的针对性证据是 §5.1「修复前 2 failed」。
- M7、M8 第一次没跑起来：驱动脚本有「原串必须恰好出现一次」的保护，而这两段代码在整本导入路由里还有一份相同的，保护触发后改用带唯一上下文的写法重跑，结果如上（`eval/n165_mutation.txt` 里有标注）。

## 7. 全量验证

全部在改动之后、环境均为 `env -u KANBUN_LLM_API_KEY -u KANBUN_LLM_BASE_URL -u KANBUN_LLM_MODEL`。

| 项 | 命令 | 结果 | 证据 |
| --- | --- | --- | --- |
| 离线全量 pytest | `python -m pytest tests -q`，00:49:57 → 00:52:46 | **`672 passed in 162.92s`**，退出码 0 | `eval/n165_pytest_offline.txt` |
| verify | `python tools/verify_readme_facts.py`，00:52:49 → 00:53:34 | `pytest --collect-only: 672 tests`；`README 比対: 28/28 对上`，退出码 0 | `eval/n165_verify_readme.txt` |

- 672 ＝ 改动前基线 659 ＋ 新增 13，没有丢测试。
- verify 读的 golden／词库／规则数字来自 night122 归档与现有代码，本夜没有重测这些数字。
- accept 165 未跑（§0）。

## 8. README 数字

只改第 18 行（数字表「テスト」行），按该行既有写法在括号最前面加了本夜一笔：

- 改前：`` | テスト | `pytest tests` 全量 **659 passed**（N163 で 9 件追加；… ``
- 改后：`` | テスト | `pytest tests` 全量 **672 passed**（N165 で 13 件追加；N163 で 9 件追加；… ``

- `git diff --numstat README.md` ＝ 1 增 1 删；文件仍是 LF、186 行。
- 改后 verify 28/28（§7）。
- README 里另外三处 659 没动：第 14 行（头部时效行，写的是「2026-12-11 時点、Night 164……659 passed」，是带日期的历史陈述）、第 93 行 `# テスト（659 条）`、第 163 行 `tests/         pytest 659 条`。后两处现在与实际条数不符，按任务书「只改一处」保留，见 §11-6。

## 9. 提交

- 分支 master，一次提交，不推。book.md 不在提交里、未触碰。
- 提交前：HEAD＝286616af、ahead 1。提交后应为 ahead 2（N164 一次＋本夜一次）；提交号与 ahead 数以 `git log -1`、`git rev-list --left-right --count origin/master...master` 实查为准。

| 文件 | 变化 |
| --- | --- |
| `backend/auth.py` | +12 −0（§5.3） |
| `tests/test_night165_ocr_limits.py` | 新增，401 行、13 条测试 |
| `README.md` | +1 −1（§8） |
| `SHIFT_LOG.md` | +4（开工心跳、收工心跳，每行前留一个空行） |
| `REPORT_NIGHT165.md` | 新增 |
| `eval/n165_head.txt`、`n165_status_tracked.txt` | 新增（起点锚） |
| `eval/n165_pytest_baseline.txt`、`n165_pytest_offline.txt`、`n165_verify_readme.txt` | 新增（全量验证证据） |
| `eval/n165_newtests_prefix.txt`、`n165_newtests_postfix.txt` | 新增（新测试修复前／后） |
| `eval/n165_probe_limits.py`／`.txt`、`n165_probe_nonimage.py`／`.txt`、`n165_probe_testclient.py`／`.txt`、`n165_probe_404.py`／`.txt` | 新增（一次性探针与输出） |
| `eval/n165_mutation.py`、`n165_mutation.txt`、`n165_sha_before_mutation.txt`、`n165_sha_after_mutation.txt` | 新增（变异核对） |
| `eval/n165_auth_diff.txt` | 新增（修复的 diff） |
| `eval/n165_ipaddr_check.py`／`.txt`、`n165_misc_checks.py`／`.txt`、`n165_payload_sizes.py`／`.txt`、`n165_evidence_table.txt` | 新增（旁证） |

- 没进提交的今晚草稿（留在 eval/ 未跟踪）：`n165_grep_*.txt`、`n165_hb.py`、`n165_hb_*.txt`、`n165_hb_fix.py`、`n165_readme_*.txt`、`n165_shiftlog_tail.txt`、`n165_start_time.txt`、`n165_status_all.txt`、`n165_evidence_table.py`。
- 禁区自查：词库、规则、golden、`tools/accept_night.py`、`tools/verify_readme_facts.py`、前端、docs 均无改动；`backend/` 只动了 `auth.py` 一处。

## 10. 未实测／跳过项

1. **批量两条路由的 IP 限流**：没实现，未写测试（只有 §2.2 P3 的实测佐证）。
2. **非图片文件**：没实现上传期拒绝，未写测试（§4.3 是真引擎探针，不是测试）。
3. **同步路由 `/api/ocr/batch` 的边界**（恰好 20 张通过；超 20MB → `too_large`）：不在本夜范围，未测。
4. **`/api/ocr` 的「恰好 20MB 通过」**：未测。N162 只测了 20MB＋1 → 413。
5. **真实反向代理之后的端到端**：未实测，本机没有 nginx。第 5、6 条是 TestClient 模拟 peer 与转发头。
6. **并发下的限流**：先判后记不是原子操作，并发请求可能略超 10 次，未测。
7. **`tools/accept_night.py 165`**：未跑。
8. **前端**：未改、未构建、未做浏览器走查。
9. **IPv4-mapped IPv6 peer**：没处理、没测（§5.5）。
10. **golden／词库／规则数字**：本夜没重测；verify 读的是 night122 归档。

## 11. 待拍板

1. **批量两条路由要不要加 IP 限流**；加的话阈值怎么定（单张的 10 次／60 秒直接套用？一次批量算几次？）。
2. **非图片文件要不要在上传期拒绝**（MIME／魔数），拒绝回 400 还是 415。注意单张路由 `/api/ocr` 现在也是 200 ＋ `ocr_error`。
3. **§5 修复带出的两件部署事项**：
   - `docs/auth_deploy_checklist.md` 部署要点第 3 条要不要补一句「网段必须包含反代连到后端的源地址」。
   - 反代要点只写了 `X-Forwarded-Proto`，要不要要求反代改写 `X-Forwarded-For`（单层反代用 `$remote_addr` 覆盖最稳；`$proxy_add_x_forwarded_for` 追加也可，但真实客户端本身落在可信网段内时会被跳过）。这一条按 nginx 默认行为判断，未实测。
4. **IPv4-mapped IPv6 peer 要不要处理**（双栈监听才会遇到）。
5. **404 文案要不要统一**。实测（`eval/n165_probe_404.txt`）：`GET` 一个不存在的 job 回 `job 不存在（进程重启会清空作业表）`，非 owner 查别人的 job 回 `job 不存在`——两种响应体不同，可以据此区分作业是否存在，与 `_check_job_owner` docstring 写的「indistinguishable」不符。取消接口两种都是 `job 不存在`，没有这个问题。实际风险很低：job_id 是 `uuid4` 的前 12 位十六进制（48 bit），猜不中。
6. **README 另三处 659**（第 14／93／163 行）要不要同步。
7. **`KANBUN_TRUSTED_PROXIES` 里写裸 IPv6 地址会被当成 /32 网段**。实测（`eval/n165_misc_checks.txt`）：`10.0.0.1` → `10.0.0.1/32`（1 个地址，正确）；`::1` → `::/32`、`2001:db8::1` → `2001:db8::/32`（各 2^96 个地址）。原因在 `auth.py` 的「单个 IP 也视为 /32」只对 IPv4 成立。未修。
8. **取不到 peer 时 OCR 不限流**是否可接受。`request.client` 为空时 `get_client_ip` 返回 `None`（函数级实测），`/api/ocr` 的 `if client_ip:`（`main.py:1533`）为假、直接跳过限流——后半句是读代码，没有在真实取不到 peer 的传输上实测。
9. **沿用上夜（N164 §8）未动的**：flaky 隔离作用域、隔离的回归锁、`accept_night.py` 自身的 LLM 隔离、night135 工具的配额隔离、其余合并夜的 ROADMAP 补行、order_rate 阈值。

## 12. 证据文件哈希

哈希是**提交前工作区文件**的字节数。其中多数 `.txt` 是混合行尾（Python 输出重定向自带 CRLF，`echo` 追加的是 LF），而本机 `core.autocrlf=true`，入库时 git 会把 CRLF 归一成 LF——所以仓库里 blob 的哈希与下表不同。要核对请对工作区文件算。

| 文件（均在 `eval/`） | 字节 | SHA-256（前 16 位） |
| --- | --- | --- |
| `n165_pytest_baseline.txt` | 900 | `4227407ab9d5436b` |
| `n165_pytest_offline.txt` | 900 | `683632841207c2bf` |
| `n165_verify_readme.txt` | 3488 | `cbf3ed06e2fe5a55` |
| `n165_newtests_prefix.txt` | 3638 | `c1b9022c38bb6532` |
| `n165_newtests_postfix.txt` | 669 | `e0d715fee8309ca9` |
| `n165_probe_limits.txt` | 9082 | `8a8da55ecc26ed1d` |
| `n165_probe_nonimage.txt` | 8265 | `3a237a63211b2e6d` |
| `n165_probe_testclient.txt` | 1246 | `01025b183d03b526` |
| `n165_probe_404.txt` | 1450 | `bfbaf56751596000` |
| `n165_mutation.txt` | 3560 | `bb04a8e4b6f7c92e` |
| `n165_sha_before_mutation.txt` | 164 | `cf5c61607d0720e7` |
| `n165_sha_after_mutation.txt` | 164 | `cf5c61607d0720e7` |
| `n165_auth_diff.txt` | 1367 | `ffe3ec3e552fcd29` |
| `n165_ipaddr_check.txt` | 788 | `0053f95600b43306` |
| `n165_misc_checks.txt` | 251 | `df8bcec6e209fa51` |
| `n165_payload_sizes.txt` | 67 | `069557613797fb3b` |
| `n165_head.txt` | 576 | `bad182b96b760449` |
| `n165_status_tracked.txt` | 35 | `e15128b9e8d3097e` |

## 13. 复核补记（任务书重复下达；2026-12-12 03:07 起，另一会话追加）

本节由**另一个会话**追加，只追加、不改上面 §0–§12 的原文。开工心跳 03:07 落盘；收工心跳的时刻以 `SHIFT_LOG.md` 末行为准。

**起因**：同一份 N165 任务书在 N165（`dcfa415`，01:03:49 提交）和 N166（`6f4e15f`，02:45:26 提交）都已完成之后被再次下达。任务书的起点锚是「N164 提交后的 master」，实测不符，所以**没有重做**：重做会覆盖本报告和 `tests/test_night165_ocr_limits.py`，并在 master 上多出一个重复提交。按任务书「锚不对 → 先记 SHIFT_LOG、只做不冲突的步骤」处理：不改代码、不改测试、不改 README，只在当前 HEAD 上复核。

### 13.1 起点锚核对（实测）

| 项 | 实测 |
| --- | --- |
| HEAD | `6f4e15f83377333fa6ff6869ad9e8e9892c2349e` N166。任务书要求的是 N164 的 `286616af` → **不符** |
| ahead | `git rev-list --left-right --count origin/master...HEAD` ＝ `0 3`（N164 `286616af`＋N165 `dcfa415`＋N166 `6f4e15f`，未推） |
| 已跟踪改动 | 开工时仅 ` M eval/import_pid_9973821/book.md`（未触碰、不进提交）。本会话随后改动了 `SHIFT_LOG.md`（心跳）和本文件 |
| N165 交付物 | 已在库：`dcfa415` 共 32 文件 +1775 −1，提交文件里没有 `book.md`；其中 `backend/auth.py` 12 增 0 删、`tests/test_night165_ocr_limits.py` 401 增、`README.md` 1 增 1 删 |

证据：`eval/n165_recheck_audit.txt` 的 C 段（本节说的 A–G 段均指这个文件）。

### 13.2 对照任务书逐条核对 N165 交付物

| 任务书条目 | N165 交付 | 本会话核对 |
| --- | --- | --- |
| 读代码定位，报告写清文件:行号、阈值、拒绝方式 | §2.1、§5.3 | 对 §2／§5 引用的位置核对了 **23 个锚点行，在当前 HEAD 全部对上**（B 段）。N164 之后 `backend/` 只有 `auth.py` +12，`main.py` 没动（C 段） |
| 某项没实现就停下、不现场发明 | §3.3、§4.3 | 两项**至今仍未实现**（B 段）：`/api/ocr/batch`、`/api/ocr/batch/async` 函数体内 `RATE_LIMITER` 与 `get_client_ip` 各出现 0 次；三条路由函数体内 `content_type` 各出现 0 次 |
| IP 限流测试：同 IP 超阈值被拒（状态码＋错误体）／不同 IP 互不影响／窗口过后恢复；不许真等、不许 sleep | 测试 #1–#6 | #1–#6 的 `assert` 分别 6／4／7／8／6／4 条；全文件 `sleep(` 出现 0 次；假时钟 1 处（A 段） |
| async 边界：恰好 20MB 通过／多 1 字节拒绝／恰好 20 张通过／21 张拒绝 | 测试 #8–#12 | `assert` 分别 6／4／4／7／4 条（A 段） |
| 非图片文件拒绝 | 未实现 → 未写测试 | 仍未实现，继续待拍板（§11-2） |
| async job owner 隔离（非 owner 查 job 得 404） | 测试 #13 | `assert` 11 条，含 404 与错误体（A 段） |
| bug：最小修复＋回归测试＋报告写清现象／根因／改动 | §5；`auth.py` +12 −0；测试 #6、#7 | `git show --numstat dcfa415` 实测 `12 0 backend/auth.py`（C 段）；把修复那一行在内存里退回去后 #6、#7 变红（G 段的 A1） |
| 没有凑数测试 | §6 变异核对 | 见 13.3 的后两行 |
| 交付：pytest＋verify／报告／SHIFT_LOG／一次提交不推／book.md 不进／README 只改一处 | §7–§9 | 当前 HEAD 复测见 13.3；`dcfa415` 不含 `book.md`、README `1 1`（C 段） |

- 13 条测试逐条都有 `assert`，最少 3 条（#7），没有 0 条的（A 段）。
- 文件里的 `wait(` 2 处、`join(` 1 处是 `Event.wait`／`Thread.join` 的超时上限，用来等后台作业，不是 sleep。

**结论：N165 交付物相对任务书没有缺口，本会话没有需要补做的测试。**

### 13.3 当前 HEAD 实测

环境一律 `env -u KANBUN_LLM_API_KEY -u KANBUN_LLM_BASE_URL -u KANBUN_LLM_MODEL`；HEAD 均为 `6f4e15f`。

| 项 | 命令 | 起止 | 结果 | 证据（`eval/`） |
| --- | --- | --- | --- | --- |
| N165 测试文件单跑 | `python -m pytest tests/test_night165_ocr_limits.py -q` | 03:08:05 → 03:08:37 | **`13 passed in 25.47s`**，退出码 0 | `n165_recheck_newtests.txt` |
| 离线全量 pytest | `python -m pytest tests -q` | 03:08:40 → 03:09:44 | **`679 passed in 59.79s`**，退出码 0 | `n165_recheck_pytest_offline.txt` |
| verify | `python tools/verify_readme_facts.py` | 03:09:44 → 03:09:53 | `pytest --collect-only: 679 tests`；**`README 比对: 28/28 对上`**，退出码 0 | `n165_recheck_verify_readme.txt` |
| 变异核对重跑（原 12 处，打在 `main.py`） | `python -X utf8 eval/n165_mutation.py M1` … `M12` | 03:14:37 → 03:16:43 | 12 处退出码全是 1；每处变红的测试与 §6 的表**逐处一致** | `n165_recheck_mutation.txt` |
| 变异核对补 1 处（`A1`，打在 `auth.py`） | `python -X utf8 eval/n165_recheck_mutation_auth.py` | 03:18:12 → 03:18:34 | **`2 failed, 11 passed`**，退出码 1；变红的是 #6、#7，与 §5.1「修复前 2 failed」一致 | `n165_recheck_mutation_auth.txt` |

- 前三项在本会话里顺序跑，期间没有别的重活。
- 679 ＝ N165 收工时的 672 ＋ N166 新增的 7 条。本会话没有新增测试，README 数字表（第 18 行现为 679）不需要改。
- verify 输出里「OK（期望含」的行共 28 行（E 段）。
- 变异核对合计 13 处，**13 条新测试每一条都至少红过一次**（G 段）。13 处都是内存变异、不落盘：`backend/main.py`、`backend/auth.py` 的 SHA-256 在两次重跑的前后都相同（G 段）。
- `A1` 是本会话补的：原 12 处全打在 `main.py` 上，碰不到函数级测 `auth.get_client_ip` 的 #7。`A1` 把 `auth.py:379` 的 `if peer_is_trusted:` 在内存里改回修复前的 `if trusted:`。
- 这些数只说明 N165 的 13 条测试在 N166 之后仍然通过、仍然不是凑数的；**不是对 N166 的复核**。

### 13.4 N165 未决项的现状（只写本会话核实过的）

- **§11-3**（部署清单补两句）：N166 已补进 `docs/auth_deploy_checklist.md` §3（`git show --numstat 6f4e15f` 为 15 增 1 删）。本会话读了该提交的 diff；清单里的 nginx 写法仍**未在真实反代上实测**。
- **§10-3、§10-4**（同步路由边界、`/api/ocr` 恰好 20MB）：N166 的 `tests/test_night166_ocr_boundaries.py` 7 条已覆盖（读过该文件；这 7 条包含在本次 679 passed 里）。
- **§11-1、§11-2**（批量两条路由加 IP 限流、非图片文件上传期拒绝）：**仍未实现、未写测试，仍待拍板**。
- 其余各项本会话没有逐一复核。N166 的收工心跳写的是「待拍板 21 项见 REPORT_NIGHT166 §7（沿用 13＋新发现 8）」，本会话没有打开那一节核对。

### 13.5 本会话的改动

只追加，没有删改：

| 文件 | 变化 |
| --- | --- |
| `SHIFT_LOG.md` | +4（重放开工心跳、收工心跳两条，每行前留一个空行；`git diff --numstat` 实测 4 增 0 删） |
| `REPORT_NIGHT165.md` | 新增本节 |
| `eval/n165_recheck_newtests.txt`、`n165_recheck_pytest_offline.txt`、`n165_recheck_verify_readme.txt` | 新增（13.3 前三项的证据） |
| `eval/n165_recheck_mutation.txt`、`n165_recheck_mutation_auth.py`、`n165_recheck_mutation_auth.txt` | 新增（13.3 后两项的输出与补的驱动） |
| `eval/n165_recheck_audit.py`、`n165_recheck_audit.txt`、`n165_recheck_hashes.txt` | 新增（只读核对脚本、输出、证据哈希） |
| `eval/n165_recheck_hb_open.txt`、`n165_recheck_hb_close.txt` | 新增（两条心跳的文本源；`@@TIME@@` 由 `eval/n166_hb.py` 在落盘那一刻替换） |

- 代码、测试、README、词库、规则、golden、`ACCEPT_LOG.md` 均未动。心跳用的是已在库的 `eval/n166_hb.py`，没有新造工具。
- `tools/accept_night.py 165` 仍然**没有跑**（任务书没要求，跑了会给 `ACCEPT_LOG` 追加一行）。
- `n165_recheck_audit.txt` 是在写本节、落收工心跳**之前**跑出来的：所以它的 C 段只列出当时已改的 `SHIFT_LOG.md` 和 `book.md`，D 段的收工心跳一行显示「未找到」。

### 13.6 证据文件哈希

同 §12 的说明：这是**提交前工作区文件**的字节数，`.txt` 多为混合行尾，入库时会被归一，仓库里 blob 的哈希与此不同。表由 `python eval/n165_recheck_audit.py --hashes` 生成（`eval/n165_recheck_hashes.txt`）；该文件自身和收工心跳文本 `n165_recheck_hb_close.txt` 产生在哈希表之后，未列入。

| 文件（均在 `eval/`） | 字节 | SHA-256（前 16 位） |
| --- | --- | --- |
| `n165_recheck_newtests.txt` | 205 | `2147df5593339289` |
| `n165_recheck_pytest_offline.txt` | 935 | `64086cefc3e6ce14` |
| `n165_recheck_verify_readme.txt` | 3556 | `3cc76cf9b0324a97` |
| `n165_recheck_hb_open.txt` | 1065 | `1bdd726ba50ae45d` |
| `n165_recheck_audit.py` | 12878 | `a85ec583bedc7f60` |
| `n165_recheck_audit.txt` | 5920 | `646d9a8b4d0786bd` |
| `n165_recheck_mutation.txt` | 11009 | `8a4b77700aae303b` |
| `n165_recheck_mutation_auth.py` | 2303 | `aa845bb11fee712e` |
| `n165_recheck_mutation_auth.txt` | 1339 | `d30e34eedf5e11e3` |

- 提交前把本节的数字用一次性脚本逐个对回了证据文件（每项要求「§13 原文里有这个串」且「证据文件里有对应的串或数值」）：64 项、0 项不符。脚本放在系统临时目录、没有入库，这一条无法在仓库里复跑；上面各处括号里标的 A–G 段和证据文件名才是可复查的出处。
