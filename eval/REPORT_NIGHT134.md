# REPORT_NIGHT134 — Night 134：合并夜（N132 U+7232 follow-up ＋ N133 README 余項）

执行者：ZCode。工作分支 `master`；以 `master` HEAD `b449df5`（N131 wrap-up）为合并基点。两条功能分支 `night132-u7232-followup`（tip `a42bce3`）与 `night133-readme-remainder`（tip `639d641`）依次 `--no-ff` 合入 `master`。本夜不推送远程。未跟踪 `eval/` 资料保留，不清理、不纳入本次提交。

## 0. 结论

1. **两次 --no-ff 合并完成**：
   - 第一次：`night132-u7232-followup`（tip `a42bce3`）→ `master`，合并提交 `bc3e955`。
   - 第二次：`night133-readme-remainder`（tip `639d641`）→ `master`，合并提交 `163a723`。

2. **合后回归全绿**：
   - pytest `591 passed = 591 collected`（22.9s）。
   - golden_4000：avgDist 13.453 ／ exact 24/4000 ／ sum 53813，diff 0 vs night122。
   - golden_8165：avgDist 13.453 ／ exact 30/8165 ／ sum 109843，diff 0 vs night122。
   - verify_readme_facts 28/28 exit 0。
   - 词库 2068（core 498 + extra2 1570）。

3. **最终验收 PASS**：2026-12-02 11:19，七门全绿，`fail=0 skip=0`，36.8s。验收产物为 `eval/accept_night_134.json`。

4. **rev-list ahead**：收尾提交完成后的 `git rev-list --count master ^origin/master` = **15**。

5. **远程状态**：未推送远程。

---

## 1. 合并拓扑与提交

| 步骤 | 提交 Hash | 摘要 | 备注 |
|---|---|---|---|
| 合并 1 | `bc3e955` | Merge Night 132 U+7232 follow-up | `--no-ff` 合入 `night132-u7232-followup`（tip `a42bce3`） |
| 合并 2 | `163a723` | Merge Night 133 README remainder | `--no-ff` 合入 `night133-readme-remainder`（tip `639d641`） |
| 开工心跳 | `1409a99` | N134 merge night: opening heartbeat + night134_hb.py tool | 心跳工具创建＋SHIFT_LOG 开工行 |
| 登记＋验证心跳 | `fb2fcdb` | N134: register merge night acceptance and verification heartbeat | NIGHT_ARTIFACTS[134] 登记＋SHIFT_LOG 验证行 |
| 心跳工具修正＋试跑 | `409a39f` | N134: correct heartbeat tool lineage and record trial acceptance | night134_hb.py docstring 修正（N132→N133 clone 源）＋ACCEPT_LOG 试跑 FAIL 行 |
| 收尾 | (本提交) | REPORT_NIGHT134.md＋ACCEPT_LOG 终跑 PASS 行＋收工心跳 | `accept_night.py 134` PASS (36.8s) |

---

## 2. 验收门检查记录

终跑记录 `eval/accept_night_134.json` / `ACCEPT_LOG.md`：

| 门 | 结果 | 记录摘要 |
|---|---|---|
| repo_clean | PASS | 已跟踪文件无改动；历史未跟踪 `eval/` 保留 |
| pytest | PASS | 591 passed = 591 collected（21.1s，收集 5.1s） |
| eval_integrity | PASS | 归档完整、ID 唯一、expected 未改；检查 night122 4000 条归档 |
| rule_regression | PASS | 规则护栏、正字化幂等及 21 条合并词表检查通过 |
| engine_smoke | PASS | health、经典句、合并、正字化、假名分流与空输入符合约定 |
| perf_envelope | PASS | 短句中位 9ms（包络 3000ms） |
| order_rate | PASS（测量项） | off 481/488 = 98.57%；on 503/510 = 98.63%；退化页 0 |

终跑时间 `2026-12-02T11:19:46`，总耗时 36.8s，`fail=0 skip=0`。
试跑（`2026-12-02T11:18:38`，34.4s，`fail=1 skip=0`）因 `night134_hb.py` docstring 修正（N132→N133 clone 源）尚未提交导致 `repo_clean` FAIL，属设计行为；ACCEPT_LOG 保留试跑 FAIL 行与终跑 PASS 行。

---

## 3. SHIFT_LOG 字节账

- 本夜使用 `tools/night134_hb.py` 追加心跳行，继承 LF 换行与 HEAD blob 原始字节不变性。
- 心跳消息遵循 U+7232 禁令（不包含 U+7232 UTF-8 实字形 `0xE7 0x88 0xB2`），全部使用 ASCII 或中文说明。
- 最终 `SHIFT_LOG.md` 包含 Night 134 开工心跳、验证通过心跳及收工心跳。

---

## 4. 收尾总结

- 工作分支：`master`（合并夜直接在 master 上操作）。
- 两次 `--no-ff` 合并保留分支拓扑；合并后 master ahead origin/master 14 commits。
- 远程 `origin` 未 push。
