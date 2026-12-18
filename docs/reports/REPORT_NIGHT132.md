# REPORT_NIGHT132 — Night 132：U+7232 遗留收尾与無爲注册夜

执行者：ZCode。工作分支 `night132-u7232-followup`；以 `master` HEAD `b449df5`（N131 wrap-up）为基点。全六步完成。本夜不推送远程。未跟踪 `eval/` 资料保留，不清理、不纳入本次提交。

## 0. 结论

1. **六步工作全部完成**：
   - Step ①：开工核验全绿，分支 `night132-u7232-followup` 切出，心跳工具 `tools/night132_hb.py` 创建并追加开工心跳（`8246fae`）。
   - Step ②：無爲（rank 2090・`無\u7232`）注册完备，词库由 2067 增加至 2068（`extra2` 1570 条），`backend/glossary_lexicon_extra2.py` 无 real U+7232 UTF-8 字节，`find_in_lexicon2` 命中正常（`8986d73`）。
   - Step ③：無執（rank 2089）哨兵复原完备，`eval/night129_decisions_2050.json` 中 `□` 哨兵复原为 `\u7232` 6 ASCII 字符转义，测试套件同步更新断言（`bb3ee4f`）。
   - Step ④：中间文件转义化完备，`tools/night129_weblio.py` / `compact.py` / `digest.py` 输出落地增加 `.replace(U7232, U7232_ESC)` 转义处理，`tests/test_night130_u7232_escape.py` 增加工具源码与转义规则断言，pytest 591 passed（`964e17d`）。
   - Step ⑤：`README.md` 更新完备，测试数更新至 `591 passed`，词库更新至 `2068 語`，`verify_readme_facts.py` 28/28 比对全绿（`ed27384`）。
   - Step ⑥：登记与验收完备，`NIGHT_ARTIFACTS[132]` 登记提交（`0cc0db3`），`accept_night.py 132` 终跑 PASS `fail=0 skip=0` (51.9s)，ACCEPT_LOG 保留试跑 FAIL 行与终跑 PASS 行。

2. **最终验收 PASS**：2026-12-02 00:03，七门全绿，`fail=0 skip=0`，51.9s；pytest `591 passed = 591 collected`。验收产物为 `eval/accept_night_132.json`。

3. **回归基线**：词库 2068；verify 28/28；golden_4000 与 golden_8165 对 night122 基线逐行 byte-identical、diff 0。

4. **远程状态**：未推送远程。

---

## 1. 详细执行过程与提交

| 步骤 | 提交 Hash | 摘要 | 关键验证 |
|---|---|---|---|
| Step ① | `8246fae` | 开工心跳与分支 `night132-u7232-followup` 切出 | pytest 589 passed / ahead 0 |
| Step ② | `8986d73` | 無爲 (rank 2090・U+7232 转义登记) 注册完备 | 词库 2068 (extra2 1570) / pytest 590 passed |
| Step ③ | `bb3ee4f` | 無執 (rank 2089・□ 哨兵復原 \u7232 转义) 哨兵复原完备 | 0 UTF-8 `0xE7 0x88 0xB2` / pytest 590 passed |
| Step ④ | `964e17d` | 中間文件转义化 (tools/night129_weblio/compact/digest) 完备 | pytest 591 passed (11 u7232 escape tests) |
| Step ⑤ | `ed27384` | README更新 (数字节+规则链+verify 28/28) 完备 | `python tools/verify_readme_facts.py` 28/28 OK |
| Step ⑥ (登记) | `0cc0db3` | NIGHT_ARTIFACTS[132] 登记＋ACCEPT_LOG 试跑 FAIL 行 | repo_clean FAIL（设计行为）＋6 门全绿 |
| Step ⑥ (收尾) | (本提交) | REPORT_NIGHT132.md＋ACCEPT_LOG 终跑 PASS 行＋收工心跳 | `accept_night.py 132` PASS (51.9s) |

---

## 2. SHIFT_LOG 字节账

- 本夜使用 `tools/night132_hb.py` 追加心跳行，继承 LF 换行与 HEAD blob 原始字节不变性。
- 心跳消息遵循 U+7232 禁令（不包含 U+7232 UTF-8 实字形 `0xE7 0x88 0xB2`），全部使用 Unicode 转义或中文说明。
- 最终 `SHIFT_LOG.md` 包含 Night 132 开工、Step ②-⑤ 进展及 Step ⑥ 收工心跳。

---

## 3. 验收门检查记录

终跑记录 `eval/accept_night_132.json` / `ACCEPT_LOG.md`：

| 门 | 结果 | 记录摘要 |
|---|---|---|
| repo_clean | PASS | 已跟踪文件无改动；历史未跟踪 `eval/` 保留 |
| pytest | PASS | 591 passed = 591 collected (26.8s，收集 11.5s) |
| eval_integrity | PASS | 归档完整、ID 唯一、expected 未改；检查 night122 4000 条归档 |
| rule_regression | PASS | 规则护栏、正字化幂等及 21 条合并词表检查通过 |
| engine_smoke | PASS | health、经典句、合并、正字化、假名分流与空输入符合约定 |
| perf_envelope | PASS | 短句中位 12ms（包络 3000ms） |
| order_rate | PASS（测量项） | off 481/488 = 98.57%；on 503/510 = 98.63%；退化页 0 |

终跑时间 `2026-12-02 00:03`，总耗时 51.9s，`fail=0 skip=0`。

---

## 4. 收尾总结

- 工作分支：`night132-u7232-followup`。
- master 分支保持不动；工作分支包含 N132 完整 6 步改动与 6 次逻辑提交（加 final wrap-up 提交共 7 次）。
- 远程 `origin` 未 push。
