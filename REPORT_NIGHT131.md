# REPORT_NIGHT131 — Night 131：N129/N130 合并夜（master 顺序整合、字节安全日志并集与验收）

执行者：ZCode。工作分支 `master`；N129 `night129-lexicon-zone2-burn` 与 N130 `night130-lexicon-zone2-rest` 按指定顺序以 `--no-ff` 合并。本夜不推送远程。未跟踪 `eval/` 资料保留，不清理、不纳入本次提交。

## 0. 结论

1. **合并完成且顺序正确**：先合 N129，提交 `2969bdd`；再合 N130，提交 `f52f1ae`。N130 合并父提交包含 `2969bdd` 与 N130 tip `bfdc33b`。
2. **`SHIFT_LOG.md` 两次冲突均用原始 bytes 做 append-union**，未对历史内容做文本解码/重编码；两段证据均记录 `seams=0`，N129 在 N130 之前，N131 开工记录保留。
3. **最终验收 PASS**：2026-12-01 19:35:43，七门全绿，`fail=0 skip=0`，51.8s；pytest `589 passed = 589 collected`。验收产物为 `eval/accept_night_131.json`，ACCEPT_LOG 保留试跑 FAIL 与终跑 PASS 两行。
4. 合并后回归基线：词库 2067；verify 28/28；golden_4000 与 golden_8165 对 night122 基线逐行 byte-identical、diff 0。
5. `master` 相对 `origin/master` ahead 23；**未推送**。本报告记录的 PASS 来自已保存的验收结果。之后一次尝试由外层 Python 捕获 stdout 时遇到 Windows `cp1252` 解码异常，未得到新的验收结果，故不将其记作验收失败或新一轮 PASS。

## 1. 开工与合并

- N131 开工基线：`master` HEAD `228a481`（N128 wrap-up）；pytest 533 passed；目标 N130 tip `bfdc33b`；未跟踪 `eval/` 按要求保留。开工心跳已在 `SHIFT_LOG.md` 中。
- 合并顺序：
  1. `2969bdd` — `Merge branch 'night129-lexicon-zone2-burn'`，N129 tip `2444c45`。
  2. `f52f1ae` — `Merge branch 'night130-lexicon-zone2-rest'`，父提交为 `2969bdd` 与 `bfdc33b`。
- `ACCEPT_LOG.md` 的自动合并顺序已核实 N129 在 N130 之前，证据 `eval/night131_merge_m2_acceptlog.txt`（16362 bytes）。

## 2. SHIFT_LOG 字节账

`SHIFT_LOG.md` 含历史非法 UTF-8 字节，故按原始 bytes 验证及合并。证据文件：`eval/night131_merge_m1_shift.txt`、`eval/night131_merge_m2_shift.txt`。

| 合并阶段 | base bytes | 双侧追加 bytes | seams | 合并后 bytes | 顺序 |
|---|---:|---:|---:|---:|---|
| N129 → master（m1） | 185,992 | 5,674 + 156 | 0 | 191,822 | N129 → N131 开工 |
| N130 → master（m2） | 191,666 | 3,763 + 156 | 0 | 195,585 | N130 → N131 开工 |

收尾前复核：工作文件与当前 HEAD 的 `SHIFT_LOG.md` blob 完全相同，195,585 bytes、CR 字节数为 0。N131 收工心跳在下方 wrap-up 步骤中追加，使用 `tools/night131_hb.py`，保留 HEAD blob 原始字节。

## 3. 合并后验证与验收

### 3.1 合并后回归核验

- pytest：589 passed。
- 词库：2067 条（old 207 + extra 291 + extra2 1569）。
- verify：28/28。
- golden_4000：对 night122 归档逐行 byte-identical，diff 0。
- golden_8165：对 night122 归档逐行 byte-identical，diff 0。
- 合并冲突字节账与 ACCEPT_LOG 顺序核验见 §2 与 §1。

### 3.2 N131 验收门

最终记录 `eval/night131_accept_final.txt` / `eval/accept_night_131.json`：

| 门 | 结果 | 记录摘要 |
|---|---|---|
| repo_clean | PASS | 已跟踪文件无改动；历史未跟踪 `eval/` 保留 |
| pytest | PASS | 589 passed = 589 collected（26.3s，收集 10.8s） |
| eval_integrity | PASS | 归档完整、ID 唯一、expected 未改；检查 night122 4000 条归档 |
| rule_regression | PASS | 规则护栏、正字化幂等及 21 条合并词表检查通过 |
| engine_smoke | PASS | health、经典句、合并、正字化、假名分流与空输入符合约定 |
| perf_envelope | PASS | 短句中位 11ms（包络 3000ms） |
| order_rate | PASS（测量项） | off 481/488 = 98.57%；on 503/510 = 98.63%；退化页 0 |

终跑时间 `2026-12-01T19:35:43`，总耗时 51.8s，`fail=0 skip=0`。`order_rate` 按现行约定只测量、不作为 FAIL 判据。

N131 试跑记录 `2026-12-01T19:24:01` 为 FAIL（fail=1、47.3s），唯一失败是当时 `tools/accept_night.py` 尚有未提交改动导致 `repo_clean` 不通过；其余六门通过。该行保留在 ACCEPT_LOG，最终 PASS 行随后追加。收尾时 `ACCEPT_LOG.md` 也有 2026-12-01T19:59:01 的 night `-` 记录；本报告不将该非 N131 行作为 N131 验收结果。

## 4. 收尾状态

- 注册提交：`40d0ffb`（NIGHT_ARTIFACTS[131] 登记、N131 试跑 FAIL 行与试跑 JSON）。最终 PASS 的 ACCEPT_LOG 行及 `eval/accept_night_131.json` 已更新为终跑值。
- 收尾提交：将最终 PASS 记录、`REPORT_NIGHT131.md` 与 N131 收工心跳提交到 `master`。
- 远程状态：收尾前 `origin/master...HEAD` 为 `0 23`；未执行 push。收尾提交后 ahead 计数相应增加一。
- 不纳入或删除任何既有未跟踪 `eval/` 文件。
