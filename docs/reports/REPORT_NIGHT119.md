# REPORT_NIGHT119 — 項 7 Rule V 实施夜（嗟や→嗟乎・収録線破线拍板済み・ZCode 单会话）

## 0. 结论（先说）

1. **項 7 已实施（N119）**：ユーザー 2026-11-28 点选 N118 §3.4 選肢①（破线実施・執行者推奨肢）に従い、**Rule V（嗟や→嗟乎・guard 嗟・かな→漢字第 17 系列・1 語）** を backend/kundoku_rules.py へ収録。実装＝**V_KANA_TO_KANJI 1 条＋V_LONGER_WORDS 空壳＋style_kana_to_kanji_v＋style_fix_with_hakubun 链 1 行（U と N111 機構の間）**＝**+48 行のみ・backend/main.py 零改动**（規則链は kundoku_rules 内で完結＝N111 先例）。拍板が破るのは**収録線（N69 Δ≤−0.001）を項 7 限定で撤廃する個別拍板**のみで、回帰は**変差 0 のまま**（N118 §0.5 の通り）。
2. **双口径真跑＝N118 §3.3 回帰预期の逐位命中**：golden_4000 **13.455→13.454／exact 24 不変／error 0／sum 53820→53817（Δ−3）**、golden_8165 **13.454 維持／exact 30 不変／error 0／sum 109852→109849（Δ−3）**、**vs night116 diff 恰 3 行（enjaku-3 12→11・shiwaonore-2 51→50・shika-1 77→76・両口径同一集合・計画外 0・欠落 0・其余 3997/8162 行 byte-identical）**。実現値＝**Δ−3 字／4000（−0.001）・Δ−3 字／8165（−0.000367）**＝N113→N118 4 夜分の sim 記録（3 改写 3 改善 0 変差）を実跑で再確認。
3. **pytest 519 passed（511＋8）**：tests/test_night119_rule_v.py 新設 8 条（正例 3 行型・guard 反例＋空白文発火・ENGINE 後処理位置ロック・禁区不復活・構造ロック（SHINJITAI 非在含む）・链序ロック 19 個・幂等／现代句／echo・**归档ロック（night119_results_4000.json・3 行 d 11/50/76）**）＋tests/test_night111_followmap.py 链序断言 **18→19**（V を U 直後・機構前に挿入）。
4. **verify 27/27 exit 0**：归档源 night116→night119 切替＋**新检查 1 条（「N119 で Rule V（嗟や→嗟乎・guard 嗟）を収録（3 行改写・変差 0・d 11/50/76＝enjaku-3/shiwaonore-2/shika-1）」＝d 值は night119 归档から実測取得）**＝N107/N111 先例同款の実施伴随。README header＋数字行（519 passed・13.454/24・13.454/30・N119 口径）同更新。
5. **NIGHT_ARTIFACTS[119] 登记**（`["night119_results_4000.json"]`・新归档 2 本＝4000/8165 を tracking・118 不登记＝報告-only N98/N102/N103/N106/N109/N113/N115 先例）。accept 119＝**试跑 FAIL（repo_clean 1 項設計行為）→主提交後终跑 PASS fail=0 skip=0**（FAIL/PASS 两行とも ACCEPT_LOG に残す＝N100/N104/N109/N113/N116/N117 先例）。
6. **禁碰区遵守実測**：backend/main.py（diff 0）・R 表＋tests/test_night94_rule_r.py 两锁（:87 拒案不复活・:130 len==1 構造ロック）・其余規則 A〜U・detect_text_type・词库（1531）・golden expected・REPORT_NIGHT98/109/113/115/116/117/118・night106–118 分支＝全部未動（`git diff --stat`＝allowlist 6 文件のみ）。
7. **項 7 の状態更新＝在庫→已実施（N119）**。拍板表（REPORT_NIGHT113 §3）の**正文更新は在庫夜**（本夜不触＝N113/N109 型。本報告 §3 に状態記録）。分支 night119-item7-impl 两提交（主＝本報告所在・wrap-up＝ACCEPT_LOG PASS 行＋accept_night_119.json final＋收工心跳）、**未合 master・未推远程**（合流夜で N118 決策分支と順次合流＝N108 先例・その後ユーザー手推）。

## 1. 开工核验

- `git checkout -b night119-item7-impl master` ✓（分支 night119-item7-impl・自 master 分出）
- HEAD＝master＝**e6f01d0**（N117 wrap-up）✓・`pytest tests -q`＝**511 passed**（43.31s）✓・已跟踪文件零改动 ✓（untracked は歴夜 eval 産物のみ）
- origin/master＝**e6f01d0**（**rev-list 双向 0 実測**）✓
- 移交阅读：**REPORT_NIGHT118 §2（重測）／§3（形態判定・allowlist・回帰预期）**＋Rule U 実装（kundoku_rules.py 1078–1106＝テンプレ）＋tests/test_night104_rule_u.py（V 锁のテンプレ）読済
- SHIFT_LOG.md 开工心跳 **23:11** 追加（**LF 二进制追加**・追加バイトに \r 非在 assert＝N117 坑位④・行形式「YYYY-MM-DD HH:MM N119 …」＝N114 形＝N117 坑位①）
- 爲 (U+7232) 字形防护：shiwaonore-2 行型の白文断言文字列は N118 報告 dump（`git show night118-item7-decision:REPORT_NIGHT118.md`）からの転記＋**テストファイルへの U+7232 実在をコードポイント实测で確認**（`any(ord(c)==0x7232)`＝True・手打ち slip なし）

## 2. 实施（backend/kundoku_rules.py のみ・+48 行）

| 要素 | 内容 | 出典 |
|---|---|---|
| V_KANA_TO_KANJI | `("嗟や", "嗟乎", ("嗟",))` 1 条 | N118 §3.2 (a)・N94 在庫（項 7） |
| V_LONGER_WORDS | `{"嗟や": ()}` 空壳（実測語料内後続成形語なし＝guard miss 0・got_嗟や 3 行は全部発火で消費） | N118 §3.2・U_LONGER_WORDS 同款構造 |
| style_kana_to_kanji_v | T/U 同構（hb 正規化＋guard containment＋_replace_word_boundary）・docstring に N118 実測を記す | N104 テンプレ |
| 链 1 行 | `t = style_kana_to_kanji_v(t, hakubun)   # N119 Rule V（項 7 嗟や→嗟乎・拍板夜）`＝**U 行の直後・style_guard_followup の前**（字母規則世代の慣例位置＝N99 T／N104 U 先例） | N118 §3.3 |
| 随伴 tests | test_night119_rule_v.py 新設 8 条＋test_night111_followmap.py 链序 18→19（计数注释 18 個→19 個 同步） | N118 §0.4 |

- **repl 嗟乎 は定形歎詞**＝follow_map 不設（N118 §3.2 (c) 不適判定の通り）・構造冪等＝repl に 嗟や 非含有（再発火なし）。
- **guard 嗟／鍵字 嗟・乎・や は SHINJITAI_MAP 両方向に無し**（新旧変異なし＝normalize_shinjitai で不変）＝tests で assert（N118 H 门実測の実装側再確認）。
- **R 表两锁不触**：嗟や→嗟乎 は新規則系列 Rule V の新函数で実装（既有条目を持たない＝(b) 不適の通り）・tests/test_night94_rule_r.py は 1 字も変えず全 13 条が緑（519 に含まれる）。

## 3. 验证＋項 7 状态

### 3.1 回帰门（四门全绿）

| 门 | 結果 |
|---|---|
| pytest | **519 passed**（511＋8・full run exit 0・--collect-only も 519） |
| golden_4000 | **13.454／exact 24／error 0・sum 53817（53820→53817・Δ−3）**・vs night116 **diff 恰 3 行**（enjaku-3 12→11・shiwaonore-2 51→50・shika-1 77→76）・其余 3997 行 byte-identical・exit 0（tools/night119_eval_4000.py・TestClient 全链真跑・marks 104/158/195s→約 4 分） |
| golden_8165 | **13.454 維持／exact 30／error 0・sum 109849（109852→109849・Δ−3）**・vs night116 **diff 恰 3 行（4000 と同一集合）**・其余 8162 行 byte-identical・exit 0（tools/night119_eval_8165.py・marks 95…441s→約 8 分） |
| verify | **27/27 exit 0**（26→27：归档源切替＋N119 新检查 1 条） |

- **両口径の diff 集合が同一**＝N118 §2(b)「実施時の回帰変化は両口径に同時出現」予測の実跑命中。4000 口径は avgDist 13.455→13.454 が動き・8165 口径は avg 表示位不変（sum のみ −3）＝予測通り。
- **新归档 2 本**（eval/night119_results_4000.json・night119_results_8165.json）を書き出し（summary に changed_ids_vs_n116／changed_d_vs_n116 を記録）・**night116_results_*.json は読み専用**（byte-identical gate の消費のみ・禁覆写遵守実測）。失败時は归档不書き出し（EXIT 2 設計）。
- 词库 **1531 不動**（glossary_lexicon*.py diff 0）・golden expected・detect_text_type 不変・API 契約不触碰（response schema・text_type/note/hakubun 字段不変・kakikudashi 内容の 3 行変化＝预期改写そのもの）。

### 3.2 項 7 状态（拍板表は在庫夜更新）

- **項 7（嗟や→嗟乎）：在庫→已実施（N119）**。実現値＝**Δ−3 字／4000（13.455→13.454・−0.001）・Δ−3 字／8165（sum 109852→109849・−0.000367）**・3 改写 3 改善 0 変差・幂等 bad 0・guard miss 0。
- 収録根拠＝ユーザー 2026-11-28 点选 **N118 §3.4 選肢①（破线実施）**：0 変差・3/3 改善・幂等・**N94→N109→N113→N118 の 4 夜 byte 稳定**（本夜実跑が 5 層目の確認）・非 scan scramble patch（歎詞データ類＝収録線の設計目的に抵触しない）・N113 §3 項 7 収録条件「収録線撤廃（ユーザー拍板）」の該当肢。
- 拍板表（REPORT_NIGHT113 §3）の**正文は本夜未動**（項 7 行の「在庫」表記更新は在庫夜で実施＝N114/N116 先例の「拍板表正文未動（更新归在庫夜）」）。

## 4. 工具与产物

- `tools/night119_eval_4000.py`／`night119_eval_8165.py`（TestClient 全链真跑＋3 行 diff gate＋新归档書き出し・night117 クロン同款・**失败時归档不書き出し**）＋ `eval/night119_results_4000.json`・`eval/night119_results_8165.json`（新归档・tracking）＋ `eval/night119_eval_4000_run.txt`・`eval/night119_eval_8165_run.txt`（run log・exit code 記録）
- `tests/test_night119_rule_v.py`（V 锁 8 条）＋ `tests/test_night111_followmap.py`（链序 19 個）＋ `tools/verify_readme_facts.py`（归档源切替＋N119 新检查）＋ `tools/accept_night.py`（NIGHT_ARTIFACTS 119 登记）＋ `tools/night119_hb.py`（SHIFT_LOG 心跳工具・LF 追加 assert 付き）
- `eval/night119_pytest_start.txt`（开工 511）・`eval/night119_pytest_full.txt`（实施後 519）・`eval/night119_verify.txt`（27/27）・`eval/accept_night_119.json`（accept final＝wrap-up 提交）
- README.md（header＝実施链・起点 e6f01d0＋数字行：519 passed・13.454/24・13.454/30・N119 口径 3 行＋ルールチェーン行 Rule V 追加）・ROADMAP.md（末尾 Night 119 行＝N113/N116 形式）・SHIFT_LOG.md 心跳（开工 23:11＋進度 23:32＋收工・LF 追加維持）・ACCEPT_LOG.md（FAIL/PASS 两行とも残す）
- 禁碰区遵守：backend/main.py（diff 0 実測）・词库・golden expected・tests/test_night94_rule_r.py（R 表两锁）・REPORT_NIGHT98/109/113/115/116/117/118・night106–118 分支＝全部未動
- eval 出力は未跟踪新ファイル＋新归档 2 本のみ（既跟踪归档 night116_results_*.json は読み専用＝byte-identical gate で消費・禁覆写遵守）

## 5. 坑位（本夜観測＋継承運用）

1. **README 大行の手編集は新旧字形 slip の温床**（Rule L guard 爲/為 の 1 文字差异で Edit 不一致 1 回）——大行は**小片段置換**に切り替えて解決（本夜の運用形・行全体手打ちは禁止）。
2. **pytest と 8165 真跑の並行実行で pytest が 43s→112s に伸びる**（CPU 争奪）——exit code 判定には無影響だが、perf 記録を比較する時は直列実行が安全。
3. **guard_forms は模块機構ではなく注释語彙**（T/U の docstring・verify needle の言及のみ）——「guard_forms 并查＝同形」の実装側対応は SHINJITAI_MAP 非在 assert で賄う（N118 H 门の本夜運用形）。
4. **歴夜報告は分支上にしか無い**（REPORT_NIGHT118 は night118-item7-decision 分支の blob）——`git show <branch>:<file>` 落盘→Read で読む（console 直出ししない＝CJK 坑）。
5. 継承坑位（N115/N116/N117/N118）：seg=defaultdict(float)（direct 層呼び出し時のみ・本夜は使わず）・normalize_shinjitai 自挂・JSON dump に set/tuple 键禁（键先转 str）・CJK console redirect は mojibake＝UTF-8 落盘＋exit code 判定・多行 python -c 禁・lev 纯 Python 回退・長跑は exit code 判定（N110）・SHIFT_LOG は **LF 追加**（N117 坑位④）・心跳行形式「YYYY-MM-DD HH:MM N119 …」＝N114 形（N117 坑位①）・PowerShell 5.1 `&&` 禁（Git Bash 使用）・`from backend.main import ENGINE` は TestClient with ブロック後（本夜の eval 工具は app 直接 import＝night117 同款で回避）。
6. **歎詞データ増強（engine 辞書・site-packages）は本リポジトリ外の別工程**＝本夜不触（N118 §3.1 の通り・Rule V は ENGINE 出力後処理として収録）。

## 6. 验收

- 回帰门（四门）：pytest **519 passed**・golden_4000 **13.454/24/0 sum 53817 diff 恰 3 行 exit 0**・golden_8165 **13.454/30/0 sum 109849 diff 恰 3 行 exit 0**・verify **27/27 exit 0**・词库 **1531 不動**
- accept 119：提交前试跑 FAIL＝repo_clean 1 項設計行為（FAIL 行も ACCEPT_LOG に残す＝先例）→ 主提交後终跑 **PASS fail=0 skip=0**（NIGHT_ARTIFACTS[119] 登记済み＝eval_integrity 実检查）
- 分支 night119-item7-impl 两提交：主提交＝本报告所在提交＋wrap-up＝次提交（ACCEPT_LOG PASS 行＋eval/accept_night_119.json final＋SHIFT_LOG 收工心跳）・**未合 master・未推远程**・master e6f01d0 未動
- 項 7 状態＝**在庫→已実施（N119）**（拍板表正文更新は在庫夜）・合流夜で N118 決策分支と順次合流（N108 先例）＝その後ユーザー手推
