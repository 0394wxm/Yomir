# REPORT_NIGHT123 — N121＋N122 合并夜（ZCode 单会话・N108/N110/N112/N114/N117/N120 先例）

## 0. 结论

- **本夜＝合并夜**：night121-mukei-decision（77a921c 毋系 per-guard 扩展决策夜（報告-only）＋33bc63b・wrap-up）＋night122-mukei-impl（5a6c654 毋系 follow entry 実施夜＋6106a1e・wrap-up）を **--no-ff 2 回順次合流**（N121→N122・N108/N120 先例＝決策夜＋実施夜一起合）。master＝596b8c1（N120 wrap-up）＋ N121 两提交 ＋ N122 两提交。
- **冲突実測＝m1 恰 1 处（SHIFT_LOG）＋m2 恰 3 处（SHIFT_LOG／ROADMAP／ACCEPT_LOG）**＝预期通り。接缝一律 byte-safe union（tools/night123_merge_log.py＝night120_merge_log.py 方法论克隆・assert-only・纯字节操作・禁整文件 decode・_ID extractor を 123 まで拡張＝(?:Night |N)(11[0-9]|12[0-3])）：
  - m1 SHIFT_LOG：base 173162＋ours 478（N123 开工行）＋theirs 1521（N121 群 3 行）＋接缝 0＝**merged 175161 B**（夜序 121＜123）。
  - m2 SHIFT_LOG：base 173162＋ours 1999（N121 群 1521＋N123 开工行 478）＋theirs 1083（N122 群 3 行）＋接缝 0＝**merged 176244 B**（夜序 121＜122＜123・N121 群＝ours 追加段前缀与 33bc63b blob−base 逐位相等断言）。
  - m2 ROADMAP：base 80085＋ours 4525（Night 121 行）＋theirs 3713（Night 122 行）＋接缝 0＝**merged 88323 B**（121@80102＜122@84627）。
  - m2 ACCEPT_LOG：base 14662＋ours 170（121 试跑＋终跑 2 行）＋theirs 170（122 试跑＋终跑 2 行）＋接缝 0＝**merged 15002 B**（121@14683＜122@14853・**両分支各 2 行全数并入**）。
- **夜序 121＜122＜123 成立**（机械并集会逆序＝N110/N112/N114 教训・心跳行锚定＝行首 datetime＋行内首个夜 token）。**canary 并集前后実測（base＋merged 両形）**＝LF blob [800]=243／[807]=63 ✓＋CRLF 虚拟形态 [807]=243 ✓（両 merge とも＝任务书期待値通り）。**哨兵守恒**＝N111…N123 全 token 计数 merged＝base＋两侧追加之和 ✓（最終 N121=6／N122=5／N123=1）。
- **坑位①（N117/N120 §4 同款）クリア**：合后 git show master:ROADMAP.md＝**Night 121 行＋Night 122 行の两行实测**（1 行欠即停の门＝通過）。
- **grep 防回滚全过**：backend/kundoku_rules.py＝ことなき×23／こと毋かれ×2／こと毋き×2＋**GUARD_FOLLOWUP_RULES 第 2 entry 在 master（("ことなき", ("毋",), …) 行実測）**・tools/verify_readme_facts.py 归档源＝**night122_results_4000.json**・README 含 **13.453×2／526**・tools/accept_night.py 含 122 条目（＋本夜 123 条目追加）。
- **合并零改动証明**：`git diff 6106a1e master`＝**N121 带入 12 文件＋union 3 文件のみ**＝N122 実施内容（backend/kundoku_rules.py＋tests＋tools＋eval 新归档＋README＋verify＋accept_night）は blob 級 1 字不改で带入・**backend/main.py blob 級 diff 0（両 tip とも）**・kundoku_rules.py blob 級 6106a1e と一致＝禁碰区完全。
- **验证全绿**：pytest tests -q＝**526 passed**（519＋7・21.05s・0 新增）・golden_4000＝**13.453／24／0・sum 53813・vs night122_results_4000.json 全行 byte-identical（diff 0 行・exit 0）**・golden_8165＝**13.453／30／0・sum 109843・vs night122_results_8165.json 全行 byte-identical（diff 0 行・exit 0）**・verify＝**28/28 exit 0**（归档源 night122・N122 毋系检查 d 13/31/31/11 含む）・词库＝**209＋291＋1031＝1531 不变**。
- **accept 123：试跑 FAIL＝repo_clean 1 項（設計行為 40.7s・六门既緑＝pytest 526／eval_integrity〔123 登記済み〕／rule_regression／engine_smoke／perf_envelope／order_rate）＋终跑 PASS fail=0 skip=0・七门全绿（41.0s）**（两行留 ACCEPT_LOG＝N100/N104/N109/N113/N116/N117/N119/N120/N122 先例）。NIGHT_ARTIFACTS 加 **123: ["night122_results_4000.json"]**（归档源维持 night122＝N112/N114/N117/N120 先例・**121 不登记＝報告-only N98/N102/N103/N106/N109/N113/N115/N118 先例**）。
- **拍板表正文未動**（合并夜＝N114/N117/N120 先例）。本夜代码零改动（tools 4 本新規＝merge_log 1＋eval クロン 2＋hb 1・accept_night.py 1 行条目追加＋README header 1 行置換のみ・backend/词库/golden expected/tests 一字未改）。
- **本夜 5 提交**（心跳 5cf1faf・merge121 c2369ef・merge122 36d0260・登记 5b8381f〔本报告は wrap-up で入る＝N120 先例〕・wrap-up）・**未推远程**（origin/master＝596b8c1・rev-list 超前＝**9**＝本夜 5＋N121 两＋N122 两・等你手推）。

## 1. 开工

- `git checkout master`（本会话开工时在 night122-mukei-impl）：HEAD＝**596b8c1**（N120 wrap-up・父 7dab53a＝N120 登记）✓・origin/master＝596b8c1（**rev-list＝0 実測**）✓・已跟踪文件零改动（非 ?? 行 0 実測・untracked 713＝歴夜 eval キャッシュ惯例）✓・pytest tests -q＝**519 passed**（20.33s）✓。
- 分支核验：night121-mukei-decision tip＝**33bc63b**（父 **77a921c**）・night122-mukei-impl tip＝**6106a1e**（父 **5a6c654**）・merge-base 均为 **596b8c1** ✓。
- diffstat 実測（git diff --stat master...分支）：**N121＝12 文件＋11765**（ACCEPT_LOG＋2／REPORT_NIGHT121＋162／ROADMAP＋1／SHIFT_LOG＋3／eval 7 本（sim 4 本＋accept_night_121.json＋accept final/trial txt）／tools/night121_sim.py＋644・**backend diff=0**＝報告-only 与报告一致）；**N122＝23 文件＋127677−29**（backend/kundoku_rules.py 13 変更行＝**＋11−2**／tests/test_night122_mukei.py＋200（7 条）＋test_night111_followmap.py 45 変更（lock update 3 处）／tools 5 本（accept_night.py＋1・verify_readme_facts.py＋25・eval 2 本＋hb）／eval 13 本含新归档 2 本（results_4000 36029 行級・results_8165 73516 行級）／README 10 変更行／ROADMAP＋1／SHIFT_LOG＋3／ACCEPT_LOG＋2）＝触碰范围与两报告逐项一致 ✓。
- 読済：REPORT_NIGHT121 **§2/§3**（162 行全文）＋REPORT_NIGHT122 **§0/§2/§4**（51 行全文）（git show 分支侧落盘→Read＝CJK console 直出禁）＋tools/night120_merge_log.py 全文（克隆源）＋tools/night122_hb.py（git show 落盘＝克隆源）＋tools/night120_eval_4000.py／8165.py 全文（克隆源）＋tools/accept_night.py 全文（NIGHT_ARTIFACTS/repo_clean 机制確認）。
- **SHIFT_LOG 工作区 CRLF 重写対策**：checkout master が autocrlf=true で SHIFT_LOG.md を CRLF 重写（ls-files --eol＝i/lf w/crlf 実測）→ tools/night123_hb.py（night122_hb.py v2 克隆）が **blob HEAD 指定取得→blob 原字节写回 LF→追加**を自動処理（N120 坑位①の定形＋N122 v2 追記式・開工→進度→收工の追加順序保持）。
- 心跳提交 **5cf1faf**（master 先落 1 行 478 B＝N100 坑位①「合并前心跳提交」・行形式「YYYY-MM-DD HH:MM N123 …」＝N114 形）。
- U+7232 字形防护＝本報告・commit 生成文は字形裸書き禁止（転記は d 値・行 ID・コードポイント表記のみ＝N121/N122 方針継承・本夜対象 4 行は U+7232 非含有）。

## 2. 合并

### merge ①：night121-mukei-decision → **c2369ef**

- `git merge --no-ff night121-mukei-decision`：**冲突恰 1 处＝SHIFT_LOG.md**（ours＝心跳 1 行 478 B・theirs＝N121 群 3 行 1521 B。ROADMAP／ACCEPT_LOG は ours 未触碰で無冲突・auto 带入）。
- byte-safe union（tools/night123_merge_log.py m1）：两侧纯追加断言 ✓・锚定 ids＝ours {N123}／theirs {N121}（N121 群 3 行とも行首 datetime＋N114 形式で捕捉）・夜序 121＜123（N121 群 offset 173162–174000＜N123 行 174683）・接缝 0・canary base/merged 両形実測 ✓・哨兵守恒 ✓（N111…N123）・字节账 **173162＋478＋1521＋0＝175161 B**。
- `git add SHIFT_LOG.md`＋commit（「Merge branch 'night121-mukei-decision'」＝N120 一行样式）。parents＝5cf1faf＋33bc63b 実測。带入確認＝**12 文件＋11765 insertions**（REPORT_NIGHT121・tools/night121_sim.py・eval/night121_ 8 本＋accept_night_121.json・ROADMAP Night 121 行）＝N121 diffstat と一致。

### merge ②：night122-mukei-impl → **36d0260**

- `git merge --no-ff night122-mukei-impl`：**冲突恰 3 处＝ACCEPT_LOG.md／ROADMAP.md／SHIFT_LOG.md**（预期通り・其余文件 clean 带入＝backend/kundoku_rules.py 等 blob 級同一）。
- byte-safe union（m2）：
  - **SHIFT_LOG**：ours 追加段＝N121 群＋N123 行の 2 段構成。N121 群＝`33bc63b:SHIFT_LOG.md`−base を再構成し ours 前缀逐位一致断言 ✓。並集＝base＋N121 群（1521）＋theirs（N122 群 1083）＋N123 行（478）＝**176244 B・夜序 121＜122＜123**（offset 173162–174000＜174683–175435＜175766）・接缝 0・canary 両形 ✓・哨兵守恒 ✓（最終 N121=6・N122=5・N123=1）。
  - **ROADMAP**：ours 追加＝Night 121 行 4525 B・theirs 追加＝Night 122 行 3713 B・base 无 Night 121/122 断言 ✓・並集＝**88323 B・121＜122**（@80102＜@84627）。
  - **ACCEPT_LOG**：ours 追加＝121 两行 170 B（FAIL fail=1 skip=1＋PASS skip=1）・theirs 追加＝122 两行 170 B（FAIL fail=1 skip=0＋PASS skip=0）・**両分支各 2 行全数并入**・base 无「 | 121 | ／ | 122 | 」断言 ✓・並集＝**15002 B・121＜122**（@14683＜@14853）。
- `git add` 3 文件＋commit（「Merge branch 'night122-mukei-impl'」）。parents＝c2369ef＋6106a1e 実測。
- **坑位① 実測**：合后 git show master:ROADMAP.md 含 **Night 121×1＋Night 122×1**（欠一行即停の门＝通過）。
- **grep 防回滚**（§0 記載の通り全过）：kundoku_rules.py 第 2 entry（("ことなき", ("毋",), {"吾": "こと毋かれ"}, "こと毋き")・**1208 行実測**）／verify 归档源 night122／README 13.453×2＋526／accept_night.py 122 条目。
- **合并零改动証明**：git diff 6106a1e master＝**N121 12 文件＋union 3 文件のみ**・backend/main.py blob 級 diff 0（33bc63b／6106a1e 両 tip とも）・kundoku_rules.py blob 級 6106a1e と一致（N120 §3 黄金証拠同款）。

## 3. 验证

- **pytest tests -q＝526 passed（519＋7・21.05s・exit 0・0 新增）**（N122 毋系锁 7 条含める・合并零改动で预期通り）。
- **golden_4000 真跑**（tools/night123_eval_4000.py＝assert-only 克隆・基线 night122_results_4000.json・sum 断言追加・不写归档）：**13.453／24／0・sum 53813・diff 0 行＝全行 byte-identical**（exit 0・102s）。
- **golden_8165 真跑**（tools/night123_eval_8165.py＝同款克隆）：**13.453／30／0・sum 109843・diff 0 行＝全行 byte-identical**（exit 0・約3.5分）＝両口径とも N121 §3.3／N122 §0.2 回帰値そのまま＝N122 口径の master 再現。
- **verify 28/28 対上・exit 0**（tools/verify_readme_facts.py・归档源＝night122 実測・N122 毋系 follow entry 检查「d 13/31/31/11＝ichijicho-1/rongo1125-1/shindoku-1/daigaku06-1」含む・SHINJITAI 275・pytest collect 526）。
- **词库 1531 不变**（core 209＋glossary_lexicon_extra 291＋LEXICON_EXTRA2 1031＝_ORDERED_ALL 1531 実測＝night102_sim gate 同式）。
- **accept 123**：试跑 **FAIL fail=1（repo_clean 1 項＝tools/accept_night.py 登记改动中・其余 6 门 PASS 40.7s）**＝設計行為 → 登记 commit 後终跑 **PASS fail=0 skip=0・七门全绿（41.0s）**（ACCEPT_LOG 两行残置 16:08:40 FAIL／16:11:17 PASS・eval/accept_night_123.json＝final）。

## 4. 坑位

1. **合并後の Edit は Read 快照が过期する**（本夜新坑）：主会话が tools/accept_night.py を Read→その後 m1/m2 merge が N122 版（122 条目）を带入→Edit が「File has been modified since read」で拒絶＝**merge 通過後の文件は必ず再 Read してから編集**（ tribal 知識：merge は working tree を更新する・Stale snapshot 検出は正常動作）。
2. **词库 1531 の測定口径**：MERGE_WORDS（21）を引くと 21 になる＝別物。夜次報告の「词库 1531」＝glossary core 209＋backend/glossary_lexicon_extra.as_dicts() 291＋glossary_lexicon_extra2.LEXICON_EXTRA2 1031＝**_ORDERED_ALL 1531**（tools/night102_sim.py の gate 同式）。
3. **心跳は v2 追記式＋blob HEAD 指定**（N122 坑位①②・N121 坑位③継承）：tools/night123_hb.py が checkout 直後の autocrlf CRLF 重写を blob 写回で自動処理（N120 定形）・未提交先行行を保持（進度 858 B 追加時に開工行 intact 実測）。
4. **master の ROADMAP 末尾は Night 119 行**（合并夜は自夜の ROADMAP 行を書かない運用＝N120 実測確認）——m2 の ours 追加＝N121 分支側の Night 121 行のみ・m1 では ROADMAP 無冲突 auto 带入。union 後 121＜122 の位置断言は resolve_pair が担保。
5. 継承坑位（N120/N121/N122）：CJK console redirect は mojibake＝UTF-8 落盘＋Read（git show 分支 blob も落盘経由）・多行 python -c 禁・JSON dump に set/tuple 键禁・長跑 eval は exit code 判定・pytest と真跑 serial（N119 坑位・本夜は pytest→4000→8165 直列）・README 大行手編集は小片段置換（本夜 header 置換も同款）・PowerShell 5.1 `&&` 禁（Git Bash 使用）・U+7232 字形防护（転記は d 値／行 ID／コードポイント表記）。

## 交付对照（任务书「交付」の数値欄）

- **Night 123 完成，全部验收通过。**
- 开工：HEAD＝596b8c1 ✓・pytest 519 passed ✓・N121 tip 33bc63b（父 77a921c）与 N122 tip 6106a1e（父 5a6c654）merge-base 596b8c1 ✓・origin/master＝596b8c1（rev-list＝0）✓。
- 合并：N121（--no-ff c2369ef）＋N122（--no-ff 36d0260），冲突 **m1 恰 1 处＋m2 恰 3 处**（SHIFT_LOG／ROADMAP／ACCEPT_LOG byte-safe union，字节账 m1 SHIFT_LOG 173162＋478＋1521＋0＝175161 B・m2 SHIFT_LOG 173162＋1999＋1083＋0＝176244 B／ROADMAP 80085＋4525＋3713＋0＝88323 B〔121@80102＜122@84627〕／ACCEPT_LOG 14662＋170＋170＋0＝15002 B〔121@14683＜122@14853〕；夜序 121＜122＜123；canary＝LF blob [800]=243／[807]=63 ✓＋CRLF 虚拟 [807]=243 ✓・哨兵守恒 N111…N123 ✓）；ROADMAP 含 Night 121＋122 两行 ✓；grep 防回滚全过（第 2 entry 在 master 里・verify 源 night122・README 13.453/13.453/526・accept_night.py 122 条目）。
- 验证：pytest **526 passed**（519＋7・0 新增）・golden_4000 **13.453／24／0（sum 53813・全行 byte-identical vs night122）**✓・golden_8165 **13.453／30／0（sum 109843・全行 byte-identical vs night122）**✓・verify **28/28 exit 0** ✓・词库 **1531 不动** ✓。
- 验收：accept 123 **PASS**（fail=0 skip=0・七门全绿・试跑 FAIL＝repo_clean 1 項設計行為・FAIL/PASS 两行留 ACCEPT_LOG）・本地提交 **5cf1faf＋c2369ef＋36d0260＋5b8381f＋wrap-up**（5 提交）・未推远程——origin/master＝596b8c1，rev-list 超前＝**9**（本夜 5 提交＋N121 两提交＋N122 两提交，等你手推）。报告见 REPORT_NIGHT123.md。
