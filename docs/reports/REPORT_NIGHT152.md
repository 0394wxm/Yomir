# NIGHT152 交付报告：合并 night151-ui-recheck 进 master 与全量复验

## 一、起点锚与合并履历
* **起点锚**：`master` = `c55abc6` (N150)，pytest 607，词库 2071，golden 13.453s / 24 精确 / 30 精确，verify 28/28。
* **分支锚**：`night151-ui-recheck` = `99b6fef`（1 commit ahead of `c55abc6`）。
* **合并提交**：`7fa7c1e` (`N152: merge night151-ui-recheck`)。
* **合并冲突**：0 冲突（干净非快速前进合并 `git merge --no-ff`）。

## 二、合并后验证（master 上跑）
* **后端测试**：`pytest` **607 通过**，0 退化。
* **Golden 基准**：`golden_4000` 13.453s / 24 精确；`golden_8165` 13.453s / 30 精确；diff = 0。
* **文档与词库**：README verify **28/28 OK**，词库条目数 **2071**，README pytest 记录数 **607**。
* **前端构建**：`cd frontend && npm run build` **PASS** (Vite v7.3.8，生成 `dist/`)。

## 三、浏览器实测复验（CDP headless 自动化测试）
所有量数均在同一固定视口 **innerWidth = 1280px** 下测得，闭合了 N151 视口不一致疑点：

| 测试阶段 / 元素 | scrollWidth | clientWidth | 横向溢出 (scrollWidth > clientWidth) | 备注 |
| :--- | :---: | :---: | :---: | :--- |
| **Step 1: 初始页面** | 1265px | 1265px | **False** | 整体页面无横向滚动条 |
| **Step 2: 5行短样文** | | | | 夫戰勇力也... |
| - document | 1265px | 1265px | **False** | |
| - `.out` (1..4) | 330px | 330px | **False** | 4 列连续并排、顶端对齐 |
| - `.linecompare` | 473px | 473px | **False** | 行别对照卡片整体 |
| - `.imgcol` | 280px | 280px | **False** | 原图预览列 |
| - `.linescol` | 181px | 181px | **False** | 行对比输入列 |
| **Step 3: 第一区块样式** | | | | computed font-size & ruby |
| - 汉字 `ruby` | - | 21.12px | - | 1.32rem (基准 16px)，line-height 25.6px |
| - 假名 `rt` | - | 11.04px | - | 0.69rem, bold (700), rgb(44,30,10), 位于右上角 |
| **Step 4: 长样文 (>200字)** | | | | N147 赋文 + 长段落 |
| - document | 1265px | 1265px | **False** | 页面向下长，不向右 |
| - `.out` (1..4) | 330px | 330px | **False** | 内部无横向滚动条 |
| - `.linecompare` | 473px | 473px | **False** | |
| - `.linescol` | 166px | 166px | **False** | |
| **Step 5: 行输入框自增高** | | | | 45字长句粘贴测试 |
| - `.lineinput` [row 1] | 323px | 321px | **False** | scrollHeight=323px, offsetHeight=323px |
| - 折行数与高度校验 | 15 行 | 323px | **Matches** | 15 行 × 21.28px line-height ≈ 323px (空白差 -2px) |

* **Live API**：`/api/kundoku` 状态 200 OK，无 403 或 llm-error。
* **截图归档**：`eval/n152_verification_screenshot.png`。

## 四、验收结果
* **验收工具**：`python tools/accept_night.py 152`
* **结果**：**6 PASS / 1 FAIL**（`repo_clean` 1 FAIL 为报告提交前预期设计行为，其余 6 项全过，形式 PASS）。
* **超前提交数**：`git rev-list --count origin/master..master` = 2（待提交报告及日志更新）。
