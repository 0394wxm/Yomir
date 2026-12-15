# REPORT_NIGHT170 — 変体漢文/万葉仮名识别与降级

执行环境说明：本夜在云端克隆仓库执行（HEAD 2b320db 起步，工作区干净），非 NEC 本机。
Python 3.12.3 独立 venv（fastapi/uvicorn/python-multipart/pwdlib[argon2]/pytest/httpx/
udkundoku==2.3.0）；node/npm 可用，前端实测构建。离线口径：根 conftest.py 剥离
KANBUN_LLM_*，全程未真调 LLM。

## 1. 做了什么

- `backend/main.py`：新增 `hentai_kanbun_score(text)` / `detect_hentai_kanbun(text)`
  （置于 `detect_text_type` 之后；detect_text_type 本体与阈值一字未动）。
  `/api/kundoku` 分流顺序：kana 判定 → **hentai 判定（新增）** → 引擎。
  命中时照 N169 kana 路径形状降级：kaeriten 空、kakikudashi=原文直出、
  modern/glossary 走 LLM `input_mode="hentai"`、配额预占/结算（429 不调 LLM）、
  `db.save_kundoku` 落库、note 新文案＋DISCLAIMER、`text_type="hentai"`。
  N84 ruby 尾段路径与 engine 分支零改动。
- `backend/llm.py`：新增 `_HENTAI_MODE_CONTEXT`、`MODERN_PROMPT_TEMPLATE_HENTAI`、
  `GLOSSARY_PROMPT_TEMPLATE_HENTAI`（说明原文为変体漢文/万葉仮名、万葉仮名按音
  读解、不做書き下し文转换）；`modern_translate`/`glossary` 加 hentai 分支。
  AST 审计：`_KANA_MODE_CONTEXT`、kanbun/kana 四个模板常量与 HEAD 逐字相同。
- `frontend/src/App.tsx`：新增 `HENTAI_NOTE`（「変体漢文・万葉仮名のため訓読変換は
  行わず、現代語訳と語釈のみ表示しています。」）与 `text_type === 'hentai'` 分支
  （上屏 result＋红字说明）；kana 三情形判别逻辑未动。
- `tests/test_night170_hentai.py`：16 条新测试（校准集 8、golden 误报护栏 2、
  响应形状、配额扣费、429 不调 LLM、純漢文引擎回归、kana 回归、提示词模式）。
- `README.md`：测试计数 715→731（verify 脚本按收集数动态核对，两处同步）。

## 2. 检测器特征与权重（全部）

规则打分，不调 LLM。阈值 **4.5**。

A. 万葉仮名音仮名字密度（golden_8165 字频实测校准）：
   - 强字（字频 ≤8）每字 2 分：幣2 賀5 岐8 碁0 袁0 麻5 沼1 零7 陀0 訶0 打3 摩4 宇6
   - 中字（字频 6~56）每字 0.5 分：伊8 豆8 乞8 菜6 浦11 兒23 眞38 嶺21 波40
     毛19 都37 留56 阿16 妙15 乾12 遲29 比37
   - 合计 × 30 / max(有效字数, 20) 归一（短行单个强字只得 3.0 分，不触发）
B. 変体漢文固定搭配/语序标记（golden_8165 行命中实测）：
   成坐0・隱身0・處在0・成成0・詔之1・產巢・伊邪・邪那 各 3 分/处；
   神者0・坐而1・御中・柱神・身者3・「於+处所(1~4字)+成/在/生/坐」6行 各 2 分/处
   （於…成/在是日式语序：純漢文作「成於/在於」，动词在於之前）
C. 功能词异常（弱信号）：≥20 字、全无乎矣焉哉、且之/也密度 <3% 时 +1 分

## 3. 校准集实测分数

阳性（全检出）：古事记冒頭 22.00、伊邪那岐詔 19.83、須佐之男歌 27.61、
万葉集歌（田兒之浦…）8.75。
阴性（全不检出）：論語 0.00、史記 1.00、漢詩（春望）1.00、日本書紀冒頭 0.00。
校准外抽查：額田王歌 6.00 检出；古事记葦牙段 8.21 检出；
持統歌（春過而夏來良之…訓仮名为主）1.50 **漏检**；常陸国風土記冒頭 0.00
**漏检**（近純漢文体，引擎本可处理）；史記/論語长段均 0.00。
已知边界：訓仮名型万葉歌与近純漢文体変体漢文会漏检——设计取向是宁漏检、
勿把正常漢文误降级（误降级直接剥夺用户書き下し文，代价更高）。

## 4. golden 误报护栏（实测）

- golden_4000：命中 **0/4000（0.000%）**，最高分 3.00
- golden_8165：命中 **1/8165（0.012%）**，唯一命中 reiteiyo-6「零丁洋裏歎零丁」
  （文天祥《過零丁洋》，零×2 强字密度触发，真误报）
- 两集均远低于 0.5% 验收线。命中样例人工判读：阈值下仅此 1 条（任务书要求
  抽 20 条——命中总数不足 20，全量判读如上）；次高分行（3.75/3.14/3.00…）
  抽查均为正常漢文短行单强字，未达阈值。
- 护栏已固化为测试（两集全量跑检测断言 <0.5%），后续改特征自动回归。

## 5. 验收数字（实测）

- pytest：基线（HEAD 2b320db，云端 venv）701 passed / 14 failed（收集 715）；
  本夜后 **717 passed / 14 failed（收集 731）**，新增 16 条全过，
  14 条失败与基线逐条相同（云端环境差异：fastapi 版本 lifespan 合并、
  night129/79 词库证据文件不在克隆内、OCR 运行时缺失、引擎输出差异等；
  NEC 本机口径为 715 passed，本夜未在 NEC 实测）。
- verify_readme_facts.py：**28/28**（README 计数同步 731 后）。
- 前端：tsc --noEmit 退出码 0；npm run build 成功，
  JS index-BNTD8QnE.js 261,888 B、CSS 6,818 B、index.html 0.39 kB；
  HENTAI_NOTE 文案在产物中实测存在。构建产物与 node_modules 未入库。
- 新测试与 N169 测试同跑：22 passed。

## 6. 未实测 / 待办

- 未实测：NEC 本机全量 pytest（预期 731 passed）；生产部署与 live 验证
  （古事记冒頭/須佐之男歌经 kundokucho.com 实测现代语译质量）；
  前端浏览器实开 hentai 红字上屏（仅 tsc/build＋产物字符串核对）。
- accept 170 记录见 ACCEPT_LOG.md（云端环境 pytest 14 条环境失败会如实记 fail，
  与基线同因，非本夜引入）。
- 一次提交 N170: 开头，不 push（云端克隆本地提交，待用户决定如何合入 NEC/远端）。
