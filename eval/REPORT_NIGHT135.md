# REPORT_NIGHT135 — Night 135：README ルールチェーン行展開夜

执行者：ZCode。工作分支 `night135-rule-chain-expand`；以 `master` HEAD `8e0069d`（N134 wrap-up）为基点。本夜不推送远程。未跟踪 `eval/` 资料保留，不清理、不纳入本次提交。

## 0. 结论

1. **README ルールチェーン行展開完成**：
   - README.md ルールチェーン行の `変差 0・` と `・N121 §2(e)` の間に、N129/N130/N132 の簡略标记を実質説明に展開：
     - **N129/N130**：2 区 burn（詞庫 1529→2067，収録 538／排除 2036（538／2036），2574 形全判完）
     - **U+7232 代码点转义登记机制**：源文件 `\u7232` 转义、永不写实字形；内存解码为实字供 `find_in_lexicon2` 匹配；response 层不动
     - **N132**：`無\u7232`（讀 ぶい）转义登记（詞庫 2067→2068）・無執哨兵復原・中間文件转义化
   - 指定放置位置严格遵守（`変差 0・` 之后、`・N121 §2(e)` 之前）。

2. **最终验收 PASS**：2026-12-02 12:24，七门全绿，`fail=0 skip=0`，58.7s。验收产物为 `eval/accept_night_135.json`。

3. **回归基线**：
   - pytest `591 passed = 591 collected`。
   - verify_readme_facts 28/28 exit 0。
   - golden_4000：avgDist 13.453 ／ exact 24/4000 ／ sum 53813，diff 0 vs night122。
   - golden_8165：avgDist 13.453 ／ exact 30/8165 ／ sum 109843，diff 0 vs night122。
   - 词库 2068（core 498 + extra2 1570）。
   - README 全文件 real U+7232 UTF-8 字节数 = 0。

4. **远程状态**：未推送远程。

---

## 1. 详细执行过程与提交

| 步骤 | 提交 Hash | 摘要 | 关键验证 |
|---|---|---|---|
| Step ① | `dec5d90` | 开工＋核验心跳、`tools/night135_hb.py` 心跳工具 | pytest 591 / ahead 0 |
| Step ② | `a8ccd93` | README ルールチェーン行 N129/N130/N132 展開＋`verify_readme_facts.py` N107 guard needle 转义适配 | verify 28/28 |
| Step ③ | `4a29536` | `NIGHT_ARTIFACTS[135]` 登記＋ACCEPT_LOG 試跑 FAIL 行 | repo_clean FAIL（設計行為）＋6 門全緑 |
| Step ④ (收尾) | (本提交) | `REPORT_NIGHT135.md`＋ACCEPT_LOG 終跑 PASS 行＋收工心跳 | `accept_night.py 135` PASS (58.7s) |

---

## 2. SHIFT_LOG 字节账

- 本夜使用 `tools/night135_hb.py` 追加心跳行，继承 LF 换行与 HEAD blob 原始字节不变性。
- 心跳消息遵循 U+7232 禁令（不包含 U+7232 UTF-8 实字形 `0xE7 0x88 0xB2`），全部使用 ASCII 或中文说明。
- 最终 `SHIFT_LOG.md` 包含 Night 135 开工心跳、验证通过心跳及收工心跳。

---

## 3. 验收门检查记录

终跑记录 `eval/accept_night_135.json` / `ACCEPT_LOG.md`：

| 门 | 结果 | 记录摘要 |
|---|---|---|
| repo_clean | PASS | 已跟踪文件无改动；历史未跟踪 `eval/` 保留 |
| pytest | PASS | 591 passed = 591 collected（27.7s，收集 16.7s） |
| eval_integrity | PASS | 归档完整、ID 唯一、expected 未改；检查 night122 4000 条归档 |
| rule_regression | PASS | 规则护栏、正字化幂等及 21 条合并词表检查通过 |
| engine_smoke | PASS | health、经典句、合并、正字化、假名分流与空输入符合约定 |
| perf_envelope | PASS | 短句中位 11ms（包络 3000ms） |
| order_rate | PASS（测量项） | off 481/488 = 98.57%；on 503/510 = 98.63%；退化页 0 |

终跑时间 `2026-12-02T12:24:17`，总耗时 58.7s，`fail=0 skip=0`。
试跑（`2026-12-02T12:19:45`，98.9s，`fail=1 skip=0`）因 4 个已跟踪文件尚未提交导致 `repo_clean` FAIL，属设计行为；ACCEPT_LOG 保留试跑 FAIL 行与终跑 PASS 行。

---

## 4. 收尾总结

- 工作分支：`night135-rule-chain-expand`。
- master 分支保持不动；工作分支包含 N135 完整改动与 4 次逻辑提交。
- 远程 `origin` 未 push。
