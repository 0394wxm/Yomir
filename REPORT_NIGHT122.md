# REPORT_NIGHT122 — 毋系 follow entry 実施夜（ZCode 单会话・night122-mukei-impl 未合未推）

执行者：ZCode（单会话）。任务书：N121 §3.4 選肢①破線実施（ユーザー 2026-11-29 点选・follow 変体・毋系单做・item 8 combo 禁碰）。破线＝収録線 N69 Δ≤−0.001 のみを毋系限定で撤廃・**0 変差硬门不破**。分支 night122-mukei-impl 自 master 596b8c1。基线＝night119 归档（4000 13.454/24/0 sum 53817・8165 13.454/30/0 sum 109849）。

## 0. 结论（先说）

1. **毋系 follow entry 収録完成・全验收 PASS**：`GUARD_FOLLOWUP_RULES` 第 2 entry 1 行＝`("ことなき", ("毋",), {"吾": "こと毋かれ"}, "こと毋き")`・莫 entry の後に追加。関数本体 `_guard_followup_sites`/`style_guard_followup`・chain 呼び出し・`GUARD_FOLLOWUP_TOKEN_RE`（ことなき 既含）・`GUARD_FOLLOWUP_LONGER_WORDS`（ことなき: () 既存）は既存共用で**一字不変**・**backend/main.py 零改动実測**（git diff --stat backend/＝kundoku_rules.py +11−2 のみ）。
2. **真跑双口径＝N121 §3.3 回帰预期逐位命中（変差 0）**：golden_4000 **13.454→13.453/24/0 sum 53817→53813（Δ−4）**・vs night119 diff 恰 3 行（ichijicho-1 15→13・shindoku-1 32→31・daigaku06-1 12→11・**rongo1125-1 は 4000 外**）・其余 3997 行 byte-identical・exit 0。golden_8165 **13.454→13.453/30/0 sum 109849→109843（Δ−6）**・diff 恰 4 行（＋rongo1125-1 33→31）・其余 8161 行 byte-identical・exit 0。計画外 0・欠落 0・exact 24/30 不変。**毋系実現値＝Δ−6 字/8165（−0.000735）・Δ−4 字/4000**＝N121 §2(e) follow 変体実測（−2 字上乗せ×2 吾行）の実装再現・per-row uniform 非劣。
3. **pytest 526 passed（519+7）**：`tests/test_night122_mukei.py` 7 条新設（正例 4 行実文・guard 反例・対位 fail_safe・吾/自判別表・site 4 lock・冪等・zero-touch）＋`tests/test_night111_followmap.py` 毋系不発火 lock update（**链序 lock は style_guard_followup 1 呼び出しのまま不変**）。
4. **verify 28/28 exit 0**：归档源 night119→**night122** 切替＋N122 新检查 1 条「N122 で毋系 follow entry（ことなき guard 毋・follow_map 1 字・default こと毋き）を収録（4 行改写・変差 0・**d 13/31/31/11**＝ichijicho-1/rongo1125-1/shindoku-1/daigaku06-1）」＝d 値归档実測取得（rongo1125-1 は 4000 外＝night122_results_8165.json から）。
5. **accept 122**：試跑 FAIL＝repo_clean 1 項のみ（設計行為・43.4s・六门既緑＝pytest 526/eval_integrity〔NIGHT_ARTIFACTS[122] 登記済み〕/rule_regression/engine_smoke/perf_envelope/order_rate）→主提交後終跑 **PASS fail=0 skip=0**（FAIL/PASS 両行 ACCEPT_LOG 残置＝N100/N104/N109/N113/N116/N117/N119 先例）。
6. **毋系状態＝在庫→已実施（N122）**・拍板表正文未動（更新归在庫夜）。**item 8 per-guard combo（b1/b2）は在庫のまま＝禁碰遵守**。破線の実態＝収録線撤廃（−0.000735 は線の 74%・N119 項 7 同框）で API 契約・词库 1531・golden expected・detect_text_type は全部不変。

## 1. 开工核验

- `git checkout -b night122-mukei-impl master` ✓（HEAD＝master＝**596b8c1**・git 身份 wang 実測）
- `pytest tests -q`＝**519 passed**（26.50s）✓・已跟踪文件零改动 ✓（untracked は歴夜の eval キャッシュ/ocr_samples のみ＝従来どおり触らず）
- origin/master＝**596b8c1**（**rev-list 双向 0 実測**）✓
- SHIFT_LOG 开工心跳＝N120/N121 定形（**HEAD 指定** blob 原字节→LF 写回→追加・行形式「YYYY-MM-DD HH:MM N122 …」＝N114 形）
- 移交阅读：REPORT_NIGHT121 §2/§3（`git show night121-mukei-decision:REPORT_NIGHT121.md` 落盘→Read・CJK console 直出禁）＋REPORT_NIGHT111（follow_map 機構・§7-5「entry 追設時は token 族の再確定」）＋backend/kundoku_rules.py 莫 entry（模板）読済
- N121 §3.3 allowlist 確認済み＝kundoku_rules 第 2 entry 1 行＋test_night111 lock update＋新 test＋README 数字行＋verify 27→28＋NIGHT_ARTIFACTS 登記・backend/main.py 零改动
- U+7232 字形防护＝本夜対象 4 行（ichijicho-1/rongo1125-1/shindoku-1/daigaku06-1）は 爲 非含有＝生成文に裸字形なし・報告/sim/commit 文はコードポイント併記方針を継承

## 2. 实施（backend/kundoku_rules.py 主改＋tests）

- **第 2 entry**＝`("ことなき", ("毋",), {"吾": "こと毋かれ"}, "こと毋き")`・莫 entry の直後に追加（diff +11−2＝entry＋注释更新：禁区コメントの毋系句を「N122 で収録」に更新・「本機構は guard 莫 行にしか届かない」の陳朽句を整理）
- **判別字意味論**（N121 §2(e) site 解剖の実装）＝白文 毋 直後 1 字（後继字）で分岐：**吾（毋かれ组）**→こと毋かれ（ichijicho-1/rongo1125-1・−2 字上乗せ）／**自（毋き组）**→follow_map 外＝default こと毋き（shindoku-1/daigaku06-1）・**完全分離・衝突 0**
- **莫＋毋 併存行の順序保証**＝莫 entry は ことなき を必ず全消費（follow でも fail_safe 全置換でも）するため、併存行では 毋 entry 不発火（合成行「莫之毋」→こと莫き・「莫吾毋」→こと莫からん＝**tests 実測断言**）
- **fallback 構造保証**＝対位失敗（token 数≠毋 数）→default こと毋き全置換・表外後继字/文末後继字→default＝発火不増・変差不増（N106 §1.3 第 3 条）＝tests fail_safe 断言（token 2×毋 1・毋 2×token 1 の両向）
- **tests/test_night122_mukei.py 7 条**：①正例 4 行実文（night119_results_8165 archive の got/exp/hb byte コピー・d0 15/33/32/12→d1 **13/31/31/11** lock・吾行は こと毋かれ／自行は こと毋き 含有断言）②guard 反例（白文非毋不発火・莫 のみ行は 莫 entry 処理・**莫＋毋 併存行は 莫 entry 先処理**）③対位 fail_safe（default 全置換・mode/site 断言）④吾/自判別表（表外 佐/哉・文末 君毋 →default）⑤site 4 lock（`_guard_followup_sites` 明細＝hb_pos **8/25/7/7**・follow 吾/吾/自/自・mode=follow 4 行・fail_safe 0＝N121 §2(e) 逐位）⑥冪等（4 行＋合成行・repl に ことなき 非含有）⑦zero-touch（非毋行・禁区族 token RE 外〔ことなく/なきか/ことなかれ/なかれ〕・TOKEN_RE/LONGER_WORDS 共用不変）
- **tests/test_night111_followmap.py update（3 处）**：structure（1 条→**2 条**＋entry 2 断言＋毋 新旧変異なし＋冪等構造全 entry 化）・毋系不発火 lock→**発火 lock**（test_followmap_bokei_rows_untouched→test_followmap_bokei_rows_fire_n122＝ichijicho-1 行型 吾→こと毋かれ・ことなかれ 行は不発火維持・欺→default こと毋き）・failsafe 反例 hb「毋勿之」→「勿之」（莫 entry の意図を保持・毋 入り対位は test_night122_mukei で lock）
- 链序 lock 不変＝`style_guard_followup` は chain 尾 1 呼び出しのまま（test_followmap_chain_order_unchanged 未触で全緑）

## 3. 验证＋毋系状態

- **pytest 526 passed**（519+7・21.60s）＝eval/night122_pytest_base.txt（519 baseline）＋eval/night122_pytest_full.txt（526）
- **golden_4000 13.453／24／0（sum 53817→53813・Δ−4）**・219s exit 0＝vs night119 diff 恰 3 行（ichijicho-1 15→13・shindoku-1 32→31・daigaku06-1 12→11・rongo1125-1 は 4000 外）・其余 3997 行 byte-identical（tools/night122_eval_4000.py・eval/night122_eval_4000_run.txt・新归档 eval/night122_results_4000.json）
- **golden_8165 13.453／30／0（sum 109849→109843・Δ−6）**・約5分 exit 0＝diff 恰 4 行（＋rongo1125-1 33→31）・其余 8161 行 byte-identical（tools/night122_eval_8165.py・eval/night122_eval_8165_run.txt・新归档 eval/night122_results_8165.json）
- **verify 28/28 exit 0**（tools/verify_readme_facts.py・eval/night122_verify.txt）＝归档源切替＋N122 新检查 d 13/31/31/11 归档実測取得・SHINJITAI 275・Rule 各条数不変・pytest collect 526・night122 归档 24/13.453
- **词库 1531 不動**・golden expected 不動・**night119 归档読み専用未触**（byte-identical gate で消費のみ）・N121 §3.3 回帰预期逐位命中（変差 0・exact 24/30 不変・計画外 0 欠落 0）
- **accept 122**：試跑 FAIL＝repo_clean 1 項のみ（43.4s・六门既緑・FAIL 行 ACCEPT_LOG 残置 12:43）→主提交後終跑 **PASS fail=0 skip=0**（両行 ACCEPT_LOG 残置＝N119 先例・final json＝eval/accept_night_122.json）
- **毋系状態＝在庫→已実施（N122）**：実現値 Δ−6 字/8165（−0.000735）・Δ−4 字/4000（follow 変体）＝N121 §3.4 選肢①の収益欄実現。**拍板表正文未動**（REPORT_NIGHT113 §3 のまま・表の在庫→已実施更新は在庫夜）・**item 8 combo（b1/b2）は在庫維持**（−0.000367 は線未達のまま・別拍板）
- 禁碰区自查：backend/main.py diff 0・词库・golden expected・detect_text_type・API 契約（response schema/text_type/note/hakubun）・night119_results_*.json・REPORT_NIGHT98〜121・night106–121 分支＝全部未動・eval 出力は未跟踪新ファイル＋新归档 2 本のみ

## 4. 坑位

1. **心跳工具 v1 盲写 blob＝未提交の先行心跳行を抹消**：v1 は毎回 `blob 原字节写回→追加` で、**コミット前に複数心跳を積むと先行行が消える**（進度心跳で開工行が消えた・`git diff +1 行`で検出）。v2 修正＝working 先頭が blob と一致する場合は**追記のみ**（未提交先行行を保持）・checkout 直後の CRLF 重写時のみ blob 写回（N120 定形の正確な意味＝「blob 原字节で規範化してから追加」であって「毎回 blob で上書き」ではない）＋回插スクリプト（eval/night122_hb_repair.py）で開工行を**原時刻 12:24 で復元**（開工→進度の行順維持・prefix 不変 assert）。
2. **進度/收工心跳の blob 取得は HEAD 指定**（N121 坑位③継承＝master 指定は開工心跳が未提交の間しか等価でない・HEAD blob 断言で追加順序を保証）。
3. TestClient INFO ログ洪水＝run log は grep 判定＋**exit code 判定**（N118/N121 継承）・pytest と真跑 serial（N119 坑位継承・本夜は 4000→8165 直列）。
4. README 大行編集は**小片段置換**（N119 坑位継承＝新旧字形 slip 回避・本夜は 6 編集とも小片段）。
5. N121 坑位継承：gate 報文 eager 評価（%s 数）・JSON dump set/tuple 键禁・CJK console redirect は落盘＋Read・PowerShell 5.1 `&&` 禁。U+7232 字形防护＝転記は archive byte コピー（本夜対象行は 爲 非含有）。
