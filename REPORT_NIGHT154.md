# Night 154 报告：整本导入前端入口

## 概览
- **日期**：2026-12-05
- **分支**：`master`（起始 HEAD `9552f59`）
- **范围**：前端 Entry D；未改后端、规则、词库或 golden 数据
- **验收门**：FAIL（7 项：5 PASS、`repo_clean` FAIL、`eval_integrity` SKIP；见 `eval/accept_night_154.json`）

## 交付内容

### Entry D：整本导入
- 在 `frontend/src/App.tsx` 增加 NDL PID 整本导入界面，支持 PID 纯数字校验及可选 `limit` / `start`。
- 提交至 `POST /api/books/import` 后，以 1 秒间隔轮询任务进度，最多轮询 30 分钟；展示总页数、完成数、百分比、当前页与逐页状态。
- 可请求取消，并在页面完成后取得结果。取消为协作式：后端在页间检查，因此正在处理的 OCR 页可能先结束，再显示 cancelled。
- 完成结果以既有竖排组件显示，每屏最多 5 页；整本 EPUB 通过 `/api/export/epub` 导出，章节字段为 `hakubun`、`kakikudashi`、`kaeriten_text`。
- `frontend/src/App.css` 为页卡与分页导航补充样式，并限制卡片横向溢出。

## 浏览器验证
此前通过浏览器自动化在 `innerWidth=1280px` 对 NDL PID `9973821` 实测：
- 任务完成 **6/6 页**；结果分页为第一屏 5 页、第二屏 1 页。
- 卡片测量 `scrollWidth=clientWidth=471px`；页面 body 测量 `scrollWidth=clientWidth=1265px`，没有横向溢出。
- 找到 **123** 个 `writing-mode: vertical-rl` 竖排文字元素。
- 整本 EPUB 下载成功：**16,327 bytes**，ZIP/EPUB 可读，含 **6 章**。下载测试产物未纳入提交。
- 取消路径已操作验证；取消请求不会中断进行中的当前页，会在页间生效。

## 本轮验证
- `cd frontend && npm run build`：PASS（Vite 7.3.8，30 modules，23.32s）。
- `python -m pytest tests -q`：**611 passed**（134.20s）。
- `python tools/verify_readme_facts.py`：**28/28 PASS**。
- README 测试总数更新为 611，并保留“Night 133 时点为 607”的历史说明。

## 继承的评测基线（本轮未重跑）
N152 关闭心跳（2026-12-05 03:00）记录：golden 4000/8165 diff 0、词库 2071。以上是先前验证结果，并非本轮重新测得。

## 验收明细
保存的正式验收快照时间为 `2026-12-05T11:31:31`，总耗时 330.8s：

| Gate | 结果 |
| --- | --- |
| `repo_clean` | FAIL：验收时有 2 个 tracked 修改及大量 untracked 工作区文件；不是功能测试失败 |
| `pytest` | PASS |
| `eval_integrity` | SKIP |
| `rule_regression` | PASS |
| `engine_smoke` | PASS |
| `perf_envelope` | PASS |
| `order_rate` | PASS |

因此正式结果记为 **FAIL（1 fail / 1 skip）**，不将其表述为全项通过。`ACCEPT_LOG.md` 保留了该次运行记录；本报告及验收 JSON 一并登记。

## 收尾范围
提交仅包含 N154 前端改动、README 测试数修正、验收 JSON/日志、报告及 SHIFT_LOG 心跳；未包含工作区里的书籍导入输出、浏览器测试脚本/下载物或其他既有杂项。未推送远程。
