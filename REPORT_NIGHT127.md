# REPORT_NIGHT127 — 旧账拍板实施夜（死条目 2 条削除・N122 実施夜先例・ZCode 单会话）

执行者：ZCode（单会话）。任务书：旧账拍板实施夜＝执行用户 2026-11-29 对 REPORT_NIGHT126 §3 拍板表的决定——**全按推奨**。唯一词库改动＝#5 删死条目 2 条（㡯〔U+386F〕・食ぶ），其余 7 组＝无改动（認める／维持排除／维持现状／关闭／定案均不改代码不改词库）。禁 OCR、禁 guwenbert、禁 eval 以外网络（本夜完全离线）。分支 night127-dead-entries-impl 自 master 007ff81 分出。

## 0. 结论（先说）

1. **本夜＝拍板实施夜・全验收 PASS**：REPORT_NIGHT126 §3 拍板表 8 组の拍板（2026-11-29・全按推奨）を实施。词库改动は **#5 死条目 2 条削除のみ**——㡯（U+386F・old idx 127・とこ）・食ぶ（old idx 129・くらう）＝读法双无拠（辞書も语料 ruby もない）＋golden_8165 语形 0 命中（N126 audit #5 再実測ずみ）。**词库 1531 → 1529**（old 209→207・extra 291 不動・extra2 1031 不動＝_ORDERED_ALL 1529）。
2. **実施路径＝N79 build 工具链（decisions 底稿＋重建）の削除版**：底稿 **eval/night127_decisions_dead.json**（delete 2・keep 3〔鼓腹撃壌/三人虎/孟母断機〕＋玷く lock）＋工具 **tools/night127_dead_build.py**（N79 build 方法論の削除版・機械 gate 群＋バイト精密生成）→ **PASS fails=0 exit 0**。生成物 diff＝backend/glossary_lexicon.py **numstat +1−2**（対象 2 行削除＋D3 注释行次の N127 注记 1 行・CRLF 保持のバイト手術＝diff 汚染 0）。本体词库以外（extra/extra2/golden expected）＝不触碰。
3. **验证全绿（serial・N119 坑位・長跑 exit code 判定＝N110）**：pytest tests -q＝**533 passed（526＋7・20.26s）**exit 0・golden_4000＝**13.453/24/0 sum 53813・vs night122 全行 byte-identical diff 0 行 exit 0**・golden_8165＝**13.453/30/0 sum 109843・diff 0 行 exit 0**（tools/night125_eval_*.py assert-only 复用・不写归档・N124/N126 先例）＝删除 2 条は语料 0 命中で**出力零影響の実測成立**・verify＝**28/28 exit 0**。
4. **accept 127＝试跑 FAIL（repo_clean 1 項＝設計行為・45.0s fail=1 skip=0）→ 终跑 PASS fail=0 skip=0（43.3s・七门全绿）**（両行とも ACCEPT_LOG 残置＝N100/N104/N109/N113/N116/N117/N119/N120/N121/N122/N124/N125 先例）。skip=0＝NIGHT_ARTIFACTS[127] 登記済み（night122_results_4000.json・归档源维持＝N112/N114/N117/N120/N123/N125 先例）。
5. **分支 night127-dead-entries-impl 两提交（主 d7a03d9＋wrap-up）未合 master・未推远程**（origin/master=007ff81・rev-list 超前 2＝等你手推）。合并夜で N126（拍板决策夜）と順次合流＝N108/N120 先例。

## 1. 开工核验

- `git checkout master`：HEAD＝**007ff81**（N125 wrap-up）✓・`pytest tests -q`＝**526 passed（21.25s）**✓・已跟踪文件零改动 ✓（untracked は歴夜 eval 産物のみ＝従来どおり触らず）
- origin/master＝**007ff81（rev-list 0/0 実測）**✓・git 身份 user.name=wang・user.email=wang@localhost（設定済み確認）
- 分支 **night127-dead-entries-impl** 自 master 分出 ✓
- SHIFT_LOG.md 开工心跳 **22:57**・進度心跳 **23:06/23:17** 追加（tools/night127_hb.py＝night126_hb v2 克隆・**HEAD 指定** blob 原字节・v2 追記式＝N122 坑位①修正継承・行形式「YYYY-MM-DD HH:MM N127 …」＝N114 形・checkout 直後の CRLF 写回＝N120 定形）
- 移交阅读：**REPORT_NIGHT126 §2/§3**（拍板表 8 组＋推奨理由）＋**REPORT_NIGHT76 §3.3**（死条目原文・处置建议）＋tools/night126_lex_audit.py（S3 gate 同式・#5 語料 0 命中再実測式）＋tools/night126_hb.py（心跳 v2 定形）——全部 git show 落盘→Read＝eval/night127_read_*.（CJK console 直出禁・N124 先例）
- 逆点调查（实施前）：tests 侧词库数断言＝test_night75/77/89 `len(GLOSSARY_LEXICON)==500`・test_night79/80/82 `N_BASE==500`＋`==1531`・test_night107 `sim["lexicon"]["ordered_all"]==1531`（**凍結归档値**＝後述坑位②）・backend 侧位置参照＝**0 件**（GLOSSARY_LEXICON[...] の直接 indexing は tests にも backend にも無し＝删除による idx 前倒しは安全）・verify 28 检查项＝词库数非检查（README 1531 は verify 非対象だが pytest 計数は動態期待）
- U+7232 字形防护：生成文（報告・commit 文・ROADMAP 行）は字形裸書き禁止＝U+7232 非含有・工具/test ソース内 㡯＝`\u386f` エスケープ（N126 audit 先例）・生成した lexicon 注记行は `U+386F` コードポイント表記（生成後ファイルの U+386F 残留 0 gate 在り）

## 2. 实施（拍板表 8 组执行结果＋工具链实际路径）

### 2.1 拍板表 8 组执行结果（REPORT_NIGHT126 §3 → 本夜）

| # | 组 | 拍板（全按推奨） | 本夜执行 |
|---|---|---|---|
| 1 | N79 同語彙 3＋Wikipedia 8 | 認める | **无改动**——11 条在庫維持（build tool が 11 条に触れない構造＝底稿対象外） |
| 2 | N80 Wikipedia-only 4 | 维持排除 | **无改动**——night80_excluded.json 群そのまま |
| 3 | N82 Wikipedia-only 20 | 维持排除 | **无改动**——night82_excluded.json 群そのまま |
| 4 | N89 Wikipedia-only 10＋専門辞書 18 語 | 维持排除／维持不许可 | **无改动**——night89_excluded.json 群そのまま |
| 5 | 死条目 5 | 区分：㡯・食ぶ 削除／他 3 保持 | **删 2 条实施**（§2.2）＋鼓腹撃壌（104）・三人虎（116）・孟母断機（207）＝一字不動 gate で锁 |
| 6 | 玷く（idx 135） | 维持现状 | **无改动**——おかす 現値維持・新 idx 133 lock（test_night127 #7 条＝#6 维持锁） |
| 7 | 活用形展开 | 不引入（关闭） | **无改动**——機構未実施のまま＝在庫帳から消える（关闭） |
| 8 | N77 §5 六处 | 定案（按处理记录） | **无改动**——現値＝N77 §1.1 修後値のまま（test_night77 断言固定・不触碰） |

词库影響実測＝**±2 のみ（#5）**・其余 7 组 ±0（拍板表 §3 の词库影響列どおり）。

### 2.2 #5 工具链实际路径（N79 build 同式・报告 §2 指定义務）

- **底稿＝eval/night127_decisions_dead.json**（N79 decisions 同款・tracked）：`decisions` 5 条＝delete 2（㡯＝`\u386f` JSON エスケープ・old_idx 127・reading_was/meaning_was 現値転記／食ぶ・old_idx 129）＋keep 3（鼓腹撃壌 104/三人虎 116/孟母断機 207・reading 必須）＋`keep_also` 1（玷く 135・おかす＝#6 维持锁）。依据文＝N126 §3 #5＋N76 §3.3＋N126 audit #5。
- **工具＝tools/night127_dead_build.py**（N79 build 方法論の削除版・tracked・`python -I` 実行・exit 0/2）：
  - 事前 gate：209+291+1031=1531（night102_sim S3 gate 同式）・対象 5 条の GLOSSARY_LEXICON[old_idx] 词形一致・delete 2 条の reading/meaning 現値一致・keep 3 条＋玷く reading 現値一致・**golden_8165 语形 0 命中再実測**（N126 audit #5 同式）・delete 2 词形が extra2 側不在
  - 生成＝**バイト精密・行末保持**：backend/glossary_lexicon.py を bytes で読み（CRLF 326/LF 単独 0 probe）→対象行を「ファイル自身から行 bytes 抽出・exact 1 行断言」で削除（テンプレート組立でなく実物照合＝手術安全性）→D3 注释行次に N127 注记 1 行挿入（稀有字は U+386F コードポイント表記）→書戻し
  - 事後 gate：importlib.reload 再実測 old 207＋core 498＋ordered 1529・delete 2 词形 0 残留・keep 新位置 lock（鼓腹撃壌 104/三人虎 116/**食らう 127**＝old 128 が 㡯 削除で 1 前倒し/玷く 133/孟母断機 205）・find_in_lexicon2 冒煙（収拾す 命中＝生産路径生存）
- **生成物 diff＝backend/glossary_lexicon.py numstat +1−2**（git diff 実測＝eval/night127_lex_diff.txt 落盘）：
  - 削除行 1：`    {"word": "㡯", "reading": "とこ", "meaning": "※异体字につき通常「途」を用いる。"},`
  - 削除行 2：`    {"word": "食ぶ", "reading": "くらう", "meaning": "※「食らう」の文語表記（虎が狐を食ぶ）。"},`
  - 挿入行 1：`# N127 拍板实施：死条目 2 条削除（U+386F・食ぶ）→ 本体 old 209→207・全体 498（REPORT_NIGHT127 §2・tools/night127_dead_build.py 生成）`
  - D3 注释行「209 → 500（新增 291 条…）」は歴史記録のまま保持（N127 注记が現状態を補記）
- **词库構成（事後実測）＝old 207（−2）＋extra 291＋extra2 1031＝_ORDERED_ALL 1529**。重建後词库 ≠1529 の停止条款は発火せず（PASS 1 回完走＝坑位①の gate 期待値修正を除く・词库ファイル自体は 2 回の tool run で同一生成物＝revert 後再跑）。

### 2.3 tests（新設 7 条＋既存 6 文件小片段置换）

- **tests/test_night127_dead_entries.py**（新設・7 条＝pytest 526→533 の +7）：
  1. test_dead_386f_removed＝㡯 不在庫（本体/extra2/_ORDERED_ALL 全体不在）
  2. test_dead_tabu_removed＝食ぶ 不在庫（同上）
  3. test_keep_kofuku_gekijou＝鼓腹撃壌 在庫（こふくげきじょう）＋idx 104 lock
  4. test_keep_sannin_tora＝三人虎 在庫（さんにんとら）＋idx 116 lock
  5. test_keep_mobo_danki＝孟母断機 在庫（もうぼだんき）＋idx 205 lock（207→205）
  6. test_lexicon_size_1529＝_OLD_SIZE 207・core 498・extra 291・extra2 1031・_ORDERED_ALL 1529 分解断言
  7. test_keep_mono_okasu_lock＝玷く 在庫（おかす）＋idx 133 lock（135→133・**#6 维持锁**）
- **既存 6 文件断言小片段置换**（実库値追随＝N77 断言固定 先例・test 数不変）：test_night75/77 `len(GLOSSARY_LEXICON)==500→498`・test_night79/80/82 `N_BASE=500→498`＋total 断言 `1531→1529`・test_night89 `N_TOTAL=500+N_EXTRA→498+N_EXTRA`＋`==500→==498`＋`==1531→==1529`・関数名 `test_base_lexicon_unchanged_500→_498`（4 文件）。extra2 `==1031` 断言群は**不動**（extra2 不触碰の锁）。
- **test_night107_item4_impl.py は実質不動**（坑位②）：`sim["lexicon"]["ordered_all"] == 1531` は凍結归档 eval/night107_sim.json の**記録値**（N107 時点の archive 完全性 lock）＝実库値でないため 1531 のまま（コメントで注记追記のみ）。

## 3. 验证

| 门 | 結果 |
|---|---|
| pytest tests -q | **533 passed（526＋7）・20.26s・exit 0**（新 7 条 0.60s 先行単独確認後・serial） |
| golden_4000（tools/night125_eval_4000.py・assert-only 复用・不写归档） | **13.453/24/0・sum 53813・vs night122 全行 byte-identical diff 0 行・exit 0** |
| golden_8165（tools/night125_eval_8165.py・同款） | **13.453/30/0・sum 109843・diff 0 行・exit 0** |
| verify（tools/verify_readme_facts.py） | **28/28・exit 0**（初跑 27/28＝README テスト行 526 のみ drift→**533 passed** 置换後全绿＝坑位③） |
| accept_night.py 127 试跑 | **FAIL fail=1 skip=0・45.0s**＝repo_clean 1 項（未提交改动ありの設計行為）・六门既緑 |
| accept_night.py 127 终跑 | **PASS fail=0 skip=0・43.3s・exit 0**（七门全绿＝repo_clean/pytest 533/eval_integrity〔127 登記済み真跑〕/rule_regression/engine_smoke/perf_envelope/order_rate） |

- **出力零影響の実測**：删除 2 条は golden_8165 hakubun＋expected_kakikudashi 語形 0 命中（N126 audit #5→本夜 build tool 事前 gate 再実測）であり、词库は规则引擎不進入（N79 以降の構造）＝両口径 diff 0 行・byte-identical で実証。
- README＝4 箇所小片段置换のみ：`**526 passed**→**533 passed**`（行 18＝verify 動態期待の必須置换）＋词库数 `1531→1529`（行 10/28/149＝任务书指定义務）。verify 28 检查項に词库数チェックは無し（実測確認）。
- NIGHT_ARTIFACTS＝127 登記（`127: ["night122_results_4000.json"]`・归档源維持＝N112/N114/N117/N120/N123/N125 先例）→ eval_integrity が真跑（skip=0 の根拠）。
- 長跑は exit code 判定（N110）・pytest と真跑 serial（N119）・両 accept 試跑/终跑とも **eval/accept_night_127.json は终跑値で上書き**＝N126 先例どおり final のみ残置。

## 4. 坑位（本夜発生＋継承運用）

1. **事後 gate の keep 新位置期待値ミス（初回 run FAIL fails=1）**：食らう（old idx 128・くらう）の削除後新 idx を 128 と期待→実際は **127**（㡯＝old 127 削除で 1 行前倒し）。孟母断機 205・玷く 133 は初回から正しく計算済みで、食らうのみオフバイワン。対処＝词库ファイルを `git checkout --` で revert（blob 復元＝CRLF 工作副本も復元）→期待値 127 に修正→**再跑＝PASS fails=0 exit 0**（词库生成物は 2 run で同一・tool は非冪等設計＝事前 gate 209/500/1531 が再実行を机械遮断）。「重建後词库≠1529 即停下报数」条款は発火せず。
2. **凍結归档 lock と実库 lock の区別**：test_night107_item4_impl.py の `sim["lexicon"]["ordered_all"]` は eval/night107_sim.json（N107 時点の凍結 sim 归档）から読む**archive 完全性 lock**で、実库値では無い——初手で 1529 に誤置换→pytest で `assert 1531 == 1529` FAIL（実库が 1529 でも归档は 1531 のまま）→1531 に復元（注记コメント追記）。**総括：カウント断言は「実库 import 断言」（night75/77/79/80/82/89）と「凍結归档断言」（night107）を見分けてから置换する**——実库 1529 は test_night127_dead_entries.py が担保。
3. **verify は pytest 計数を動態期待**：`pytest --collect-only` の現行数（533）を README の `**N passed**` と照合——テストを +7 すると README テスト行の置换が**必須**（初跑 27/28・漂移项＝テスト行 pytest 計数のみ）。词库数（1531/1529）は verify 非检查＝README 3 箇所置换は任务书指定义務として実施。
4. 継承坑位運用：CJK は落盘→Read（console 直出禁）・SHIFT_LOG v2 追記式＋blob HEAD 指定（N122 坑位①／N121 坑位③）・checkout 直後 CRLF 写回 1 回のみ（N120）・長跑 exit code 判定（N110）・pytest と真跑 serial（N119）・字形裸書き回避の拡張（稀有字はソース内コードポイントエスケープ・生成文は U+7232 非含有＝N124/N126 継承）・eval 一回性スクリプト（ROADMAP 挿入＝night127_roadmap_insert.py・EOL probe 一致 gate）は untracked のまま。
