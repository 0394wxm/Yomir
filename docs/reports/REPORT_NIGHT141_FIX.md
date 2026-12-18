# REPORT_NIGHT141_FIX.md — Night 141-fix: LLM 请求加 User-Agent

## §0 结论

后端 `backend/llm.py` 的 `_chat_request()` 在构建 `urllib.request.Request` 时缺少 `User-Agent` header，默认发出 `Python-urllib/3.12`，被 Cloudflare 网关拦截返回 HTTP 403。本次修复在 headers 字典中增加一项固定 User-Agent，主路由与 Fallback 两路共用此 helper，一处改动覆盖两路。

- **改动范围**：仅 `backend/llm.py`，1 行新增。不改 URL、Authorization、body、超时、fallback 逻辑。
- **pytest**：605 passed（与 N140 基线一致，0 退化）。
- **live 验证**：POST `/api/kundoku`（白文「学而時習之」），③現代語訳返回真实译文「学んで、時々それを復習する」（13 字，非占位、非报错），**403 已消除**。
- **glossary**：同次请求 glossary 返回 `llm-error`（JSONDecodeError），根因是 LLM 返回非纯 JSON 格式（既有问题，与 User-Agent / 403 无关），不在本次修复范围，未改。

---

## §1 改动明细

**文件**：`backend/llm.py`
**函数**：`_chat_request()`（第 108–130 行，主路由与 Fallback 共用的底层 HTTP POST 封装）

### 改动前（第 119–127 行）

```python
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,
        },
        method="POST",
    )
```

### 改动后（第 119–128 行）

```python
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Yomir/1.0",
        },
        method="POST",
    )
```

**diff**：

```diff
@@ -122,6 +122,7 @@ def _chat_request(base_url: str, model: str, api_key: str, messages: list, timeo
         headers={
             "Content-Type": "application/json",
             "Authorization": "Bearer " + api_key,
+            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Yomir/1.0",
         },
         method="POST",
     )
```

---

## §2 验证

### §2.1 pytest

```
D:\Python312\python.exe -m pytest -q
605 passed in 62.65s (0:01:02)
```

与 N140 基线 605 一致，0 退化。

### §2.2 live 验证（真 key）

- **环境变量**：从用户注册表读入 `KANBUN_LLM_API_KEY` / `KANBUN_LLM_BASE_URL` / `KANBUN_LLM_MODEL`（值未写入本报告）。
- **后端**：杀掉旧 N140 后端进程（PID 11032，无 UA 修复）后，用修复后的代码重启（PID 6044 → 最终进程）。
- **请求**：`POST http://127.0.0.1:8000/api/kundoku`，body `{"text":"学而時習之"}`。
- **结果**：
  - `modern`（③現代語訳）：`学んで、時々それを復習する`（前 30 字即此 13 字全文）
  - `IS_PLACEHOLDER`: False（非占位）
  - `IS_ERROR`: False（非报错）
  - **是否仍有 403**：**否**。主路由 Switchyard 调用成功，返回真实译文。
  - `request_id`: 3090
- **glossary**：返回 `source: llm-error`，error 为 `JSONDecodeError('Expecting value: line 5 column 27 (char 232)')`。根因是 LLM 对語釈 prompt 返回了非纯 JSON 文本（如包含前置说明文字），属既有问题，与本次 UA 修复无关，未改。

### §2.3 403 根因确认

修复前用 PowerShell `Invoke-RestMethod`（UA=`Mozilla/5.0 ...`）直连网关 → 200；curl 默认 UA → 200；Python urllib 默认 UA `Python-urllib/3.12` → 403。后端 `_chat_request` 用 `urllib.request`，默认发 Python-urllib UA，被 Cloudflare 挡掉。加固定 UA 后 403 消除。

---

## §3 提交

- **分支**：`night140-switchyard-wiring`（未切分支、未合 master、未推远程）。
- **commit**：1 个，message 以 `N141-fix` 开头。
- **改动文件**：`backend/llm.py`（仅此一文件）。

---

## §4 备注

- User-Agent 字符串严格使用任务书指定值：`Mozilla/5.0 (Windows NT 10.0; Win64; x64) Yomir/1.0`，未用其它 UA。
- token 值未写入本报告或代码。
- glossary 的 JSON 解析失败是既有问题（LLM 語釈输出格式不稳定），留待后续 night 处理，本次不碰。
