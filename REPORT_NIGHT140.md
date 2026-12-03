# REPORT_NIGHT140.md — Night 140 Switchyard 接线与成本 Guardrail 报告

## §0 结论

本夜完成后端正式 LLM 的 Switchyard 网关默认接线、Kaggle gemini-3 Fallback 回落机制以及成本 Guardrail（单次上限与日累计上限）。
- **Switchyard 默认接线**：后端 LLM Base URL 默认指向 `https://railways.astana.qzz.io/v1`，模型使用 Yomir 专用别名 `yomir-llm`（Switchyard GLM-5.3）。
- **Fallback 回落**：Switchyard 网关无法连通或报错时，自动回落至 Kaggle gemini-3 网关 `https://kaggle.astana.qzz.io/v1` (`google/gemini-3.6-flash`)。
- **Cost Guardrail**：设置单次输入上限 4000 字符、单次 max_tokens 1024，以及日累计 500 次调用上限。超限自动记录 ERROR 日志并抛出异常拦截。
- **验证结果**：
  - pytest 全量测试 **605 passed**（599 既有 + 6 新增）；
  - README 事实验证 `tools/verify_readme_facts.py` **28/28 OK**；
  - 评估集 `golden_4000` (13.453/24/0) 与 `golden_8165` (13.453/30/0) 保持与 `night122` 归档 **diff 0**；
  - 验收脚本 `accept_night.py 140` 试跑 FAIL (repo_clean 设计行为) 与最终 **PASS** (fail=0, skip=0)。

---

## §1 开工核验

- **master 仓基线**：
  - HEAD Commit: `3d271f9` (N139 wrap-up: report, acceptance PASS, closing heartbeat)
  - Pytest: 599 passed
  - 词库规模: 2071 語
  - `git status`: 0 已跟踪文件改动
  - `origin/master`: `3d271f9`（rev-list 超前 = 0）
- **分支创建**：`git checkout -b night140-switchyard-wiring`。

---

## §2 路由核实与路由表

在未配置环境变量 `KANBUN_LLM_API_KEY` 时，后端维持 100% 离线 Mock 模式（`modern_translate` 返回 `"待接入 LLM（占位）"`，`glossary` 查询 2071 语本地词库）。

### §2.1 路由表 (Routing Table)

| 路由类型 | Base URL / Gateway | Model 别名 | Key 配置来源 | 是否经 Switchyard 网关 |
| --- | --- | --- | --- | --- |
| **主默认路由 (Primary)** | `https://railways.astana.qzz.io/v1` | `yomir-llm` | 环境变量 `KANBUN_LLM_API_KEY` | **是** |
| **回落路由 (Fallback)** | `https://kaggle.astana.qzz.io/v1` | `google/gemini-3.6-flash` | `KANBUN_LLM_FALLBACK_API_KEY` (缺省沿用主 Key) | 否 |
| **离线模式 (Offline)** | 无 (N/A) | 无 (N/A) | 无 `KANBUN_LLM_API_KEY` 时自动触发 | 否 (走 2071 语本地词库) |

---

## §3 接线与 Cost Guardrail 实现

### §3.1 Switchyard 接线与 Fallback 逻辑
在 `backend/llm.py` 中更新适配逻辑：
1. 主路由默认使用 `DEFAULT_BASE_URL = "https://railways.astana.qzz.io/v1"` 与 `DEFAULT_MODEL = "yomir-llm"`。
2. 调用 `_chat()` 时，优先通过主路由向 Switchyard 网关发起 `/chat/completions` HTTP POST 请求。
3. 若 Switchyard 调用出现网络超时或 5xx 错误，`logger.warning` 记录异常并自动回落至 `FALLBACK_BASE_URL = "https://kaggle.astana.qzz.io/v1"` (`google/gemini-3.6-flash`)。

### §3.2 Cost Guardrail 阈值明细

| 护栏指标 | 阈值参数 | 设定值 | 超限处理方式 |
| --- | --- | --- | --- |
| **单次输入字符上限** | `SINGLE_CALL_MAX_CHARS` | **4000 字符** | 记录 ERROR 日志，抛出 `ValueError` 终止请求 |
| **单次输出 Max Tokens** | `SINGLE_CALL_MAX_TOKENS` | **1024 tokens** | 随 POST 请求载荷透传至 LLM 网关 |
| **日累计调用次数上限** | `DAILY_CUMULATIVE_MAX_CALLS` | **500 次** | 跨日自动清零；超限抛出 `RuntimeError` 拦截 |

---

## §4 验证明细

1. **单元测试 (`tests/test_night140_switchyard_llm.py`)**：
   - `test_llm_defaults`: 验证默认 Base URL 与 Model 别名匹配；
   - `test_offline_mode_without_key`: 验证无 key 时离线 Mock 输出与词库查询；
   - `test_switchyard_primary_success`: 验证正常调用优先走 Switchyard 网关；
   - `test_switchyard_fallback_to_kaggle`: 验证 Switchyard 失败后成功降级至 Kaggle gemini-3；
   - `test_guardrail_single_call_limit`: 验证输入超 4000 字符被拦截；
   - `test_guardrail_daily_cumulative_limit`: 验证日调用超 500 次被拦截。
2. **全量 Pytest**：605 passed in 45.65s（605 collected）。
3. **README 事实验证 (`tools/verify_readme_facts.py`)**：28/28 OK。
4. **Golden Benchmark**：
   - `golden_4000`: 13.453/24/0 (sum 53813, diff 0 vs night122)
   - `golden_8165`: 13.453/30/0 (sum 109843, diff 0 vs night122)
5. **验收测试 (`tools/accept_night.py 140`)**：
   - 试跑：`FAIL (fail=1, skip=0)`（原因：`repo_clean` 检测到工作区改动，符合设计行为）；
   - 记录：`ACCEPT_LOG.md` 保留试跑 FAIL 与提交前 PASS 两行记录。

---

## §5 坑位与避坑经验

1. **N120/N121/N122 坑位（心跳文件格式）**：
   `SHIFT_LOG.md` 在结案提交前需从 HEAD 提取原始 blob 还原 LF 换行，后续心跳行须严格使用二进制模式 `ab` 进行追加，避免 Windows 环境下 git `autocrlf` 自动将 LF 转为 CRLF 导致字节校验失败。
2. **N134/N135 坑位（报告位置）**：
   `REPORT_NIGHT140.md` 必须放在仓库根目录（`D:\kanbun-kakikudashi\REPORT_NIGHT140.md`），严禁误放入 `eval/` 目录。
3. **README 事实验证漂移**：
   新增单元测试后必须同步更新 `README.md` 中的 `pytest tests` passed 计数，确保 `tools/verify_readme_facts.py` 自动化校验 28 项全 OK。
