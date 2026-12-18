# REPORT_NIGHT158 — 收尾夜（N155 SHA 重算＋N126 ROADMAP 行＋ACCEPT_LOG 杂行核查・復跑門・報告-only・ZCode 单会话）

执行者：ZCode（单会话）。任务书：收尾夜——只清三件小尾巴，不做新功能。N157 已落袋（c2e78f3）。本夜直接在 master 上做、不切分支。数字以实测为准。禁改 P4/P5・禁碰词库／规则／golden・禁碰 README 数字・禁碰前端・禁删 ACCEPT_LOG 历史。AutoClaw 积分不动。

## 0. 结论（先说）

1. **起点锚核对 PASS**：master HEAD＝origin/master＝**c2e78f3**（N157 EPUB kaeriten ruby + nav linear=no）✓。rev-list ahead=0（N157 已推远程）。
2. **任务 1（N155 EPUB SHA 重算）＝一致**：eval/n155_test.epub 实测 **16,327 bytes / SHA256 218F8913E25CB00FA442B1CC56C4EC648D9C45FE6B187C3D7E7E6D34802F7DF6**，与 REPORT_NIGHT155 报告值**逐位一致**。文件 mtime（2026-12-05 12:57）早于报告生成时刻，未被 Calibre 打开过。**一位数抄错疑问闭合**。
3. **任务 2（N126 ROADMAP 行补填）＝完成**：在 ROADMAP.md 第 152 行（N124）与第 154 行（N127）之间插入第 153 行 N126 行，内容据 REPORT_NIGHT126.md §0/§2/§3 起草。ROADMAP 行数 25→**26**。夜号连续性：N121→N122→N124→**N126**→N127→N129→N130…（N123/N125 仍缺＝本夜 scope 外・観測记录）。
4. **任务 3（ACCEPT_LOG 杂行核查）＝原因查清＋脚本修复**：ACCEPT_LOG.md 中夜号=`-` 的杂行**仅 1 行**（第 237 行 2026-12-04T22:16:31），**非任务书所述 2 行**。任务书所述第 2 行（2026-12-01T19:59:01）**在 ACCEPT_LOG.md 中不存在**（working copy == HEAD・git diff 空）。原因＝tools/accept_night.py argparse `default=0` 允许无夜号参数运行→night=0→文件名 accept_night_x.json・ACCEPT_LOG 夜号列写 `-`。已修脚本（加 `night <= 0` 校验报错），**未改 ACCEPT_LOG**。
5. **復跑門**：pytest **618 passed**（113.17s）✓・verify_readme_facts **28/28** ✓・accept_night.py 158 **FAIL**（fail=1 skip=1・79.5s・repo_clean 1 項＝設計行為・其余 6 门 PASS / 1 SKIP）。NIGHT_ARTIFACTS **不登記**（收尾夜无新评测归档）。
6. **提交**：直接 master・不推（用户手推）。本夜不写自夜 ROADMAP 行（補的是 N126 的行）。

## 1. 开工核验

- `git rev-parse HEAD`＝**c2e78f3d873292b2ab7bed70e350abe41303b8b4** ✓
- `git rev-parse origin/master`＝**c2e78f3d873292b2ab7bed70e350abe41303b8b4** ✓（rev-list ahead=0＝N157 已推远程）
- 起点锚核对 PASS＝c2e78f3＝N157 wrap-up ✓
- git 身份：user.name=wang・user.email=wang@localhost（設定済み）

## 2. 任务 1 — N155 EPUB SHA256 重算比对

### 2.1 实测

```
python -c "import hashlib; d=open('eval/n155_test.epub','rb').read(); print(len(d), hashlib.sha256(d).hexdigest().upper())"
```

| 项目 | 实测值 | N155 报告值 |
|---|---|---|
| bytes | **16327** | 16327 |
| SHA256 | **218F8913E25CB00FA442B1CC56C4EC648D9C45FE6B187C3D7E7E6D34802F7DF6** | 218F8913E25CB00FA442B1CC56C4EC648D9C45FE6B187C3D7E7E6D34802F7DF6 |

### 2.2 结论

**一致**。两个 SHA256 逐位比对：64 字符全部相同，无任何差异位。**一位数抄错疑问闭合**。

### 2.3 文件未被 Calibre 触碰的证据

- eval/n155_test.epub mtime＝2026-12-05 12:57（N155 報告生成前）
- 该文件为 untracked（git status `??`），从未被任何夜提交修改
- N157 使用的是 n157_test.epub（独立产物・17979 B），未触碰 n155_test.epub
- **结论：文件未被动过，比对有效**

## 3. 任务 2 — N126 ROADMAP 行补填

### 3.1 插入位置

ROADMAP.md 既有行序（补填前）：
- 第 152 行：Night 124（2026-11-29・在庫夜）
- 第 153 行：Night 127（2026-11-29・旧账拍板实施夜）

N126 行插入于两者之间（新第 153 行），N127 顺延至第 154 行。夜号顺序：N124→**N126**→N127 ✓（不按时钟顺序）。

### 3.2 行内容依据

据 REPORT_NIGHT126.md §0（结论）＋§2（逐項核验）＋§3（拍板表）起草：
- 分支 night126-oldaccounts-decision 自 master 007ff81 分出
- 報告-only・backend/词库/golden expected/tests/README/拍板表正文一字未改
- tools/night126_lex_audit.py PASS fails=0（词库 1531＝209+291+1031）
- 8 组拍板表（#1 認める/#2-#4 维持排除/#5 区分/#6 维持现状/#7 不引入/#8 定案）
- pytest 526 passed・golden 两口径 diff 0 行・verify 28/28
- accept 126 试跑 FAIL→终跑 PASS fail=0 skip=1
- 分支两提交（主＋wrap-up d6c9aec）未合 master・未推远程

### 3.3 补填后核对

- ROADMAP DONE 行数：**26**（补填前 25・+1）
- 夜号连续性（N120-N130 区间）：N121→N122→N124→**N126**→N127→N129→N130
- **観測**：N123/N125 仍缺行（合并夜・本夜 scope 外・任务书只要求补 N126）

## 4. 任务 3 — ACCEPT_LOG 杂行核查

### 4.1 杂行实况

ACCEPT_LOG.md（254 行）中夜号=`-` 的行**仅 1 行**：

| 行号 | 时间 | night | verdict | 统计 | 耗时 | json |
|---|---|---|---|---|---|---|
| 237 | 2026-12-04T22:16:31 | - | FAIL | fail=1 skip=1 | 112.3s | accept_night_x.json |

**任务书所述第 2 行（2026-12-01T19:59:01）不存在**：
- `grep '19:59' ACCEPT_LOG.md`＝空
- `git diff HEAD -- ACCEPT_LOG.md`＝空（working copy == HEAD）
- N131 的 ACCEPT_LOG 记录为 2026-12-01T19:24:01（131 FAIL）＋2026-12-01T19:35:43（131 PASS），夜号均=131
- 该时间戳从未写入 ACCEPT_LOG.md 的已提交版本

### 4.2 原因查清

**eval/accept_night_x.json** 实测内容：
- `"night": 0`
- `"checked_at": "2026-12-04T22:16:31"`
- `"verdict": "FAIL"`・`"n_fail": 1`・`"n_skip": 1`・`"elapsed_sec": 112.3`

**根因＝tools/accept_night.py argparse 缺省夜号**：
- 第 636 行：`ap.add_argument("night", nargs="?", type=int, default=0)`——夜号参数可选，缺省=0
- 第 642 行：`night = arg.night or 0`——0 保持 0
- 第 667 行：`"accept_night_%s.json" % (night or "x")`——0→文件名 `accept_night_x.json`
- 第 674 行：`"Night %s" % (night or "-")`——0→显示 `-`
- 第 686 行：`night or "-"`——0→ACCEPT_LOG 夜号列写 `-`

**触发场景**：在 N151 期间（2026-12-04）手动运行 `python tools/accept_night.py`（不带夜号参数），脚本以 night=0 跑完七门、写入 accept_night_x.json 并向 ACCEPT_LOG append 夜号=`-` 的杂行。属**手动误跑**（缺夜号参数），非脚本逻辑错误，但脚本**缺省夜号的设计**是根因。

### 4.3 脚本修复

在 tools/accept_night.py 第 642 行后追加校验（+2 行）：

```python
    if night <= 0:
        ap.error("夜号必须指定（正整数）：python tools/accept_night.py <night>")
```

修复后：无夜号参数运行立即报错退出（exit 2），不再产生 night=0 的杂行。既有 `night or "x"`/`night or "-"` fallback 代码保留（dead code・不删＝最小改动原则）。

### 4.4 未改 ACCEPT_LOG

遵守任务书「不擅自改 ACCEPT_LOG」——杂行残置・不删历史。脚本修复防止未来再发。

## 5. 復跑門

| 门 | 结果 | 详情 |
|---|---|---|
| pytest | **618 passed**（113.17s）| 0 新增・计数不变 ✓ |
| verify_readme_facts | **28/28** | 全对上 ✓ |
| accept_night.py 158 | **FAIL**（fail=1 skip=1・79.5s）| repo_clean FAIL＝設計行為（4 tracked changes: ROADMAP.md + tools/accept_night.py + eval/import_pid_9973821/book.md + frontend/src/App.tsx/App.css）；skip=eval_integrity（158 未登记）；其余 5 门 PASS |

### accept 158 七门明细

| 门 | 状态 | 要点 |
|---|---|---|
| repo_clean | FAIL | 4 tracked changes（本夜改动 2 + 遗留 2）＝設計行為 |
| pytest | PASS | 618 passed = 618 collected（29.9s） |
| eval_integrity | SKIP | Night 158 未登记评测归档（收尾夜不登记） |
| rule_regression | PASS | Rule C' 护栏正常・ふ→う/は曰く 正常・正字化幂等・合并词表 21 条 |
| engine_smoke | PASS | 健康检查/经典句/合并/正字化/假名分流/空输入 全部符合约定 |
| perf_envelope | PASS | 短句中位 11ms（包络 3000ms） |
| order_rate | PASS | off 98.57%（基线 98.57%・差 +0.00pp）・on 98.63%（基线 98.63%・差 +0.00pp）・严格层 100%・退化页 0 |

## 6. 提交与锚点

- **起点锚**：master＝**c2e78f3**（N157 wrap-up・origin/master 同位）
- **终点锚**：本提交（amend 後最終 HEAD＝`git log --oneline -1` 参照・内容＝ROADMAP.md N126 行 + tools/accept_night.py 夜号校验 + REPORT_NIGHT158.md + SHIFT_LOG 心跳 + eval/accept_night_158.json + ACCEPT_LOG.md）
- **rev-list ahead**：提交前 **0**→提交后 **1**（实测 `git rev-list --count origin/master..HEAD`＝1・用户手推）
- **NIGHT_ARTIFACTS**：不登記（收尾夜无新评测归档）
- **ROADMAP 自夜行**：不写（補的是 N126 的行・不是 N158 自己的）
- **不切分支・不推远程**

## 7. 禁碰确认

- P4/P5：未改 ✓
- 词库／规则／golden：未碰 ✓
- README 数字：未碰 ✓
- 前端：未碰 ✓
- ACCEPT_LOG 历史：未删 ✓（杂行残置）
- AutoClaw 积分：未动 ✓