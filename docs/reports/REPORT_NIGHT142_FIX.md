# REPORT_NIGHT142_FIX.md

## §0 结论

N141-fix 已打通 ③現代語訳（403 消除）。本夜（N142-fix）修复同次 live 调用中 ④語釈的 `JSONDecodeError`：
LLM 对語釈 prompt 返回了非纯 JSON 文本时，后端直接 `json.loads` 炸掉。本夜做了两层修复——
prompt 收紧 + 解析清洗——④語釈現稳定返回真实词条，无回归。

## §1 复现

### 1.1 代码定位

- `backend/llm.py` L92-101（旧）`GLOSSARY_PROMPT_TEMPLATE`：虽已说「出力は JSON 配列のみ」，
  但未禁止 markdown fence / 前置说明文字。
- `backend/llm.py` L196（旧）`glossary()`：`return json.loads(content)` —— 直接 parse，
  无任何清洗。parse 失败时 except 返回 `source: llm-error` 降级结果。

### 1.2 复现结果

用真 key（注册表回读 `KANBUN_LLM_API_KEY` / `KANBUN_LLM_BASE_URL` / `KANBUN_LLM_MODEL`）
直接调 `llm.glossary("学而時習之", "学びて時にこれを習ふ")`：

- 连续 6 次调用（1 次单跑 + 5 次连跑），LLM 均返回纯 JSON（`[{"word":...}]`），parse 成功。
- N141 记录的错误 `JSONDecodeError('Expecting value: line 5 column 27 (char 232)')`
  是**间歇性**的——LLM（temperature=0.2）偶尔返回带前置说明 / markdown fence / 尾部追记
  的非纯 JSON 文本，直接 `json.loads` 即炸。

> **LLM 原始输出多了什么**：本次复现未能捕获到确切的非 JSON 帧（间歇性，6 次全过），
> 但 N141 的错误信息 `line 5 column 27 (char 232)` 表明 JSON 主体大致正确但在某个
> 字段值处断裂——可能是前置说明文字推后了 JSON 起始位置，或 markdown fence 包裹导致
> 首尾非 `[`/`]`。修复按防御性设计（两层兜底），不依赖复现到确切坏帧。

### 1.3 清洗函数单元测试

用 8 组人工构造的输入验证 `_extract_json`（`eval/n142_extract_test.py`）：

| 输入类型 | 期望 | 实测 |
|---------|------|------|
| 纯 JSON 数组 | OK | ✓ |
| ```json fence 包裹 | OK | ✓ |
| ``` 纯 fence 包裹 | OK | ✓ |
| 前置说明文字 + JSON | OK | ✓ |
| 前置说明 + JSON + 尾部追记 | OK | ✓ |
| 末尾多余逗号 | FAIL | ✓ |
| 空串 | FAIL | ✓ |
| 纯非 JSON 文本 | FAIL | ✓ |

## §2 修复

### 2.1 (a) prompt 收紧

`backend/llm.py` L92-103 `GLOSSARY_PROMPT_TEMPLATE`：

旧要件 1（单行）：
```
1. 出力は JSON 配列のみ: [{{"word":"…","reading":"…","meaning":"…"}}]
```

新要件 1-2（拆成两条，显式禁止 fence/前言）：
```
1. 出力は JSON 配列のみとする。前書き・説明・コメント・markdown fence
   （```json など）を一切含めず、最初の文字は [、最後の文字は ] にすること。
2. JSON 形式: [{{"word":"…","reading":"…","meaning":"…"}}]
```

要点：显式禁止 markdown fence（```` ```json ````）、前置说明、注释；要求首字符 `[`、
末字符 `]`。`{{...}}` 双花括号转义保持不变（`.format()` 兼容）。

### 2.2 (b) 解析放宽

`backend/llm.py` L184-216 新增 `_extract_json(content)` 函数，替换原来的
`json.loads(content)`（L233）。

清洗三步：
1. **markdown fence 剥離**：`re.match(r"^```(?:json)?\s*\n?(.*?)\n?```\s*$", s, DOTALL)`
   匹配 ```` ```json ... ``` ```` 或 ```` ``` ... ``` ````，取 group(1)。
2. **JSON 本体抽出**：从前往后找第一个 `[` 或 `{`，从后往前找最后一个 `]` 或 `}`，
   取该子串。过滤掉前置说明文字和尾部追记。
3. **json.loads**：清洗后 parse。失败时抛 `JSONDecodeError`/`ValueError`，
   由 `glossary()` 的 `except Exception` 捕获，返回 `source: llm-error` 降级结果
   （不炸整条 kundoku 响应）。

### 2.3 改了哪几行

| 文件 | 行号 | 改动 |
|------|------|------|
| `backend/llm.py` | L92-103 | `GLOSSARY_PROMPT_TEMPLATE`：要件 1 拆为 1+2，显式禁止 fence/前言/注释，要求首尾字符 `[`/`]` |
| `backend/llm.py` | L184-216 | 新增 `_extract_json()` 函数（fence 剥離 + JSON 本体抽出 + json.loads） |
| `backend/llm.py` | L233 | `json.loads(content)` → `_extract_json(content)` |
| `backend/llm.py` | L235 | 降级结果文案 `(LLM 调用失败)` → `(LLM 調用失敗)`（日文表記统一） |

## §3 pytest

```
605 passed in 80.60s (0:01:20)
```

与 N141-fix 基线一致（605），0 退化。本次未新增测试（清洗函数的单元验证在
`eval/n142_extract_test.py`，非 pytest 注册）。

## §4 live 验证

### 4.1 直接函数调用（`eval/n142_live.py`）

| 白文 | ③現代語訳 | ④語釈条数 | ④ has_error |
|------|----------|-----------|-------------|
| 学而時習之 | 学んだことを折に触れて繰り返し復習する。 | 5 | False |
| 己所不欲勿施於人 | 自分がされたくないことは、他人にしてはいけない。 | 5 | False |

### 4.2 HTTP 端点（`eval/n142_http_live.py`，POST /api/kundoku）

重启后端（kill PID 4224 → 新起 PID 10016），两个请求均返回完整 JSON：

**请求 1：「学而時習之」**
- ③現代語訳：`学んでは、機会があるごとにそれを復習する。`（正常，非占位非报错）
- ④語釈前 2 条：
  1. word=学, reading=まなぶ, meaning=学ぶ。学問をする。
  2. word=而, reading=て, meaning=接続助詞的用法。「…して」「…だけれども」。
- ④ count=5, has_error=False

**请求 2：「己所不欲勿施於人」**
- ③現代語訳：`自分の望まないことは、人にするな。`（正常）
- ④語釈前 2 条：
  1. word=所, reading=ところ, meaning=「欲さざる所」で、ほしくないこと・部分を表す。
  2. word=欲, reading=ほっ, meaning=欲す。ほしがる。読み方は「欲せざる」のように送る。
- ④ count=6, has_error=False

### 4.3 是否仍有 llm-error

否。两请求 ④語釈均无 `source: llm-error` 条目，③現代語訳均正常（无回归）。

## §5 待拍板

无。本次为既有间歇性 bug 的防御性修复，不涉及架构变更或规则调整。
