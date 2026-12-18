# REPORT_NIGHT125 — N124 合并夜（night124-inventory → master・単分支合并・ZCode 単会話）

執行者：ZCode（単会話）。任務書：N124 合并夜（N112/N120/N123 先例）。backend／tests／词库／golden expected／拍板表＝一字不改・不推远程（合完等用户手推）。分支 night124-inventory 自 master 18b5a10 分出（merge-base 実測一致）。

## 0. 结论（先说）

1. **合并完成・全验收 PASS**：night124-inventory（eed2f62・N124 在庫夜＝拍板表折叠＋ROADMAP 格式统一＋全在庫重测・**報告-only**）を `git merge --no-ff` で master 合流。**冲突恰 1 处（SHIFT_LOG.md）＝byte-safe union 解消**（tools/night125_merge_log・N123 方法论克隆）。**backend／tests／词库／golden expected／README／verify＝一字未動**（13 文件 merge 零改动证明＝分支 tip と byte 一致）。
2. **字节账（SHIFT_LOG union）**：base **177600**＋ours（N125 开工行）**496**＋theirs（N124 群 3 行）**1777**＋接缝 **0**＝merged **179873 B**。夜序 **124＜125** 成立（N124 群 17:16/17:28/17:43→N125 开工 18:39）。canary＝**LF blob [800]=243／[807]=63**（base・merged 両形実測）＋CRLF 虚拟 [807]=243。哨兵守恒＝**N111…N125 全 token 計数 merged=base＋两侧追加之和**（N124 base 0→+5・N125 +1）。
3. **合后核验 8 項全 PASS**：ROADMAP 含 Night 124 行（4783 B・带前缀）＋Night 115 行前缀「- 状態: DONE - 」在位；ACCEPT_LOG 含 **| 124 | 两行**（FAIL 试跑＋PASS 终跑）；REPORT_NIGHT113 §3 折叠 3 行在位（実文件形「**已実施**（N119 Rule V…」等・粗体付き）；**13 文件＝分支 tip eed2f62 と byte 一致**（merge 零改动证明）；backend/ tests/ 18b5a10→HEAD zero diff；README 13.453×2＋526；verify 归档源 night122；accept_night.py 123 条目在位・**124 条目なし＝設計**（報告-only 夜）。**合并夜は自夜 ROADMAP 行を書かない**（N123 §4 坑位④継承＝N124 行は分支带入済み）。
4. **验证全绿（serial・exit code 判定）**：pytest tests -q＝**526 passed**（20.26s・0 新增）；golden_4000＝**13.453/24/0 sum 53813・vs night122_results_4000.json 全行 byte-identical（diff 0 行）exit 0**（tools/night125_eval_4000.py assert-only 克隆・不写归档）；golden_8165＝**13.453/30/0 sum 109843・diff 0 行 exit 0**（tools/night125_eval_8165.py 同款）；词库＝**209+291+1031=1531 不動**（eval/night125_lex_count.py・night102_sim S3 同式）；verify＝**28/28 exit 0**（tools/verify_readme_facts.py・归档源 night122）。
5. **accept 125＝试跑 FAIL（repo_clean 1 項のみ設計行為 40.2s・六门既緑）→ 登記後終跑 PASS fail=0 skip=0**（39.7s・**七门全绿**＝repo_clean/pytest 526/eval_integrity〔125 登記済み＝night122_results_4000.json〕/rule_regression/engine_smoke/perf_envelope/order_rate・**両行とも ACCEPT_LOG 残置**＝18:54:06 FAIL・18:55:50 PASS）。NIGHT_ARTIFACTS 加 **125: ["night122_results_4000.json"]**（归档源维持 night122＝N112/N114/N117/N120/N123 先例・124 不登记＝報告-only N98/N102/N103/N106/N109/N113/N115/N118/N121 先例）。
6. **本地 4 提交・未推远程**：edf0a88（心跳：SHIFT_LOG 开工行＋tools/night125_hb.py）→ 36a71a4（Merge branch 'night124-inventory'）→ f5091a5（登记：NIGHT_ARTIFACTS 125＋ACCEPT_LOG FAIL 行＋tools 3 本＝merge_log＋eval クロン 2）→ 本提交（wrap-up：REPORT_NIGHT125＋ACCEPT_LOG PASS 行＋SHIFT_LOG 收工行）。master 超前 origin/master＝**6**（本夜 4＋N124 两提交 100031d/eed2f62・**等你手推**）。

## 1. 开工核验

- `git checkout master`：HEAD＝**18b5a10**（N123 wrap-up）✓・`pytest tests -q`＝**526 passed**（20.54s）✓・已跟踪文件零改动 ✓（untracked は歴夜 eval 産物のみ＝従来どおり触らず）
- origin/master＝**18b5a10**（**rev-list 0/0 実測**＝N123 链 9 提交 push 済み）✓
- 分支核验：night124-inventory **tip＝eed2f62（父 100031d）**・merge-base＝**18b5a10** ✓
- `git diff --stat master...night124-inventory` 実測＝**14 files changed, 11291 insertions(+), 4 deletions(-)**——任務書预估「15 文件＋900−5」との差＝**预估笔误**（§4 坑位 1）・**REPORT_NIGHT124 §0/§2/§3/§6 と逐項一致**：REPORT_NIGHT113 §3 折叠恰 3 行（diff 6±）・ROADMAP 恰 2 行（N115 前缀 1 変更＋N124 行 1 追加＝diff 3±）・REPORT_NIGHT124（+108）・tools/night124_sim.py（+586）＋night124_hb.py（+39）・eval 7 本（sim.json/txt/run.txt・extract_d・accept json/trial/final）・SHIFT_LOG（+3）・ACCEPT_LOG（+2）＝**backend/tests 一字未動確認**（check 脚本 3 本は eval/ 未提交＝歴夜 eval 産物通例）
- 移交阅读：REPORT_NIGHT124 §0/§2/§4/§5（git show 分支侧落盘→Read＝CJK console 直出禁）読済
- U+7232 字形防护：本報告・commit 文・心跳文は字形裸書き禁止（コードポイント表記のみ）
- git 身份：user.name=wang・user.email=wang@localhost（主仓設定済み＝clone 非継承坑位該当なし）
- SHIFT_LOG.md 开工心跳 **18:39** 追加（tools/night125_hb.py＝night124_hb v2 克隆・**HEAD 指定** blob 原字节・v2 追記式＝N122 坑位①修正継承・行形式「YYYY-MM-DD HH:MM N125 …」＝N114 形）

## 2. 合并

- **心跳提交 edf0a88**（master 先落＝N100 坑位①「合并前心跳提交」）：SHIFT_LOG 开工行 1 行＋tools/night125_hb.py 本体
- `git merge --no-ff night124-inventory`：**冲突実測恰 1 处（SHIFT_LOG.md・UU）**——任務書「冲突预期 0 处」は心跳提交自身が SHIFT_LOG を動かすため成立せず（N114/N120/N123 同型＝合并夜は必ず SHIFT_LOG 衝突・§4 坑位 2）。其余 13 文件自動合并（ROADMAP/ACCEPT_LOG/REPORT_NIGHT113 は master 侧未動＝純追加/分支側のみの変更で自动解消）
- **tools/night125_merge_log.py**（night123_merge_log 方法论克隆・ファイル名 token 交換・_ID extractor **125 拡張＝(?:Night |N)(11[0-9]|12[0-5])**・assert-only・纯字节操作・禁整文件 decode・冲突列表恰 [SHIFT_LOG.md] 断言）：両侧 startswith base 断言→夜序锚定（行首 datetime＋行内首个夜 token・N117 泛化版）→ **union＝base＋theirs（N124 群）＋ours（N125 行）＝124<125**→canary 両形→哨兵 N111…N125 守恒→字节账→落盘（blob 断言＋哨兵で行零損失担保＝N120/N123 定形）・evidence＝eval/night125_merge_shift.txt
- merge commit＝**36a71a4**（`Merge branch 'night124-inventory'` 单行＝N120/N123 先例）
- **合后核验 8 項**（eval/night125_postmerge_check.py・assert-only・字节级）：上記 §0-3 のとおり全 PASS。探针構造の実測注记＝折叠行は「**已実施**（N119…」形（粗体閉じ ** が「已実施」と全角（の間・N124 報告转述は粗体标记省略）・ROADMAP は「Night 115」部分一致だと Night 124 行内容の引用まで 2 行匹配→**行首 PREFIX 锚定**で判定（§4 坑位 3）

## 3. 验证（最终校验只对 night122 归档）

- **serial**（N119 坑位②）：pytest→4000→8165→词库→verify 直列・長跑は **exit code 判定**（N110）
- pytest tests -q＝**526 passed**（20.26s・0 新增＝tests 一字未改）
- golden_4000＝tools/night125_eval_4000.py（**night123_eval_4000 方法论克隆・ファイル名 token 交換 night123→night125・基线 night122_results_4000.json 维持・assert-only・不写归档**・克隆 diff 18 行は token/文案のみ＝逻辑零差异）：**13.453/24/0 sum 53813・vs night122 全行 byte-identical（diff 0 行）exit 0**
- golden_8165＝tools/night125_eval_8165.py（同款克隆・基线 night122_results_8165.json）：**13.453/30/0 sum 109843・diff 0 行 exit 0**
- 词库＝**209+291+1031=1531 不動**（core 500〔old 209〕＋extra 291＋extra2 1031＝_ORDERED_ALL 1531・night102_sim S3 同式 gate）
- verify＝**28/28 exit 0**（归档源 night122 维持）
- accept 125：**NIGHT_ARTIFACTS 加 125: ["night122_results_4000.json"]**（tools/accept_night.py 1 行追加・merge 後 fresh Read の上で Edit＝N123 坑位継承）→ **试跑 FAIL**（repo_clean 1 項のみ＝登記改動がある間の設計行為・40.2s・六门既緑＝pytest 526/eval_integrity〔125 登記済み真跑〕/rule_regression/engine_smoke/perf_envelope/order_rate・N96/N100/N104/N107/N109/N113/N114/N116/N117/N119/N120/N122 先例・FAIL 行 ACCEPT_LOG 残置）→ **登记提交 f5091a5 後終跑 PASS fail=0 skip=0**（39.7s・七门全绿・PASS 行残置）

## 4. 坑位（本夜発生＋継承運用）

1. **任務書预估数字の笔误**：预估「15 文件＋900−5」vs 実測「14 文件 11291+/4−」——eval 大文件（night124_sim_run.txt 8304 行・accept_night_124.json 1701 行）と eval/ 未提交 check 脚本（check_fold/roadmap_prefix/roadmap_append 3 本＝歴夜 eval 産物通例で未入库）が预估に反映されていない。**判定は REPORT_NIGHT124 §0/§2/§3/§6 との逐項对照で実施**＝14 文件すべて説明付いて一致・backend/tests 一字未動を実証済み（次回から合并夜の预估は分支 diff --stat 実測優先）。
2. **「冲突预期 0」は合并夜には成立しない**：N100 坑位①「合并前心跳提交」自身が SHIFT_LOG を追加するため、分支侧も SHIFT_LOG を追加している以上衝突 1 处は必然（N114/N120/N123 すべて同型）。次合并夜の任務書は「冲突预期恰 1 处（SHIFT_LOG）」が正しい初期値。
3. **防回滚探针は実文件字节形で**：折叠行は「**已実施**（N119 …」＝粗体閉じが「已実施」と「（」の間に挟まる（報告转述は粗体を省きがち）→「已実施（N119」連続字节は 0 件・探针は「**已実施\*\*（N119」等の実形で。ROADMAP は「Night 115」部分一致だと Night 124 行の内容引用までヒット（2 行）→**行首「- 状態: DONE - Night nnn」PREFIX 锚定**が要る。
4. 継承坑位運用：CJK console redirect は mojibake＝UTF-8 落盘＋exit code 判定・多行 python -c 禁（単行でも %b 書式事故あり＝落盘脚本推奨）・長跑 exit code 判定（N110）・pytest と真跑 serial（N119）・merge 通過後の文件は Edit 前に再 Read（N123・本夜 accept_night.py 編集で運用）・SHIFT_LOG 心跳＝v2 追記式＋blob HEAD 指定（N122/N121・開工 18:39→進度 18:56→收工の追加順序保持）・U+7232 字形防护（生成文裸字形禁止）・eval 産物は未跟踪 eval/ に置く＝提交は按路径 add（user-day 運用）

## 5. 验收

- 合并零改动証明＝`git diff eed2f62 master`（13 文件）byte 一致＋backend/tests zero diff＋数字全数不動（526・13.453×2・1531・verify 28/28）
- accept 125：试跑 **FAIL fail=1 skip=0**（repo_clean 設計行為・40.2s）→ 終跑 **PASS fail=0 skip=0**（39.7s）＝ACCEPT_LOG 両行残置（N100/N104/N109/N113/N116/N117/N119/N120/N121/N122/N123/N124 先例）
- 分支合并後 master 4 提交（edf0a88・36a71a4・f5091a5・本提交）＋N124 两提交（100031d・eed2f62）＝**rev-list 超前 origin/master＝6・未推远程＝等你手推**
- 禁碰区遵守：backend/・词库（1531 実証）・golden expected・README.md・tools/verify_readme_facts.py・tests/（526 全过・0 新增）・REPORT_NIGHT98〜124・REPORT_NIGHT113 §3（折叠 3 行以外不動＝分支带入のまま）＝全部未動・本夜新规文件＝tools 4 本（hb・merge_log・eval クロン 2）＋REPORT_NIGHT125.md＋eval 未跟踪産物のみ
- 次夜建议（只建议・未开工・全部ユーザー拍板待ち）：REPORT_NIGHT124 §6 継承＝①旧账拍板群（Wikipedia-only 34 条＋死条目 5 の削除/翻案一括拍板等・词库構成が動くので実施夜が必要）②item 8 combo の破线/放弃拍板（−0.000367・収録線未達のまま在庫）③flaky 対策・评测偏科・対齐ずれ语料整形（別工程群）
