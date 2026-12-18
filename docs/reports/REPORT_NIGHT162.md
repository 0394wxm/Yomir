# Night 162: 配额与资源授权（UTC 日配额原子扣费＋owner 隔离）执行报告

## 1. 锚点与工作区状态
- **起点锚**：`2a2890e`（N161：数据层与认证基础），本次核对时 `HEAD` 仍为该提交；`origin/master..HEAD` 为 0。
- **提交状态**：N162 改动尚未提交；不推远程。
- **工作区边界**：保留原有工作区内容，包括 `eval/import_pid_9973821/book.md`、`eval/night130_mech_verify.txt`、`tests/test_export_epub.py` 等既有改动；不触碰词库、rules、golden 或 eval 归档。`eval/accept_night_162.json` 是验收门产物；未登记 `NIGHT_ARTIFACTS`，未写自夜 ROADMAP 行。

---

## 2. 配额与主体隔离实现
- **主体/IP 解析**（`backend/auth.py`）：登录用户按账号主体计费；访客以 IP HMAC-SHA256 标识，IPv6 归一为 `/64`。仅当 peer IP 命中 `KANBUN_TRUSTED_PROXIES` 配置时读取转发头。有效字符先做 NFC 规范化，再剔除 Unicode 空白。
- **数据库与原子配额**（`backend/db.py`）：增加 `quota_usage`、`quota_events` 及 requests 主体字段/索引；配额预占、结算、释放在短事务中处理，包含过期 lease 回收与幂等状态转换。历史及按 ID 查询增加主体过滤；保存续接记录时校验前序记录归属。
- **API 与资源授权**（`backend/main.py`）：`/api/kundoku` 在引擎运行前预占字符额度，成功后结算，引擎异常释放；提供 `/api/quota`；history 和 EPUB 导出按主体过滤。OCR Batch 与 Book Import 内存任务记录 owner，查询/取消进行 owner 检查，非本人返回 404。OCR 上传实现单文件 20MB、批次最多 20 张限制；整本导入逐页处理配额，额度不足以 `quota_exceeded` 结束。

---

## 3. 新增测试覆盖与限制
`tests/test_night162_quota.py` 共 **18 个测试函数**（follow-up 追加 3 个，见第 7 节），实际覆盖：有效字符统计与空白输入、IPv4/IPv6 及受信代理 IP 处理、访客 HMAC 主体、reserve/commit/release 生命周期与幂等、过期 lease 回收、并发预占不超限、超额请求的 429 结构、UTC period 起点格式、引擎异常释放预占、OCR job owner 访问控制、History/EPUB 主体隔离、跨主体 `prev_request_id` 拒绝、OCR 批次张数和单文件大小限制、恰好达到配额上限仍通过、UTC 午夜跨周期额度归零、整本导入逐页扣费与 `quota_exceeded` 终止。

**计划项与实测的差异（不得视为已验证）：**
- follow-up 已补测“恰好达到配额上限仍通过”（已用 4995、请求 5 通过、请求 6 拒绝 429）。
- follow-up 已补测 UTC 午夜跨日新周期额度归零（构造上一周期用量行后新周期从零开始）。
- follow-up 已补测整本导入逐页扣费/`quota_exceeded` 的 API 流程（3 页×2500 字、仅 2 页入额度、done=2、已用页保留、结算 committed=5000）。
- 仍未实测：完整 OCR IP 频率限制及 async OCR 上传边界（仅测了批次张数与单文件大小限制）。

---

## 4. 测试与验收门
- **全量 pytest**：`650 passed`（N162 follow-up 追加 3 个测试：恰好到上限通过、UTC 午夜跨期额度归零、整本导入 quota_exceeded 流程）。前次运行记录为 54.64s；最终验收门复跑为 **650/650 passed，37.9s**（pytest 收集 8.1s）。
- **README 事实核验**：`python tools/verify_readme_facts.py`，**28/28 对上 PASS**；README 测试计数已同步至 650。
- **验收门**：`python tools/accept_night.py 162`，最终结果 **FAIL**，记录于 `eval/accept_night_162.json`（`2026-12-10T01:08:04`，58.9s，7 项检查，1 fail、1 skip）：
  - `repo_clean`: **FAIL**，有 8 个已跟踪文件未提交；其中包含既有工作区改动和本夜 README/SHIFT_LOG 改动。该快照另列出大量既有未跟踪杂项及本夜报告，不把它们冒充为验收门失败原因。
  - `pytest`: **PASS**，650/650，37.9s（收集 8.1s）。
  - `eval_integrity`: **SKIP**，本夜没有登记评测归档，只检查通用 golden。
  - `rule_regression`: **PASS**。
  - `engine_smoke`: **PASS**。
  - `perf_envelope`: **PASS**，短句中位 0ms（包络 3000ms）。
  - `order_rate`: **PASS**（该项只测量、不判死刑）：off 右先率 481/488=98.57%、严格层 296/296=100%；on 右先率 503/510=98.63%、严格层 293/293=100%；退化页均为 0。阈值仍待用户拍板。

---

## 5. 修改文件清单
1. `backend/auth.py`：访客主体/IP 解析、有效字符统计及相关辅助函数。
2. `backend/db.py`：配额数据表迁移、原子 reserve/commit/release、请求记录主体字段及归属过滤。
3. `backend/main.py`：训读配额接线、配额状态 API、History/EPUB owner 隔离、OCR/整本导入任务 owner 与上传限制。
4. `tests/test_night162_quota.py`：18 个配额与资源授权测试函数（含 follow-up 追加的三项）。
5. `tests/test_export_epub.py`：增加/调整 EPUB owner 相关测试（该文件起初已有工作区修改，未将其既有内容归入 N162；按路径核对保留）。
6. `README.md`：pytest 计数同步为 647。
7. `ACCEPT_LOG.md`：验收门追加 Night 161/162 结果。
8. `eval/accept_night_162.json`：Night 162 验收门机器可读结果。
9. `REPORT_NIGHT162.md`：本报告。
10. `SHIFT_LOG.md`：追加 Night 162 结项心跳。

---

## 6. 收尾
- 报告明确区分实际通过的测试与未覆盖的计划项；不把设计描述当成实测结论。
- 不提交、不推送、不改既有无关工作区文件；本夜结束时保留未提交状态，供用户后续审阅与拍板。

---

## 7. follow-up 补测（2026-12-10）：补齐三项配额测试再提交

按用户 follow-up 任务书，`tests/test_night162_quota.py` 追加三个测试（仅加测试，未改任何配额逻辑；若测试暴露逻辑缺陷将先报告再改）：

1. **恰好达到配额上限仍通过**（第 12 节）：`reserve_quota`/`commit_quota` 生命周期下，已用 4995、请求 5 字通过；请求 6 字（合计 5001 > 5000）被拒并返回 429 结构。
2. **UTC 午夜跨周期额度归零**（第 13 节）：构造上一周期（period_start 早于当日 UTC 零点）的用量行后，新周期起点按 UTC 零点重算，`get_quota_status` 与新预占从零开始，不继承上一周期用量。
3. **整本导入逐页扣费 / `quota_exceeded` 流程**（第 14 节）：mock OCR/训读/整本导入管线，3 页 × 2500 字、访客上限 5000；第 1、2 页结算合计 5000，第 3 页预占被拒，任务以 `quota_exceeded` 结束；验证 done=2、已用页保留、结算 committed=5000。

**验证结果：**
- 三项测试单独离线运行：`3 passed, 15 deselected`（pytest 11.97s）。
- 全量 pytest：**650 passed**（37.89s；验收门复跑 650/650，37.9s，收集 8.1s）。
- `verify_readme_facts.py`：**28/28 PASS**（README 计数同步 650）。
- `accept_night.py 162`：**FAIL**，唯一 fail 为 `repo_clean`（提交前设计行为）；`eval_integrity` SKIP（未登记评测归档）；其余 5 门 PASS（记录 `2026-12-10T01:08:04`，58.9s）。
- `tests/test_export_epub.py` diff 核对：相对 HEAD 的全部改动均为 N162 owner 隔离内容，无其他遗留改动混入，按路径纳入本次提交。
- 配额逻辑（`backend/auth.py`/`db.py`/`main.py`）本次未改动；未触碰词库、rules、golden、eval 既有工作区改动；未登记 NIGHT_ARTIFACTS、未写自夜 ROADMAP 行；AutoClaw 积分未动。
- 提交：N162 全部改动提交至 master，**不推送**（推送由用户手动执行）。
