# REPORT_NIGHT136 — Night 136：N135 合并夜报告

执行者：ZCode（Switchyard GLM-5.3 路由）。
本夜为合并夜（N120/N123/N125/N128/N131/N134 先例）：将 `night135-rule-chain-expand`（tip `3d71b70`）以 `--no-ff` 合入 `master`。
主仓 `D:\kanbun-kakikudashi`；未推送远程（等待用户手推）。

---

## 0. 结论

1. **--no-ff 合并完成**：
   - 分支 `night135-rule-chain-expand`（tip `3d71b70`）已通过 `--no-ff` 合入 `master`（起点 HEAD `8e0069d`）。
   - README.md ルールチェーン行 N129/N130/N132 展開完全合入 master。

2. **遗留项重验全 PASS**：
   - README U+7232 UTF-8 实字形字节数重验：动态 `"\u7232".encode("utf-8")` 得到 `0xE7 0x88 0xB2`，全文件实字形字节数为 **0**（N135 报告误写的 `E6 9D B2` 实际为 U+6772 `枠`，已重验正名）。
   - `tools/verify_readme_facts.py` 针型断言修改经审查为严格适配 README 规则链展开，无放宽断言行为。

3. **最终验收 PASS**：`accept_night 136` PASS（七门全绿，`fail=0 skip=0`）。验收产物为 `eval/accept_night_136.json`。

4. **回归基线**：
   - pytest `591 passed = 591 collected`。
   - verify_readme_facts `28/28 exit 0`。
   - 词库 `2068`（core 498 + extra2 1570）。
   - golden_4000：avgDist 13.453 ／ exact 24/4000 ／ sum 53813，diff 0 vs night122。
   - golden_8165：avgDist 13.453 ／ exact 30/8165 ／ sum 109843，diff 0 vs night122。

5. **远程状态**：未推送远程 `origin`。

---

## 1. 详细开工与重验过程

### 1.1 开工核验
- **master 分支**：HEAD `8e0069d`（N134 wrap-up），`pytest tests -q` 591 passed，词库 2068，`origin/master` 为 `b449df5`（ahead=15）。
- **night135 分支**：HEAD `3d71b70`（N135 wrap-up），`pytest tests -q` 591 passed，词库 2068，`git log` 包含 N135 全部 4 次提交（`dec5d90`, `a8ccd93`, `4a29536`, `3d71b70`）。

### 1.2 N135 遗留重验
- **(a) README 字节重验**：
  - 以 Python `"\u7232".encode("utf-8")` 动态导出，确认为 `b'\xe7\x88\xb2'`（0xE7 0x88 0xB2）。
  - `README.md` 实字形字节计数为 **0**。N135 报告书写的 `E6 9D B2` 为笔误（该字节为 U+6772 `枠`）。
- **(b) verify 工具改动审查**：
  - 审查 `git diff master...night135-rule-chain-expand -- tools/verify_readme_facts.py`。
  - 断言修改为将旧的 `N129/N130/N132 尾接` 针型更新为展开后的 `2 区 burn`、`U+7232 代码点转义登记机制`、`中間文件转义化` 等细化针型。断言严格跟随 README 内容更新，毫无放宽。
- **README 展开行 Grep 校验**：
  - 包含项：`2 区 burn`、`1529→2067`、`538／2036`、`U+7232 代码点转义登记机制`、`無\u7232`、`無執`、`中間文件转义化` 全部匹配。
  - 排除项：`N129/N130/N132 尾接` 确认不存在。

---

## 2. SHIFT_LOG 与 ACCEPT_LOG 顺序账

### 2.1 SHIFT_LOG 顺序
- 以 `8e0069d:SHIFT_LOG.md` HEAD blob 为基准，保持 LF 二进制追加。
- 合并时处理 `SHIFT_LOG.md` 冲突，确保时间戳与逻辑顺序为：
  1. Night 134 终心跳
  2. Night 135 起工、核验与收工心跳（11:33, 12:07, 12:31）
  3. Night 136 开工心跳（12:45）
  4. Night 136 收工心跳

### 2.2 ACCEPT_LOG 顺序
- Night 135 试跑 FAIL (12:19:45) → Night 135 终跑 PASS (12:24:17)
- Night 136 试跑 FAIL (13:16:45, 54.7s) → Night 136 终跑 PASS

---

## 3. 验收门检查记录

终跑记录 `eval/accept_night_136.json` / `ACCEPT_LOG.md`：

| 门 | 结果 | 记录摘要 |
|---|---|---|
| repo_clean | PASS | 已跟踪文件无改动；未跟踪 eval 文件不影响 |
| pytest | PASS | 591 passed = 591 collected |
| eval_integrity | PASS | 检查 1 个归档（`night122_results_4000.json`），id 唯一、expected 未改 |
| rule_regression | PASS | 护栏、正字化幂等及 21 条合并词表检查通过 |
| engine_smoke | PASS | 健康检查、经典句、假名分流与空输入符合约定 |
| perf_envelope | PASS | 短句中位 12ms（包络 3000ms） |
| order_rate | PASS（测量项） | off 481/488 = 98.57%；on 503/510 = 98.63%；退化页 0 |

---

## 4. 坑位与经验

1. **SHIFT_LOG 合并冲突**：
   - 由于 master 和分支各自追加了心跳行，`git merge` 时 `SHIFT_LOG.md` 发生冲突。手动按 N131 先例解决，严格维持 N134 -> N135 -> N136 的时间顺序。
2. **REPORT 文件存放路径**：
   - REPORT_NIGHT136.md 存放于仓库根目录，谨防误存入 `eval/`。
3. **U+7232 字节表示**：
   - 严禁手写 UTF-8 字节十六进制，必须由 Python `"\u7232".encode("utf-8")` 动态获得 `E7 88 B2`，避免 N135 报告误将 `E6 9D B2` 当作 U+7232 的错误重演。
