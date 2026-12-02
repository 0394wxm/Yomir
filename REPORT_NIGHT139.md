# REPORT_NIGHT139.md — Night 139 合并夜（N137＋N138 合流）报告

## §0 结论
- 本夜（Night 139）为合并夜，成功将分支 `night137-dict-source-expand`（tip `d315679`）与 `night138-maxhits-guarantee`（tip `7763cb4`）按指定顺序以 `--no-ff` 顺次合入 `master`。
- **合并顺序**：
  1. `git merge --no-ff night137-dict-source-expand`（解决 `SHIFT_LOG.md` 1 处冲突）
  2. `git merge --no-ff night138-maxhits-guarantee`（解决 `SHIFT_LOG.md`, `ACCEPT_LOG.md`, `tools/accept_night.py`, `README.md` 4 处冲突）
- **合并后全量回归验证**：
  - `pytest tests -q`：599 passed（591 基础 ＋ 5 N137 ＋ 3 N138，0 failed / 0 skipped）。
  - `python tools/verify_readme_facts.py`：28/28 OK（exit code 0）。
  - Golden 双口径回归（vs `night122` 归档基线）：
    - `golden_4000`: avgDist 13.453 / exact 24/4000 / sum 53813 / diffs = 0 (byte-identical)
    - `golden_8165`: avgDist 13.453 / exact 30/8165 / sum 109843 / diffs = 0 (byte-identical)
  - 词库规模：2071 語。
  - 验收门：`python tools/accept_night.py 139` 判定 `PASS` (fail=0, skip=0, 55.3s)。
- **提交与推送**：
  - 本地在 `master` 上完成 5 个提交（开工心跳 ＋ 合并 N137 ＋ 合并 N138 ＋ 登记 N139 验收 ＋ N139 wrap-up），未推远程（`origin/master` 保持在 `27c10a5`，本地超前 14 提交等待用户手动推送）。

---

## §1 开工核验
### 1.1 master 基线核验
- `git checkout master`，HEAD 确认位 `27c10a5`（N136 wrap-up）。
- `pytest tests -q`：591 passed。
- 词库规模：2068 語。
- 已跟踪文件：0 修改（纯净工作区）。
- `origin/master`：`27c10a5`（`git rev-list master..origin/master` 超前 count = 0）。

### 1.2 特征分支核验
- `night137-dict-source-expand`：
  - HEAD 为 `d315679`（N137 wrap-up）。
  - `pytest`：596 passed；词库：2071 語；README：测试 596 / 词库 2071。
  - 包含 N137 5 个提交：`853be3e`, `ba56dcb`, `b351698`, `9ac3bb7`, `d315679`。
- `night138-maxhits-guarantee`：
  - HEAD 为 `7763cb4`（N138 wrap-up）。
  - `pytest`：594 passed；词库：2068 語；README：测试 594 / 词库 2068。
  - 包含 N138 4 个提交：`b50c369`, `2b145ff`, `7dc83b0`, `7763cb4`。

---

## §2 合并与冲突解决
### 2.1 合并步骤
1. **第一步：合并 N137**
   - 执行：`git merge --no-ff night137-dict-source-expand -m "Merge branch 'night137-dict-source-expand'"`
   - 冲突文件：`SHIFT_LOG.md`（1 处：开工心跳与 N137 追加心跳冲突）。
   - 解法：在 Python 中以二进制 `rb`/`wb` 模式读取并保留 N137 完整的 2 行心跳日志，确保 LF 换行符与第 8 行 `0xf3` 历史字节无损。
2. **第二步：合并 N138**
   - 执行：`git merge --no-ff night138-maxhits-guarantee -m "Merge branch 'night138-maxhits-guarantee'"`
   - 冲突文件（4 处）：
     - `SHIFT_LOG.md`：N137 与 N138 心跳块相撞。解法：保持时间线顺序，N137 在前，N138 在后。
     - `ACCEPT_LOG.md`：N137 与 N138 验收记录相撞。解法：保留 N137 试跑/正式行在前，N138 试跑/正式行在后。
     - `tools/accept_night.py`：`NIGHT_ARTIFACTS` 字段登记冲突。解法：合并字典条目，同时保留 N137 与 N138 的 137 / 138 键。
     - `README.md`：测试用例数冲突（596 vs 594）。解法：更新测试数为 599（591 基础 ＋ 5 N137 ＋ 3 N138），词库数为 2071 語。

### 2.2 账目核验与顺序账
- **SHIFT_LOG.md 顺序账**：
  - N137 开工/收工行（`18:00` / `18:55`）严格排在 N138 开工/收工行（`20:30` / `21:15`）之前；末尾追加 N139 收工心跳。
  - 文件换行符全篇保持 `\n` (LF)，第 8 行历史 `0xf3` Legacy 字节完好无损。
- **ACCEPT_LOG.md 顺序账**：
  - N137 验收记录（3 行：FAIL / FAIL / PASS）严格在 N138 验收记录（3 行：FAIL / FAIL / PASS）之前，N139 记录（2 行：FAIL / PASS）追加在尾部。
- **README.md 账目**：
  - 4 处状态标注统一对账为：`599 passed` / `2071 語`。
- **ROADMAP.md 对账**：
  - 保持分支自有的 N137 / N138 行，合并夜不追加自夜行（符合 N123 §4 规范）。

---

## §3 验证
- **单元测试**：`pytest tests -q`
  - 结果：`599 passed` (27.1s)。
- **事实校验**：`python tools/verify_readme_facts.py`
  - 结果：`28/28 OK` (exit code 0)。
- **Golden Set 基线全量对比** (`tools/night135_golden_vs_n122.py`)：
  - `golden_4000`: engine OK 4000 / error 0 / exact 24/4000 / avgDist 13.453 / sum 53813 / diffs vs night122 = 0
  - `golden_8165`: engine OK 8165 / error 0 / exact 30/8165 / sum 109843 / diffs vs night122 = 0
  - PASS: 两套 Golden 评测全量与 `night122` 归档逐位一致。
- **验收门测试** (`python tools/accept_night.py 139`)：
  - 试跑（未提交 `tools/accept_night.py` 时）：`repo_clean` 报 FAIL（预期设计行为），写入试跑 FAIL 行。
  - 正式跑（提交 `tools/accept_night.py` 登记后）：`verdict: PASS` (fail=0, skip=0, 55.3s)，所有 7 项检查全 PASS。

---

## §4 坑位与经验
1. **`SHIFT_LOG.md` Legacy 字节与 autocrlf 坑**：
   - `SHIFT_LOG.md` 第 8 行包含 non-UTF-8 字节 `0xf3`。任何文本读取/解码如果使用了标准 utf-8 `strict` 模式都会报错。解冲突和追加心跳必须在 Python 中使用二进制 `rb`/`wb`/`ab` 模式进行。
2. **三方分支同基合流冲突处理**：
   - 当两特征分支从同一基线切出且均修改了 `SHIFT_LOG.md`, `ACCEPT_LOG.md`, `tools/accept_night.py`, `README.md` 时，非 Fast-Forward 合并必然触发冲突。解冲突时必须按真实时间线顺序串联条目，不能丢失任何一方的测试或验收记录。
