# REPORT_NIGHT128 — N126＋N127 合并夜（旧账拍板决策夜＋死条目实施夜順次合流・ZCode 单会话）

执行者：ZCode（单会话）。任务书：N126＋N127 合并夜（N108/N120/N123 先例：决策夜＋实施夜一起合）。主仓 D:\kanbun-kakikudashi・不改拍板表正文・不推远程（合完等用户手推）。禁 OCR・禁 guwenbert・禁 eval 以外网络（本夜完全离线＝全部核验は已存報告＋词库＋golden 语料の機械実測）。U+7232 字形防护：本报告 U+7232 非含有（N124/N126/N127 継承）。

## 0. 结论（先说）

1. **本夜＝合并夜・全验收 PASS**：night126-oldaccounts-decision（d6c9aec・旧账拍板群决策夜 報告-only）→ night127-dead-entries-impl（0f03152・死条目 2 条削除实施夜）を --no-ff 順次合流。词库 **207+291+1031=1529**（N127 实施结果そのまま）・pytest **533 passed（526＋7）**・golden_4000＝**13.453/24/0 sum 53813**・golden_8165＝**13.453/30/0 sum 109843**＝vs night122 归档**全行 byte-identical diff 0 行**（backend blob 級零改动の実測）・verify＝**28/28 exit 0**・accept 128 终跑＝**PASS fail=0 skip=0（43.7s・七门全绿）**。
2. **m1＝merge night126-oldaccounts-decision（8d46a89・父 b501f4c＋d6c9aec）**：冲突**恰 1 处（SHIFT_LOG.md）**＝byte-safe union（tools/night128_merge_log.py＝night123_merge_log 方法论克隆）。字节账 **base 180809＋ours 436（N128 开工心跳 1 行）＋theirs 1173（N126 群 3 行）＋接缝 0＝merged 182418 B**・夜序 **126<128**・canary LF [800]=243/[807]=63・CRLF 虚拟 [807]=243・哨兵 N111…N128 守恒。
3. **m2＝merge night127-dead-entries-impl（4c44c2a・父 8d46a89＋0f03152）**：冲突**恰 2 处（SHIFT_LOG.md＋ACCEPT_LOG.md）**・ROADMAP は ours 未動で**自動合并**（合後 blob 比对で零改动実測）。SHIFT_LOG 字节账 **base 180809＋m126part 1173（d6c9aec blob 再構成断言）＋theirs 2526（N127 群 5 行）＋rest 436（N128）＋接缝 0＝merged 184944 B**・夜序 **126<127<128**；ACCEPT_LOG 字节账 **base 15512＋ours 170（126 两行）＋theirs 170（127 两行）＋接缝 0＝merged 15852 B**・夜序 **126<127**。
4. **合後構造核验 52 項**（eval/night128_postmerge_probe.py）：ROADMAP 含 **Night 127 行**（merged blob＝N127 tip blob byte 一致＝自動合并零改动）・**Night 126 行缺失＝既知遗漏**（N126 任务書未令写行・N121 先例应有・本夜不补・留待下次在庫夜＝§4 坑位 1）・ACCEPT_LOG 含 **126＋127 各两行**・**25 文件与分支 tip blob 級 byte 一致**（N126 侧 8＋N127 侧 17）＝merge 零改动・backend/tests 一字未動。
5. **防回滚 grep**：词库 **㡯（U+386F）0 命中**（N127 注记注释行も U+386F コードポイント表記）・**食ぶ 词条本体形 0 命中**（`"word": "食ぶ"` 形 0・import 実測不在庫）——**唯一 1 命中＝backend/glossary_lexicon.py 行 242 の N127 注记注释行内の「食ぶ」表記**（N127 生成物そのまま・分支 tip と byte 一致＝本夜の新規混入なし・以後の grep は词条本体形或いは import 実測で判定＝§4 坑位 2）。keep 3 条在庫＋idx lock 全中（**鼓腹撃壌 104・三人虎 116・孟母断機 205**）＋玷く 133・食らう 127 lock ✓・**test_night127 7 条在位**・**README 533 passed＋1529**（1531 残留 0）・**accept_night.py 127 条目在位**（126 无＝報告-only 设计）✓・**REPORT_NIGHT126 §3 在位** ✓。
6. **本夜 5 提交**（b501f4c 心跳＋8d46a89 merge126＋4c44c2a merge127＋576ac20 登记＋本 wrap-up）**未推远程**（origin/master=007ff81・rev-list 超前 **9**＝本夜 5＋N126 两提交＋N127 两提交＝等你手推）。

## 1. 开工核验

- `git checkout master`：HEAD＝**007ff81**（N125 wrap-up）✓・`pytest tests -q`＝**526 passed（19.81s）**✓・已跟踪文件零改动 ✓（untracked は歴夜 eval 産物のみ＝従来どおり触らず）
- origin/master＝**007ff81（rev-list 0/0 実測）**✓・git 身份 user.name=wang・user.email=wang@localhost（設定済み確認）
- **分支核验**：night126-oldaccounts-decision tip＝**d6c9aec（父 7bdfd3f）**・night127-dead-entries-impl tip＝**0f03152（父 d7a03d9）**・merge-base 均 **007ff81** ✓
- **diffstat 実測**（`git diff --stat master...<分支>`＝N125 坑位「预估以実測为准」継承）：
  - N126＝**10 files 2965+**（ACCEPT_LOG +2・REPORT_NIGHT126 +105・SHIFT_LOG +3・eval 6 本・tools/night126_hb.py＋tools/night126_lex_audit.py）・**backend/tests/ROADMAP 未動**・Night 126 ROADMAP 行缺失＝N126 任务書未令＝既知
  - N127＝**27 files 18165+24-**（ACCEPT_LOG +2・README 8 处・REPORT_NIGHT127 +88・ROADMAP +1・SHIFT_LOG +5・glossary_lexicon.py +1−2・test_night127_dead_entries.py 新設 81 行＝7 条＋既存 7 文件追随〔词库计数 6 文件 500→498／1531→1529 置换＋test_night107 注记追記＝凍結归档 lock 実質不動〕・accept_night.py +1＝127 条目・tools/night127_dead_build.py＋night127_hb.py・eval 10 本）＝任务書指摘範囲と逐項一致
- **移交阅读**：REPORT_NIGHT126 §0/§3＋REPORT_NIGHT127 §0/§2/§4（git show 落盘→Read＝eval/night128_read_n126_report.md／night128_read_n127_report.md・CJK console 直出禁）
- **blob 探针**（开工前・eval/night128_blob_probe.py）：SHIFT_LOG base **180809 B**（N126 追加 1173 B＝N126 3 行・N127 追加 2526 B＝N127 5 行・**両側 startswith base＝纯追加**）・ACCEPT_LOG base **15512 B**（N126 追加 170 B＝126 两行・N127 追加 170 B＝127 两行・両側纯追加）・canary LF [800]=243/[807]=63・CRLF 虚拟 [807]=243（N125 実測値と一致＝stable）
- SHIFT_LOG 开工心跳（tools/night128_hb.py＝night127_hb v2 克隆・**HEAD 指定** blob 原字节・v2 追記式・LF 二进制追加 436 B）→ **心跳提交 b501f4c**（N100 坑位①「合并前心跳提交」）

## 2. 合并（两次 --no-ff・順次 N126→N127）

### 2.1 m1＝merge night126-oldaccounts-decision（8d46a89）

- 冲突**预期恰 1 处＝実測恰 1 处**（SHIFT_LOG.md——master 侧心跳提交 b501f4c 只动 SHIFT_LOG＋新工具・ACCEPT_LOG/ROADMAP は master 侧未動＝自動合并）
- **byte-safe union**（tools/night128_merge_log.py m1・assert-only・eval/night128_merge_m1_shift.txt 证据落盘）：
  - 両側 startswith base（base＝007ff81 blob 180809 B）断言 ✓・anchored ids ours={N128} theirs={N126} ✓
  - merged＝base＋theirs（N126 群 3 行 1173 B）＋ours（N128 开工心跳 1 行 436 B）＝**夜序 126<128** ✓
  - **字节账 base 180809＋ours 436＋theirs 1173＋接缝 0＝merged 182418 B** ✓
  - canary：base/merged 両形 LF [800]=243・[807]=63・CRLF 虚拟 [807]=243 ✓
  - 哨兵守恒 N111…N128（18 token・merged==base＋両側追加之和）✓

### 2.2 m2＝merge night127-dead-entries-impl（4c44c2a）

- 冲突**预期恰 2 处＝実測恰 2 处**（SHIFT_LOG.md＋ACCEPT_LOG.md——两分支均在同一尾部追加；ROADMAP.md は N127 のみ触碰＝ours 未動で自動合并＝N123 m2 3 处と異なる＝§4 坑位 3）
- **SHIFT_LOG byte-safe union**（night128_merge_log.py m2・eval/night128_merge_m2_shift.txt）：
  - ours 追加 1609 B＝**m126part 1173 B**（d6c9aec:SHIFT_LOG blob 再構成・startswith 断言＝N123 式）＋rest 436 B（N128）✓・theirs 追加 2526 B（N127 群 5 行）✓・anchored ids ours={N126,N128} theirs={N127} ✓
  - merged＝base＋m126part＋theirs（N127 群）＋rest＝**夜序 126<127<128** ✓（机械并集逆序回避＝N110/N112/N114 教训・**夜序は夜号に依存し時計と無関係＝N117 坑位②**）
  - **字节账 base 180809＋m126part 1173＋theirs 2526＋rest 436＋接缝 0＝merged 184944 B** ✓
  - canary・哨兵守恒同 m1 全对 ✓
- **ACCEPT_LOG byte-safe union**（resolve_pair・eval/night128_merge_m2_acceptlog.txt）：
  - 行锚 b" | 126 | "／b" | 127 | "（base 无此二者・両側追加各 170 B＝各两行）✓
  - merged＝base＋ours（126 两行）＋theirs（127 两行）＝**夜序 126<127** ✓
  - **字节账 base 15512＋ours 170＋theirs 170＋接缝 0＝merged 15852 B** ✓

### 2.3 合後構造核验（eval/night128_postmerge_probe.py・52 項）

- **ROADMAP**：Night 127 行在位 ✓・Night 126 行不在（**既知遗漏**＝§4 坑位 1）✓・merged ROADMAP blob＝N127 tip blob byte 一致（自動合并零改动）✓
- **ACCEPT_LOG**：126 两行＋127 两行在位 ✓
- **blob 級 byte 一致 25 文件**（merge 零改动の実測）：N126 侧 8（REPORT_NIGHT126・tools/night126_ 2 本・eval/night126_ 5 本）＋N127 侧 17（REPORT_NIGHT127・glossary_lexicon.py・README・test_night127・accept_night.py・tools/night127_ 2 本・eval/night127_ 10 本）＋tests 既存 7 文件＝分支 tip と完全一致・**backend/tests 一字未動**
- **防回滚 grep**：词库 㡯（U+386F）0 命中 ✓・食ぶ 词条本体形 0 命中 ✓（唯一 1 命中＝行 242 N127 注记注释行＝§4 坑位 2）・keep 3 条在位（鼓腹撃壌・三人虎・孟母断機）✓・玷く おかす 現値在位 ✓・test_night127 def test_ 7 条 ✓・README 533 passed＋1529・1531 残留 0 ✓・accept_night.py 127 条目在位・126 条目なし＝報告-only 设计 ✓・REPORT_NIGHT126 §3 在位 ✓

## 3. 验证（serial・N119 坑位・長跑 exit code 判定＝N110・最终校验只对 night122 归档）

| 门 | 結果 |
|---|---|
| pytest tests -q | **533 passed（526＋7）**・20.49s・exit 0 |
| 词库（import 実测＝eval/night128_lex_count.py） | **old 207＋extra 291＋extra2 1031＝_ORDERED_ALL 1529** ✓・keep 3 条 idx lock（104/116/205）＋玷く 133・食らう 127 lock 全中 ✓・死条目 2 条不在庫 ✓・find_in_lexicon2 冒烟（収拾す hits=2＝生産路径生存） |
| golden_4000（tools/night128_eval_4000.py・assert-only・不写归档） | **13.453/24/0・sum 53813・vs night122 全行 byte-identical diff 0 行・exit 0** |
| golden_8165（tools/night128_eval_8165.py・同款） | **13.453/30/0・sum 109843・diff 0 行・exit 0** |
| verify（tools/verify_readme_facts.py） | **28/28・exit 0**（README 533 passed 置换済み＝N127 分支带入・動態 pytest 計数一致） |
| accept_night.py 128 试跑 | **FAIL fail=1 skip=0・45.0s**＝repo_clean 1 項（accept_night.py 未提交改动ありの設計行為）・六门既緑 |
| accept_night.py 128 终跑 | **PASS fail=0 skip=0・43.7s・exit 0**（七门全绿＝repo_clean/pytest 533/eval_integrity〔128 登記済み真跑〕/rule_regression/engine_smoke/perf_envelope/order_rate） |

- **出力零影響の実測**＝N126 報告-only（backend blob 級 diff 0）＋N127 死条目 2 条削除（golden_8165 语形 0 命中ずみ＝N126 audit #5 再実測）→ 両 golden 口径 vs night122 归档 **diff 0 行・byte-identical**＝合并計画外变差 0。
- NIGHT_ARTIFACTS＝**128 登記**（`128: ["night122_results_4000.json"]`・归档源維持＝N112/N114/N117/N120/N123/N125 先例）→ eval_integrity が真跑（skip=0 の根拠）。**126 不登记**＝報告-only N98/N102/N103/N106/N109/N113/N115/N118/N121/N124 先例。
- 両 accept 試跑/终跑とも **eval/accept_night_128.json は终跑値で上書き**＝N126/N127 先例どおり final のみ残置。**両行とも ACCEPT_LOG 残置**＝N100/N104/N109/N113/N116/N117/N119/N120/N121/N122/N124/N125/N126/N127 先例。

## 4. 坑位（本夜発生＋継承運用）

1. **Night 126 ROADMAP 行缺失＝既知遗漏（本夜不补）**：N126 任务書未令写 ROADMAP 行（N121 先例では在庫/决策夜も行を書いた歴史あり）＝N126 分支・本合并後 master も Night 126 行なし。本夜は「合後实测 ROADMAP 含 Night 127 行」のみ達成・**126 行は下次在庫夜で補う**（任務書 §2 指示どおり本節注记・backend/词库/golden expected/tests/拍板表正文には無関係）。
2. **防回滚 grep「食ぶ 0 命中」の字面 vs 実体**：词条本体は 0 命中（`"word": "食ぶ"` 形 0・import 実測不在庫）だが、backend/glossary_lexicon.py 行 242 の N127 注记注释行「# N127 拍板实施：死条目 2 条削除（U+386F・食ぶ）→ 本体 old 209→207・全体 498（REPORT_NIGHT127 §2・tools/night127_dead_build.py 生成）」が「食ぶ」を 1 命中させる（N127 生成物そのまま・分支 tip と byte 一致＝**本夜の新規混入なし**）。㡯 は注记行も U+386F コードポイント表記のため全文件 0 命中。**以後の grep 防回滚は词条本体形（`"word": "食ぶ"`）または import 実測で判定**（歴史注记行を消す＝歴史記録改変であってはならない）。
3. **m2 は 3 ファイル衝突でなく 2 ファイル衝突が正**：N123 m2（SHIFT_LOG/ROADMAP/ACCEPT_LOG 3 处）と異なり、N128 m2 は ROADMAP が ours 未動（心跳提交＋m1 とも ROADMAP に触れない）のため**自動合并＝衝突恰 2 处**。合後 merged ROADMAP blob＝N127 tip blob byte 一致で零改动を実測担保（自動合并を盲信せず blob 比对）。
4. 継承坑位運用：CJK は落盘→Read（console 直出禁）・SHIFT_LOG v2 追記式＋blob HEAD 指定（N122 坑位①／N121 坑位③）・長跑 exit code 判定（N110）・pytest と真跑 serial（N119）・diffstat 予估は git diff --stat 実測を优先（N125 坑位）・字形裸書き回避（生成文 U+7232 非含有・工具/スクリプト内稀有字はコードポイントエスケープ＝N124/N126/N127 継承）・merge 後 Edit 前に再 Read（N123 坑位＝accept_night.py 登记编辑前に再読済み）・夜序は夜号に依存し時計と無関係（N117 坑位②）。
