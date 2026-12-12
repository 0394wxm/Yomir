# 生产冒烟清单（kundokucho.com 部署后验收）

> **这是一份待执行文件。** 生产环境尚未部署，下列每一项都**没有执行过**。
> 任何一项在「执行并留下证据」之前不得标为通过；执行结果只填在 §12 的登记表里，
> 不要回改各条正文。冒烟不替代 `docs/auth_deploy_checklist.md`：那边是上线前的配置与阻断条件，
> 这边是部署完成之后，从外网逐项确认「真的按预期在工作」。

- 编写：Night 166（2026-12-12），对应代码 master `dcfa415`（N165）。Night 168（2026-12-12）更新 S09/S10/S13/S16/S27 以反映 N168 N1 注册开关与 N167 前端 UI 变更。
- 预期值的来源有两种，逐条标明：**〔代码〕**＝读 `backend/*.py`／`frontend/src/App.tsx` 的对应行；
  **〔本地实测〕**＝当晚在本机用探针跑出来的（`eval/n166_smoke_local_probe.py` → `eval/n166_smoke_local_probe.txt`，
  口径：TestClient＋一次性临时库＋离线 LLM＋桩 OCR 引擎＋SMTP 不配置）。
- 生产与本地必然不同的三处：`modern`（LLM 译文，本地离线是占位）、OCR（本地是桩，生产是真模型）、
  SMTP（生产按「注册关闭」不配置）。这三处的预期只来自代码与设计稿，本地没有实测条件。

## 0. 执行约定

1. **时机**：部署完成，并按 `docs/auth_deploy_checklist.md` §4 做完数据库备份与迁移之后。
2. **变量**：以下命令都在一台能联网的 Linux 机器上执行（需要 `curl`、`openssl`、`python3`）；标「服务器上」的命令登录服务器执行。
   ```bash
   BASE=https://kundokucho.com
   mkdir -p smoke && cd smoke          # 每项的原始输出存这里，登记表填文件名
   ```
3. **顺序**：按编号执行。S14–S17 会消耗并最终用光执行机这一个 IP 的**访客当日额度**（5000 字，UTC 日界），
   所以依赖访客额度的项排在它们前面；需要另一台设备（另一个网络）的项标了「设备 B」。
4. **配额提醒**：访客额度按 IP 共享。同一个办公室／家庭网络里别人用掉的额度也算在你头上，S12 看到 `committed` 不为 0 时先排除这个原因。
5. **判定**：只有「实际输出符合预期」才记 PASS；命令报错、超时、输出不符一律记 FAIL 并保留原始输出；
   前置条件不满足（例如没有会员账号）记 BLOCKED，不要记 PASS，也不要跳过不记。

## 1. 基础与 HTTPS

### S01 HTTP 跳转 HTTPS、首页可打开
- 命令：
  ```bash
  curl -sI http://kundokucho.com/ | head -5
  curl -sI https://$BASE/ | head -8
  ```
- 预期：第一条是 `301` 或 `308`，`Location` 指向 `https://kundokucho.com/`；第二条 `200`，`content-type` 含 `text/html`。

### S02 证书有效期与域名匹配
- 命令：
  ```bash
  echo | openssl s_client -servername kundokucho.com -connect kundokucho.com:443 2>/dev/null \
    | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
  curl -sSvI https://$BASE/ -o /dev/null 2>&1 | grep -E 'SSL certificate verify|expire date|issuer:'
  ```
- 预期：`notAfter` 晚于执行日 **20 天以上**（Let's Encrypt 一类是 90 天证书，剩不到 20 天说明续期已经出问题）；
  `subject`／`subjectAltName` 含 `kundokucho.com`（如果 www 也解析过来，也要含 `www.kundokucho.com`）；
  `issuer` 是公开 CA（不是自签）；curl 一行是 `SSL certificate verify ok.`。

### S03 自动续期已配置且能成功演练（服务器上）
- 命令（按实际用的反代二选一）：
  ```bash
  # Nginx ＋ Certbot
  systemctl list-timers certbot.timer --all
  sudo certbot renew --dry-run
  # Caddy（自动续期，看服务与日志）
  systemctl status caddy --no-pager | head -5
  journalctl -u caddy --since '-7d' --no-pager | grep -iE 'renew|certificate' | tail -20
  ```
- 预期：Certbot——`certbot.timer` 是 `active` 且有下一次触发时间；`--dry-run` 输出
  `Congratulations, all simulated renewals succeeded`。Caddy——服务 `active (running)`，近 7 天日志里没有续期失败。
  两个都没装 → **FAIL**（证书到期站点会整站不可用），需要先配好。

## 2. Cookie 与会话

> **前置：需要一个已验证的会员账号。** 注册关闭期间产品内没有创建途径（见 S09），
> 由部署方决定怎么准备（例如临时配好 SMTP 注册并验证一个测试账号后再撤掉 SMTP 配置，或开放注册后补做 S05／S07／S08／S30）。
> 没有账号时这几项记 BLOCKED。

### S05 登录响应的 Cookie 带 Secure
- 命令：
  ```bash
  curl -s -i -c cookies.txt -X POST $BASE/api/auth/login \
    -H 'Content-Type: application/json' -H "Origin: $BASE" \
    -d '{"email":"<测试会员邮箱>","password":"<密码>"}'
  ```
- 预期：`HTTP/1.1 200 OK`；两行 `set-cookie`：
  `session_id=…; HttpOnly; Path=/; SameSite=lax; Secure` 与 `csrf_token=…; Path=/; SameSite=lax; Secure`
  （属性的先后以实际为准，判定的点是：两个都含 `Secure`，`session_id` 含 `HttpOnly`，`csrf_token` 不含 `HttpOnly`）。
  响应体 `{"ok":true,"message":"登录成功","user":{…,"status":"active"}}`。
- 依据：〔代码〕`backend/auth.py:244-258`（`is_secure` 两个来源：请求 scheme 是 https，或 `KANBUN_SECURE_COOKIE=1`）；
  〔本地实测〕探针 S8b／S8c。
- 反向检查：如果这里**没有** `Secure` → 反代没传 `X-Forwarded-Proto`，且没设 `KANBUN_SECURE_COOKIE=1` → **FAIL**
  （Cookie 可能经明文发送）。

### S06 会话有效
- 命令：`curl -s -b cookies.txt $BASE/api/auth/me`
- 预期：`{"authenticated":true,"user":{"id":…,"email":"<测试会员邮箱>","status":"active",…}}`——`authenticated` 为 true，`status` 必须是 `active`。

### S07 CSRF：缺令牌或跨站 Origin 被拒
- 命令：
  ```bash
  curl -s -i -b cookies.txt -X POST $BASE/api/auth/logout                 # 不带 X-CSRF-Token
  curl -s -i -b cookies.txt -X POST $BASE/api/auth/logout -H "Origin: https://evil.example" \
    -H "X-CSRF-Token: $(grep csrf_token cookies.txt | awk '{print $7}')"   # 跨站 Origin
  ```
- 预期：两条都是 `403`；响应体分别是 `{"detail":"CSRF 令牌无效或缺失"}` 与 `{"detail":"跨站请求拒绝 (Origin mismatch)"}`。
- 依据：〔代码〕`backend/auth.py:168-174`、`:146-156`。本地探针没有覆盖这两条，属〔代码〕。

### S08 登出后会话失效
- 命令：
  ```bash
  curl -s -i -b cookies.txt -c cookies.txt -X POST $BASE/api/auth/logout \
    -H "X-CSRF-Token: $(grep csrf_token cookies.txt | awk '{print $7}')"
  curl -s -b cookies.txt $BASE/api/auth/me
  ```
- 预期：登出 `200`＋`{"ok":true,"message":"已成功登出"}`，两个 `set-cookie` 都是把值清空并带 `Max-Age=0`；
  之后的 `/api/auth/me` 返回 `{"authenticated":false,"user":null}`。
  再拿登出前保存的旧 `session_id` 请求 `/api/auth/me`，同样是未登录（服务器端会话已撤销——这一句来自设计稿 §2，本地探针没有测旧 cookie 重放）。
- 依据：〔代码〕设计稿 §2「登出立即撤销当前会话」；〔本地实测〕探针 S9h／S9i。

## 3. 注册关闭

> **先看这一段。** N168 N1 起新增注册开关 `KANBUN_REGISTRATION_ENABLED`：设 `"0"` 时
> POST /api/auth/register 与重发验证邮件端点直接返回 503「注册暂未开放」，不建用户行、不发信。
> 未设或 `"1"` 时回到原来的 SMTP 行为（发信函数失败同样转 503）。
> 生产部署**必须设 `KANBUN_REGISTRATION_ENABLED=0`**（与拍板一致：B1 SMTP 闭合前不得开放注册）。

### S09 注册被拒：503
- 命令：
  ```bash
  TS=$(date +%s)
  curl -s -i -X POST $BASE/api/auth/register -H 'Content-Type: application/json' \
    -d "{\"email\":\"smoke-$TS@example.com\",\"password\":\"Smoke-Pass-2026!\"}"
  ```
- 预期：`HTTP/1.1 503 Service Unavailable`；响应体 `{"detail":"注册暂未开放"}`。
- 依据：〔代码〕`backend/main.py:662-666`（N168 N1 新增 `is_registration_enabled` 检查，503 文案改为「注册暂未开放」）；〔本地实测〕探针 S7a。
- **反向检查**：如果返回 `200` → 生产配了 SMTP，注册实际上是**开着**的 → 按拍板（B1/B2 未闭合前不得开放注册）这是 **FAIL**，立即撤掉 SMTP 配置。

### S10 注册页面表现（浏览器，无痕窗口）
- 操作：打开 `$BASE/` → 点「注册」→ 填一个全新邮箱和 12 位以上密码 → 点「提交」。
- 预期：表单下方出现后端的文案「注册暂未开放」（`frontend/src/App.tsx:400` 取 `data.detail`）；
  输入框内容保留（不清空）。**页面上不再显示「新規登録」tab**（`frontend/src/App.tsx:1270`、`registrationOpen=false` 时条件渲染）；
  「ログイン」「メール確認」「パスワード再発行」三个 tab 仍显示。
- 依据：〔代码〕N168 N1 前端变更（`fetchAuthState` 回 `registrationOpen`、注册关闭隐藏 tab）。当晚没有做浏览器走查。

### S11 未验证账号不能登录
- 命令（用 S09 的邮箱与密码）：
  ```bash
  curl -s -i -X POST $BASE/api/auth/login -H 'Content-Type: application/json' \
    -d '{"email":"smoke-<S09 的时间戳>@example.com","password":"Smoke-Pass-2026!"}'
  ```
- 预期：`403`；`{"detail":"账号尚未验证，请检查您的验证邮件或申请重新发送"}`；响应里**没有** `set-cookie`。
- 依据：〔代码〕`backend/main.py:756-757`。同时说明 S09 那次请求确实建了未验证用户（上面的副作用）。

## 4. 访客配额

### S12 配额初值
- 命令：`curl -s $BASE/api/quota`
- 预期：
  ```json
  {"subject_type":"guest_ip","subject_id":"<64 位十六进制>","limit":5000,
   "committed":0,"reserved":0,"remaining":5000,
   "period_start":"<今天 UTC 日期>T00:00:00Z","reset_at":"<明天 UTC 日期>T00:00:00Z"}
  ```
  执行机今天没用过时 `committed` 是 0；不为 0 见 §0 第 4 条。`subject_type` 不是 `guest_ip` → 请求带上了会员 cookie，去掉 cookie 重测。
- 依据：〔代码〕`backend/db.py:676-712`、`backend/auth.py:291-297`；〔本地实测〕探针 S2。

### S13 页面显示访客配额（浏览器，无痕窗口）
- 操作：打开 `$BASE/`，不登录。
- 预期：右上角竖排条显示「访客：5,000/5,000/日」；「本日额度」卡片显示
  「访客：5,000/日（按网络 IP 共享）」和「剩余 5,000 字 · UTC 周期 <日期> · 重置于 <本地时间>」。
- 依据：〔代码〕`frontend/src/App.tsx:1225`（竖排条 `quota-strip`）、`:460`（`quotaDetailText` 明细）。当晚没有做浏览器走查。

### S14 训读真调用：返り点＋書き下し文，并扣减额度
- 命令：
  ```bash
  curl -s -X POST $BASE/api/kundoku -H 'Content-Type: application/json' \
    -d '{"text":"學而時習之不亦説乎"}' | tee S14.json | python3 -m json.tool
  curl -s $BASE/api/quota
  ```
- 预期：HTTP 200，响应含 `hakubun`／`kaeriten_text`／`kakikudashi`／`modern`／`glossary`／`engine`／`error` 等字段；
  `kaeriten_text` 非空且带返り点标记；`kakikudashi`（書き下し文）非空；`error` 为空串。
  本地同一句的引擎输出见 §11 对照表（引擎是确定性的，生产应逐字相同）。
  **`modern`**：生产配了 LLM 时是现代语译文；如果内容是「待接入 LLM」一类的占位 → LLM 环境变量没有注入后端进程，
  训读本身算通过，但 `modern` 一项记 FAIL。
  第二条命令的 `committed` 比执行前多 **9**（这句是 9 个有效字符，空白不计），`remaining` 相应少 9。
- 依据：〔代码〕`backend/main.py:100-116`（响应字段）、`backend/auth.py:302-316`（有效字符口径）；〔本地实测〕探针 S3／S4。

### S15 额度用尽：429 与响应体
- 命令（一次请求 5004 个有效字符，必超剩余额度）：
  ```bash
  TEXT=$(python3 -c "print('\n'.join(['學而時習之不亦説乎']*556))")
  python3 - "$TEXT" <<'PY' > S15_body.json
  import json,sys; print(json.dumps({"text": sys.argv[1]}, ensure_ascii=False))
  PY
  curl -s -i -X POST $BASE/api/kundoku -H 'Content-Type: application/json' --data-binary @S15_body.json | tee S15.txt | head -20
  ```
- 预期：`HTTP/1.1 429 Too Many Requests`；响应体是对象：
  `{"detail":{"message":"本日额度已用尽","limit":5000,"used":<已用>,"requested":5004,"reset_at":"<明天 UTC>T00:00:00Z"}}`。
  之后 `/api/quota` 的 `committed` 不变（被拒的请求不扣费）。
- 依据：〔代码〕`backend/main.py:546-549`；〔本地实测〕探针 S5b／S5c。

### S16 429 时输入保留（浏览器）
- 操作：无痕窗口打开 `$BASE/`，在白文框粘贴一段明显超过剩余额度的文本（例如 S15 那段）→ 点「訓読」。
- 预期：页面提示「本日额度已用尽：本次 <N> 字已用尽 5000 字/日上限，额度将于 <本地时间>（本地时间）重置。请修改白文后明日再试，或登录会员账号。」；
  **白文输入框里的文本原样保留**；页面没有自动重试（网络面板里只有一次 `/api/kundoku`）。
- 依据：〔代码〕`frontend/src/App.tsx:859-871`（`res.status === 429` 分支）。当晚没有做浏览器走查；必须在生产用浏览器确认，这一项不能用 curl 代替。

### S17 UTC 跨日归零（需跨日执行）
- 操作：S15 之后，等下一个 UTC 00:00 过后，再执行 `curl -s $BASE/api/quota`。
- 预期：`committed` 回到 0、`remaining` 回到 5000，`period_start` 是新的 UTC 日期。
- 依据：〔代码〕`backend/db.py:676-712`；自动化测试 `tests/test_night162_quota.py::test_quota_utc_midnight_rollover_resets`。生产未实测。

## 5. OCR

### S18 单图上传
- 命令（`page.png` 换成任意一张竖排汉文页面图，20MB 以内）：
  ```bash
  curl -s --max-time 300 -X POST $BASE/api/ocr -F "file=@page.png;type=image/png" | tee S18.json | python3 -m json.tool
  ```
- 预期：HTTP 200；`"status":"ok"`；`hakubun` 非空；`line_count` ≥ 1；另有 `elapsed_sec`、`note`、`disclaimer`。
  第一次调用含模型加载，可能要几十秒。
- 失败形态（都算 FAIL，按下面的值定位原因）：
  `"status":"not_implemented_yet"` → 服务器上缺 OCR 运行目录 `ocr_runtime/`（`backend/main.py:1545-1550`，按 `backend/ocr_engine.py` 头部注释解压）；
  `"status":"ocr_error"` → 引擎处理异常，看服务端日志。
- 依据：〔代码〕`backend/main.py:1524-1566`。本地探针用的是桩引擎（探针 S12 只验证了响应结构），真模型的识别质量只能在生产看。

### S19 OCR 不扣字符额度
- 命令：S18 前后各执行一次 `curl -s $BASE/api/quota`，对比 `committed`。
- 预期：两次相同（OCR 本身不计费，文字送去训读时才计费）。
- 依据：设计稿 `docs/auth_quota_design.md` §4「各端点计费范围」；〔代码〕`/api/ocr` 路由内没有配额调用。生产未实测。

### S20 OCR 频率限制
- 命令（同一 IP 连发 11 次，用小图）：
  ```bash
  for i in $(seq 1 11); do curl -s -o /dev/null -w "$i %{http_code}\n" -X POST $BASE/api/ocr -F "file=@page.png;type=image/png"; done
  ```
- 预期：前 10 次 `200`，第 11 次 `429`（响应体 `{"detail":"OCR 请求过于频繁，请稍后再试"}`）；等 60 秒后再发一次恢复 `200`。
- 依据：〔代码〕`backend/main.py:1530-1537`；自动化测试 `tests/test_night165_ocr_limits.py`（7 条限流用例）。生产未实测。
  注意：只有单图路由有这个限制，两条批量路由没有（待拍板项，不要把它们当成已有限制去验）。

## 6. EPUB 导出

### S21 客户端文本导出（不依赖训读结果、不扣额度）
- 命令：
  ```bash
  curl -s -D S21_headers.txt -X POST $BASE/api/export/epub -H 'Content-Type: application/json' \
    -d '{"title":"冒烟","chapters":[{"hakubun":"學而時習之","kakikudashi":"学んで時に之を習う","kaeriten_text":"學而時習之"}]}' \
    -o S21.epub
  cat S21_headers.txt; head -c 2 S21.epub | xxd
  python3 -c "import zipfile;z=zipfile.ZipFile('S21.epub');print(z.namelist());print(z.read('mimetype'))"
  ```
- 预期：`200`；`content-type: application/epub+zip`；
  `content-disposition: attachment; filename="kanbun_hakubun_<当天 YYYYMMDD>.epub"`；
  文件前两个字节是 `PK`；zip 内第一个条目是 `mimetype`，内容 `application/epub+zip`。
- 依据：〔代码〕`backend/main.py:868-876`、`:934-958`；〔本地实测〕探针 S10。

### S22 已落库的训读结果导出
- 命令（先做过 S14）：`curl -s -D - "$BASE/api/export/epub?limit=5" -o S22.epub`
- 预期：`200`，文件名 `kanbun_<当天 YYYYMMDD>.epub`，其余同 S21。当前主体没有任何训读结果时是
  `404`＋`{"detail":"没有可导出的训读结果"}`（`backend/main.py:914-916`）。
- 依据：〔代码〕`backend/main.py:879-920`；〔本地实测〕探针 S11a／S11c。
- **已知问题（Night 166 发现，未修，待拍板）**：导出「又长又高度重复」的结果会很慢。本地实测 `backend/epub_export.py:103` 的对齐算法
  在重复文本上每翻一倍耗时约 ×8（720 字 1.85 秒；4203 字的重复文本两次都超过 120 秒不返回），正常不重复的文本 4017 字只要 1.8 秒。
  冒烟时用正常文本即可；若这一项迟迟不返回，先看历史里有没有粘贴过重复内容的记录。细节见 `REPORT_NIGHT166.md` §5-B。

### S23 导出的 EPUB 能打开（可选，目视）
- 操作：用 Calibre 的电子书阅读器打开 `S22.epub`，进入任一章。
- 预期：目录可点进章节；正文纵排（从右向左）；返り点以小字标在汉字旁；白文换行处换列。
- 依据：N159 v4 在本机 Calibre 上对同类 EPUB 的目视结论（`REPORT_NIGHT159.md`）；生产产物未目视。

## 7. 整本导入（小 PID 全流程）

> 用 PID `9973821`（6 页的书，N153／N154／N159 用过），`limit:1` 只导第一页。整本约 10 分钟（N159 实测 6 页 OCR 573.8 秒）。
> 导入会**按页扣访客额度**；额度不够时作业以 `quota_exceeded` 结束并保留已完成的页。所以本组要在 S15 之前做。

### S24 提交作业
- 命令：
  ```bash
  curl -s -X POST $BASE/api/books/import -H 'Content-Type: application/json' -d '{"pid":"9973821","limit":1}'
  ```
- 预期：HTTP `202`；`{"job_id":"<12 位十六字符>"}`。
- 依据：〔代码〕`backend/main.py:1406-1453`。

### S25 轮询进度到完成
- 命令（把 `<job_id>` 换成 S24 的值）：
  ```bash
  for i in $(seq 1 60); do curl -s $BASE/api/books/import/<job_id> | tee -a S25.jsonl; echo; sleep 10; done
  ```
- 预期：`status` 依次出现 `queued`／`running` → 最终 `done`；`total` 为 1、`done` 为 1、`percent` 为 100.0；
  `pages[0].status` 为 `"ok"`；`error` 为空串。
- 依据：〔代码〕`backend/main.py:1456-1476`。本地当晚没有重跑导入（需要真 OCR 模型与 NDL 网络）。

### S26 取结果
- 命令：`curl -s $BASE/api/books/import/<job_id>/result | python3 -m json.tool`
- 预期：`title` 非空；`pages[0]` 的 `hakubun`／`kaeriten_text`／`kakikudashi` 都非空；`summary.ok` 为 1。
- 依据：〔代码〕`backend/main.py:1479-1508`。

### S27 页面上的整本导入与导出（浏览器）
- 操作：无痕窗口打开 `$BASE/` → 在「NDL 图书 PID（纯数字）」填 `9973821`、页数填 `1` → 开始；
  等进度走完 → 查看结果 → 点「白文 EPUB」下载。
- 预期：进度与逐页状态会更新；完成后显示这一页的白文与「② 書き下し文」；下载得到 `.epub`，能按 S23 打开。
- 依据：〔代码〕`frontend/src/App.tsx:1488-1502`（PID／页数输入）、`:1165-1178`（`downloadEpubRaw`）、`:1655`（白文 EPUB 按钮）。当晚没有做浏览器走查。

### S28 导入扣了额度
- 命令：S24 前后各一次 `curl -s $BASE/api/quota`。
- 预期：`committed` 增加（增量＝这一页进入训读的有效字符数；OCR 本身不计费）。
- 依据：设计稿 §4；自动化测试 `tests/test_night162_quota.py::test_book_import_quota_exceeded_keeps_done_pages`。生产未实测。

## 8. 历史与资源的主体隔离

> **口径先说清。** 访客的主体是「IP」（`backend/auth.py:291-297`），不是浏览器。
> 所以**同一个 IP 下的两个浏览器（或清了 cookie 的同一浏览器）看到的是同一份访客历史**——这是设计行为（设计稿 §1：同一 IP 下访客共享）。
> 「换浏览器／清 cookie 查不到他人记录」成立的范围是：不同网络之间；会员与访客之间；会员与会员之间。
> 「设备 B」＝另一台走**移动网络**（不同 IP）的设备。

### S29 不同 IP 的访客互不可见（设备 B）
- 操作：设备 A 在首页做一次训读（S14）；设备 B 打开 `$BASE/`。
- 预期：设备 B 的历史是空的，看不到设备 A 那一条；设备 B 的 `/api/quota` 里 `subject_id` 与设备 A 的不同。
- 依据：〔代码〕`backend/main.py:604-615`；〔本地实测〕探针 S6a／S6b（不同 IP 的访客历史互不可见）、S6c（同 IP、无 cookie 的新客户端看到同一份——即上面说的设计行为）。

### S30 会员与访客、会员与会员互不可见（需要两个会员账号，否则只做前半）
- 操作：会员甲登录后做一次训读 → 登出（或清 cookie）后同一浏览器刷新首页 → 会员乙登录。
- 预期：登出后的访客视图里没有会员甲那一条；会员乙的历史里也没有；会员甲重新登录后那一条还在。
- 依据：〔代码〕`backend/main.py:604-615`（按主体过滤）；〔本地实测〕探针 S9a–S9d。

### S31 拿别人的 request id 导出 EPUB（设备 B）
- 操作：设备 A 在 `curl -s $BASE/api/history` 里取一条 `id`；设备 B 执行：
  ```bash
  curl -s -i "$BASE/api/export/epub?ids=<设备 A 的 id>"
  ```
- 预期：`404`；`{"detail":"request id 不存在或不属于当前主体: [<id>]"}`。
- 依据：〔代码〕`backend/main.py:899-910`；〔本地实测〕探针 S11b。

### S32 拿别人的导入作业号查询／取消（设备 B）
- 操作：设备 B 用设备 A 在 S24 得到的 `<job_id>`：
  ```bash
  curl -s -i $BASE/api/books/import/<job_id>
  curl -s -i -X POST $BASE/api/books/import/<job_id>/cancel
  ```
- 预期：两条都是 `404`＋`{"detail":"job 不存在"}`；设备 A 再查自己的作业，状态没被改动。
- 依据：〔代码〕`backend/main.py:1456-1462`、`:1511-1517`；自动化测试 `tests/test_night165_ocr_limits.py`（owner 隔离用例，OCR 作业；导入作业的同一校验函数）。本地探针没有覆盖导入作业的跨主体查询。

## 9. 反向代理与真实 IP（N165 修复带出的部署验证）

> 应用的访客配额、限流都按「客户端 IP」计。反代部署下这个 IP 取自 `X-Forwarded-For`，
> 且只有当后端看到的 TCP 对端（即反代）落在 `KANBUN_TRUSTED_PROXIES` 网段内时才读这个头（`backend/auth.py:357-379`）。
> 这一组验证的就是这条链路在生产上是否配对。

### S33 不同网络得到不同的访客身份（设备 B）
- 操作：设备 A 与设备 B 各执行 `curl -s $BASE/api/quota`，比较 `subject_id`。
- 预期：两者**不同**。相同 → 后端把所有人都算成了反代的地址（可信网段没包含反代连到后端的源地址，或反代没传 `X-Forwarded-For`）→
  所有访客共享同一份 5000 字额度 → **FAIL**。
- 依据：〔代码〕`backend/auth.py:339-390`。本地探针没有覆盖（没有反代）。

### S34 客户端伪造 `X-Forwarded-For` 无效
- 命令（同一台设备）：
  ```bash
  curl -s $BASE/api/quota | python3 -c "import json,sys;print(json.load(sys.stdin)['subject_id'])"
  curl -s $BASE/api/quota -H 'X-Forwarded-For: 198.51.100.7' | python3 -c "import json,sys;print(json.load(sys.stdin)['subject_id'])"
  ```
- 预期：两行**相同**。不同 → 反代把客户端自带的 `X-Forwarded-For` 原样转给了后端，访客可以自报 IP 换身份、绕过配额与限流 → **FAIL**
  （反代需要覆盖这个头，单层反代用 `$remote_addr`）。这一条按反代的常见默认行为推断，本地没有反代、未实测。
- 依据：〔代码〕`backend/auth.py:379-390`（取右侧第一个非可信地址）。

### S35 后端端口不对外暴露
- 命令：`curl -s -m 5 -o /dev/null -w '%{http_code}\n' http://<服务器公网 IP>:8000/health`
- 预期：连不上（超时或拒绝；`000`）。能返回 `200` → 后端直接暴露在公网 → **FAIL**（任何人可以绕过反代直连，此时没有可信代理、按其对端 IP 计，还少了 TLS）。

## 10. 运维行为

### S36 重启后的状态
- 操作：重启后端进程后，再查 S24 的作业号、`/api/history`、`/api/quota`。
- 预期：作业查询 `404`＋`{"detail":"job 不存在"}`（作业表只在进程内存里，`backend/main.py:1456-1461`）；
  历史与配额**仍在**（在 SQLite 里）。重启后首页能打开、`/health` 为 `{"ok":true,…}`。

### S37 首页与静态资源
- 命令：`curl -s -o /dev/null -w '%{http_code} %{content_type}\n' $BASE/`，再从首页 HTML 里取一个 `/assets/*.js` 与 `/assets/*.css` 各请求一次。
- 预期：三个都是 `200`；JS 的 `content-type` 含 `javascript`，CSS 含 `text/css`。

## 11. 本地探针对照（供 S14 等比对，不是生产结果）

> 这一节是 Night 166 当晚在本机跑出来的值，**只用来对照**，不代表生产已通过。
> 口径：TestClient＋一次性临时库＋离线 LLM＋桩 OCR 引擎＋SMTP 不配置。
> 完整原始输出：`eval/n166_smoke_local_probe.txt`（37 条记录，02:23:54 → 02:27:08，脚本 `eval/n166_smoke_local_probe.py`）。

| 清单项 | 本地实测 |
|---|---|
| S01 | `GET /health` → `{"ok":true,"engine_loaded":true,"ocr_available":true,"engine_error":""}` |
| S12 | `{"subject_type":"guest_ip","subject_id":"<64 位十六进制>","limit":5000,"committed":0,"reserved":0,"remaining":5000,"period_start":"<UTC 日期>T00:00:00Z","reset_at":"<次日 UTC 日期>T00:00:00Z"}` |
| S14 | 200；`kaeriten_text`＝`學二而時習之一不二亦説一乎`（末尾带一个换行），`kakikudashi`＝`而して時に習いて之を学ぶは亦た説ばずや`，`modern`＝`待接入 LLM（占位）`（离线时的占位），`engine`＝`udkundoku`，`error`＝空串；之后 `committed` 9、`remaining` 4991 |
| S15 | 一段 467 行同句（4203 字）的请求 200 之后 `committed` 是 4212；再请求 900 字 → 429，响应体 `{"detail":{"message":"本日额度已用尽","limit":5000,"used":4212,"requested":900,"reset_at":"2026-12-12T00:00:00Z"}}`；之后 `committed` 仍是 4212 |
| S29 | 另一个 IP 的访客历史 0 条；同 IP、不带 cookie 的新客户端看到同样的 2 条（按 IP 共享） |
| S30 | 会员甲 1 条；同 IP 的访客 0 条、不含甲那一条；会员乙 0 条 |
| S09 | 全新邮箱 → 503 `{"detail":"邮件服务暂不可送达，请稍后重试"}`；同一邮箱再请求 → 200 `{"ok":true,"message":"如果该邮箱尚未注册，验证邮件已发送到您的邮箱，请检查收件箱。"}`；临时库里留下 1 行 `unverified` 用户、1 行令牌 |
| S05 | 不设 `KANBUN_SECURE_COOKIE`、请求 scheme 为 http 时：`session_id=…; HttpOnly; Path=/; SameSite=lax`、`csrf_token=…; Path=/; SameSite=lax`（都没有 `Secure`）；设 `KANBUN_SECURE_COOKIE=1` 或 scheme 为 https 时：两条末尾都多出 `; Secure` |
| S06／S08 | 已登录的 `/api/auth/me` → `{"authenticated":true,"user":{…,"status":"active"}}`；登出 200 `{"ok":true,"message":"已成功登出"}`，两个 cookie 被清（`Max-Age=0`）；之后 `/api/auth/me` → `{"authenticated":false,"user":null}` |
| S21 | 200；`content-type: application/epub+zip`；`content-disposition: attachment; filename="kanbun_hakubun_20261212.epub"`；2382 字节，`PK` 开头，6 个条目，首条目 `mimetype`＝`application/epub+zip` |
| S22／S31 | 本主体没有结果 → 404 `{"detail":"没有可导出的训读结果"}`；别的主体拿本主体的 id → 404 `{"detail":"request id 不存在或不属于当前主体: [1, 2]"}` |
| S18 | 桩引擎下 200，字段 `disclaimer`／`elapsed_sec`／`hakubun`／`line_count`／`note`／`status`，`status`＝`ok` |
| S24 | `pid` 非数字 → 400 `{"detail":"pid 必须为纯数字字符串"}`（真实导入当晚本地没有重跑） |

本地探针**没有覆盖**、预期只来自代码的项：S03、S07、S10、S11、S13、S16、S17、S19、S20、S23、S25–S28、S32–S37。
其中标了「浏览器」的几项（S10、S13、S16、S27）必须在实际页面上确认，不能用接口结果代替。

## 12. 结果登记表

> 全部为**未执行**。执行后只改这张表：`未执行` → `PASS`／`FAIL`／`BLOCKED`，并填时间、执行人、证据文件。

| 编号 | 项目 | 状态 | 执行时间 | 执行人 | 证据 | 备注 |
|---|---|---|---|---|---|---|
| S01 | HTTP 跳转 HTTPS、首页 | 未执行 | | | | |
| S02 | 证书有效期与域名 | 未执行 | | | | |
| S03 | 自动续期演练 | 未执行 | | | | 服务器上执行 |
| S05 | 登录 Cookie 带 Secure | 未执行 | | | | 需会员账号 |
| S06 | 会话有效 | 未执行 | | | | 需会员账号 |
| S07 | CSRF 拒绝 | 未执行 | | | | 需会员账号 |
| S08 | 登出后会话失效 | 未执行 | | | | 需会员账号 |
| S09 | 注册关闭：503 | 未执行 | | | | KANBUN_REGISTRATION_ENABLED=0 时：全新邮箱 → 503 `{"detail":"注册暂未开放"}`；不建用户、不发令牌 |
| S10 | 注册页面表现 | 未执行 | | | | 浏览器：无「新規登録」tab；提交显示「注册暂未开放」；输入框保留 |
| S11 | 未验证账号不能登录 | 未执行 | | | | |
| S12 | 配额初值 | 未执行 | | | | |
| S13 | 页面显示访客配额 | 未执行 | | | | 浏览器 |
| S14 | 训读真调用＋扣减 | 未执行 | | | | 看 `modern` 是否占位 |
| S15 | 额度用尽 429 | 未执行 | | | | 会用光当日访客额度 |
| S16 | 429 时输入保留 | 未执行 | | | | 浏览器，排在 S15 之后 |
| S17 | UTC 跨日归零 | 未执行 | | | | 需跨日 |
| S18 | OCR 单图上传 | 未执行 | | | | |
| S19 | OCR 不扣额度 | 未执行 | | | | |
| S20 | OCR 频率限制 | 未执行 | | | | |
| S21 | EPUB 客户端文本导出 | 未执行 | | | | |
| S22 | EPUB 已落库结果导出 | 未执行 | | | | 先做 S14 |
| S23 | EPUB 可打开（目视） | 未执行 | | | | 可选 |
| S24 | 整本导入：提交 | 未执行 | | | | 排在 S15 之前 |
| S25 | 整本导入：轮询 | 未执行 | | | | |
| S26 | 整本导入：结果 | 未执行 | | | | |
| S27 | 整本导入：页面流程 | 未执行 | | | | 浏览器 |
| S28 | 整本导入：扣额度 | 未执行 | | | | |
| S29 | 不同 IP 访客互不可见 | 未执行 | | | | 设备 B |
| S30 | 会员与访客／会员互不可见 | 未执行 | | | | 需会员账号 |
| S31 | 跨主体导出 EPUB 被拒 | 未执行 | | | | 设备 B |
| S32 | 跨主体查导入作业被拒 | 未执行 | | | | 设备 B |
| S33 | 不同网络身份不同 | 未执行 | | | | 设备 B |
| S34 | 伪造 X-Forwarded-For 无效 | 未执行 | | | | |
| S35 | 后端端口不对外 | 未执行 | | | | |
| S36 | 重启后的状态 | 未执行 | | | | |
| S37 | 首页与静态资源 | 未执行 | | | | |

（编号里没有 S04：预留位，未使用。）
