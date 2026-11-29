# REPORT_NIGHT121 — 毋系 per-guard 扩展决策夜（报告-only・ZCode 单会话）

执行者：ZCode（单会话）。任务书：判定毋系 ことなき→こと毋き（4 改善・Δ−0.000490）の実施形態と去留——不写后端代码、不改拍板表正文、不推远程。分支 night121-mukei-decision 自 master 596b8c1。基线＝night119 归档（4000 13.454/24/0・8165 13.454/30/0 sum 109849）。

## 0. 结论（先说）

1. **現状重测（sim 層・backend 一字不动・N118 方法论・TestClient 全链 8165 行真跑）＝数値漂移 0 項**：vs night119_results_8165.json **全行 byte-identical（diff 0 行）**＋基线再計算＝禁抄旧数成立（8165 **13.454/30/0 sum 109849**・4000 **13.454/24/0 sum 53817**）。**零触碰链延長＝9 在庫行の got は night111↔night119 byte 同一**（N113 H10「四归档同一」の N119 延長実証＝N111〜N119 の全夜が毋系/ことなく 残行に零触碰）。
2. **毋系重測＝4 発火 4 改善 0 変差・Δ8165 −0.000490（−4 字）・Δ4000 −0.001**＝N103→N109→N113 記録**逐位復現**（fired＝ichijicho-1 15→14・rongo1125-1 33→32・shindoku-1 32→31・daigaku06-1 12→11・**4000 内 3 行**＝daigaku06-1・ichijicho-1・shindoku-1／4000 外 rongo1125-1・両口径同時変化・幂等 bad 0・guard miss 0・pred_exact 30/24 不変・drift 0）。
3. **捆綁搭档重測（item 8 per-guard combo）＝5 発火 3 改善 0 変差・Δ−0.000367（−3 字）・構造行 rikutou21-2 122→122・koshi19_01-8 22→22 維持・drift 0**（b1 こと勿く 4/2/0 −0.000245・b2 こと毋く 1/1/0 −0.000122 も N113 逐位一致）。**判错 3 行（rongo1442-1 d0=54・tonan-1 28・utsuryo03-7 63）＝機構外・无行动・不入捆綁数学**（N113 §2(d) 一致）。
4. **捆綁数学（重算確認）＝毋系 4＋combo 3＝7 改善行（9 改写・same 2＝構造行）・sum Δ−7・avg −0.000857**＝任務書予想どおり**収録線 N69 Δ≤−0.001 未達**・Δ4000 −0.001（4000 内 5 行）・pred_exact 30/24 不変・発火集合＝毋系∪combo（干渉 0）＋逐行加算性 gate PASS（pred golden＝4000 13.453（sum 53817→53812）・8165 13.453（sum 109849→109842））。
5. **形態判定＝(a) follow_map guard 条目（毋系第二 entry）**。(b) 新規則字母・(c) 既有規則 guard 扩展（N107 C1/C4 型）・(d) 字形統一（N103 否决・不复活）は何れも不適（§3.2）。**本夜新知見＝後继字判別字 吾/自 が完全分離（衝突 0）**：実機構関数 `_guard_followup_sites` sim で第 2 entry `("ことなき",("毋",),{"吾":"こと毋かれ"},"こと毋き")` は **4 行全部 mode=follow（対位成立・fail_safe 0）**・ichijicho-1/rongo1125-1 は こと毋かれ で各 −2 字上乗せ（15→13・33→31）＝**follow 変体 −6 字（Δ−0.000735）・per-row で uniform に劣る行なし**（N106 §2.3 結論の毋系版再確認）。参考捆綁（follow 変体入）＝**−9 字（Δ−0.001102）＝収録線超え**。
6. **実施点＝backend/kundoku_rules.py の `GUARD_FOLLOWUP_RULES` 第 2 entry 1 行追加**（chain 尾 style_guard_followup 内・莫 entry の後に。関数本体・chain 呼び出し・TOKEN_RE・LONGER_WORDS は既存共用＝変更不要）＋tests（test_night111_followmap.py 毋系不発火 lock の update＋新 test）＋README 数字行＋verify 27→28。回帰预期（(a) 毋系 follow entry 単独）＝pytest 519+N・diff 恰 4 行（15→13・33→31・32→31・12→11＝follow 変体 sim 実測値）・変差 0・exact 24/30 不変・**golden_4000 13.454→13.453（sum 53817→53813）・golden_8165 13.454→13.453（sum 109849→109843）**。
7. **四选一材料＝①破线実施（実行者推奨・(a) follow 変体付き毋系単独・N119 先例）／②捆綁実施（follow 変体版なら Δ−0.001102 で線超え＝破线不要だが先例なし・N118 ② 同型リスク）／③維持在庫／④放弃**。拍板はユーザー（本夜は実施しない）。
8. 数字：pytest **519 passed**（32.47s・开工実測）・sim **verdict PASS（195s）・drift 0 項**・词库 1531 不変・**产品代码零改动＝回帰门全数不動の実測成立**。NIGHT_ARTIFACTS[121] 不登記（N98/N102/N103/N106/N109/N113/N118 先例）・**拍板表正文未動**（REPORT_NIGHT113 §3 が現行表のまま）。

## 1. 开工核验

- `git checkout -b night121-mukei-decision master` ✓（HEAD＝master＝**596b8c1**（N120 wrap-up）・git 身份 wang 実測）
- `pytest tests -q`＝**519 passed**（32.47s）✓・已跟踪文件零改动 ✓（untracked は歴夜の eval キャッシュ/ocr_samples のみ＝従来どおり触らず）
- origin/master＝**596b8c1**（**rev-list 双向 0 実測**＝ユーザーが N120 記録の 9 提交链を push 済み）✓
- SHIFT_LOG.md 开工心跳＝**N120 定形**（checkout 後 CRLF 重写を blob 原字节で LF 再规范→追加・blob canary **[800]=243/[807]=63** 断言実測・行形式「YYYY-MM-DD HH:MM N121 …」＝N114 形）
- 移交阅读：REPORT_NIGHT113 §3（現行拍板表・項 6 在庫残①毋系＋判错 3 行分離・項 8 在庫残 per-guard combo）＋REPORT_NIGHT109 §3（旧版表・構造行行名订正）＋REPORT_NIGHT103（字形統一否决＝誤診証明・毋系 4 行の別候補族分離・recon）＋REPORT_NIGHT111（follow_map 機構実装・§7-5 token 族留意・毋系 4 行不受影响 lock）＋REPORT_NIGHT106 §2.1/§3/§4（判別式実測表・機構設計・回帰清单）＋REPORT_NIGHT107 §1（per-guard 扩展先例＝guard 変体字拡張 C1 (U+7232,為)/C4 (奈,柰)・repl 不変の語義）＋REPORT_NIGHT118 §3（决策夜模板＝四肢判定＋選肢＋捆绑数学）読済
- U+7232 字形防护（裸字形禁在・転記は sim JSON byte コピー）：報告・sim・commit 生成文は字形裸書き禁止・コードポイント併記（C1 先例の言及は (U+7232,為) 表記・発火行転記は sim JSON byte コピー）

## 2. 現状重测（sim 層・backend 一字不动）

### 方法论（N118 方法论の N121 適用）

- `tools/night121_sim.py`（**night118_sim.py 程序化克隆**・ファイル名 token 全置換・**195s・verdict PASS**・LF 落盘・lev＝**纯 Python 回退**（.night72_deps 無し＝归档同一算法）・JSON 键全 str（set/tuple 键禁）・CJK 出力は utf-8 落盘＋exit code 判定）
- **TestClient 完整链 true run 8165 行**（`/api/kundoku`・`db.save_kundoku` モックのみ＝night119_eval 工具と同一経路）→ **vs night119_results_8165.json 全行 4 鍵 byte-identical gate（diff 0 行）**→ 基线再計算（禁抄旧数）→ d0_cache から **N113 run() 同式**で候补適用（guard 語义 `any(g in hb)` エンジン同型・`_apply_count`＝substring 置換＋longer マスク）
- 候补 5 本＝b1 こと勿く（guard 勿）／b2 こと毋く（guard 毋）／combo（b1+b2）／毋系 uniform こと毋き（guard 毋）／捆綁（毋系＋b1＋b2）＋**探索測定**＝毋系 follow_map 変体（実機構関数 `_guard_followup_sites` による第 2 entry sim・非 gate）
- 開発中修正 2 回（gate 報文の %s 数不足＝eager 評価 TypeError・dict 一括 norm）＝§5 坑位・**全 gate PASS で再跑 1 回完走（exit 0）**

### (a) 毋系重測値（uniform こと毋き・guard 毋）

| 項目 | N113 記録 | N121 実測 | 判定 |
|---|---|---|---|
| 改写 | 4 | **4** | 一致 |
| 改善／変差／不变 | 4 / 0 / 8161 | **4 / 0 / 8161** | 一致 |
| 4000 内改写（改善/変差） | 3（3/0） | **3（3/0）** | 一致 |
| chars8165 | −4 | **−4** | 一致 |
| Δ8165（round6） | −0.00049 | **−0.000490** | 一致 |
| Δ4000 | −0.001 | **−0.001** | 一致 |
| fired | daigaku06-1・ichijicho-1・rongo1125-1・shindoku-1 | **同左**（sorted 同一） | 一致 |
| per_row | 15→14・33→32・32→31・12→11 | **同左** | 一致 |
| pred_exact | 30/24 | **30/24** | 一致 |
| 幂等 bad | 0 | **0** | 一致 |

- **4000 分布**：発火 4 行中 **4000 内 3 行**（daigaku06-1・ichijicho-1・shindoku-1）／4000 外 **rongo1125-1**＝実施時の回帰変化は**両口径に同時出現**（4000 diff 3 行・8165 diff 4 行）。
- **census（本夜初測の追加観測）**：got 残 ことなき **恰 4 行**（N113 ④「残 ことなき 行＝恰好この 4 行」の night119 版再確認）・**guard miss 0**（got ことなき ∧ 白文非毋＝ゼロ）・exp 毋かれ 9／毋き 2・got 毋 10・exp 毋 15・hb 毋 16・**勿かれ 42 不変**・**莫かれ 88 維持**（post-N111 口径・保全 gate）。
- per_row 明細（got/exp は sim JSON byte コピー・後继字は白文 norm 後の 毋 直後 1 字）：
  - **ichijicho-1 15→14（毋@8・後继字 吾）**：got「以て吾は一日に爾に長し、吾を以てすることなきなり。」／exp「吾一日爾より長ずるを以て、吾を以てすること毋かれ。」（白文「以吾一日長於爾、毋吾以……」）
  - **rongo1125-1 33→32（毋@25・後继字 吾）**：got「1）子路曾晳冉有公西華は侍坐す。子曰く、以て吾は一日に爾に長し、吾を以てすることなきなり。…」／exp「子路・曾晳・冉有・公西華侍坐す。子曰く、吾一日爾より長ぜるを以て、吾を以てすること毋かれ。…」
  - **shindoku-1 32→31（毋@7・後继字 自）**：got「所謂其が意するを誠なる者、自らを欺すことなきなり。…」／exp「所謂其の意を誠にすとは、自ら欺く毋きなり。…」
  - **daigaku06-1 12→11（毋@7・後继字 自）**：got「所謂其が意するを誠なる者、自らを欺すことなきなり。」／exp「所謂其の意を誠にすとは、自ら欺く毋きなり。」

### (b) item 8 per-guard combo 重測値 — drift 0

| 項目 | N113 記録 | N121 実測 | 判定 |
|---|---|---|---|
| b1 こと勿く | 4 発火 2 改善 0 変差・−2 字・Δ−0.000245 | **同左**（4000 内 1＝toushisen080-8） | 一致 |
| b2 こと毋く | 1 発火 1 改善 0 変差・−1 字・Δ−0.000122 | **同左**（p-haigun-1 58→57・4000 内 1） | 一致 |
| combo | 5 発火 3 改善 0 変差・−3 字・Δ−0.000367・Δ4000 −0.001 | **同左**（4000 内 2＝p-haigun-1・toushisen080-8） | 一致 |
| 構造行 | rikutou21-2 122→122・koshi19_01-8 22→22 | **同左** | 一致 |
| 勿かれ保全 | 42 不変 | **42** | 一致 |
| pred_exact | 30/24 | **30/24** | 一致 |

per_row 全一致（p-haigun-1 58→57・toushisen080-8 12→11〔こと勿く で 勿 が exp 勿れ と align〕・rikutou04-2 45→44・rikutou21-2/koshi19_01-8 構造行）＝**任務書「漂移须为 0」成立（drift 0 項）**。

### (c) 判错 3 行（背景のみ・不入捆綁数学）

rongo1442-1 **d0=54**・tonan-1 **28**・utsuryo03-7 **63**＝N113 §2(d) 現行値逐位一致（follow_map 莫 entry の (a) 値維持・pred 莫き vs exp 莫くんば/莫し の文法構造差＝機構外）。**本夜无行动・選肢の捆綁数学に含めない**（任務書明記どおり）。

### (d) 捆綁数学（重算確認）

| 項目 | 任務書予想 | N121 実測 | 判定 |
|---|---|---|---|
| 改写 | 7 行（改善） | **9 改写**（7 改善＋same 2＝構造行・発火 9＝毋系 4∪combo 5） | 加算一致 |
| 改善／変差 | 7 / 0 | **7 / 0** | 一致 |
| sum Δ | −7 字 | **−7** | 一致 |
| avg Δ（round6） | −0.000857 | **−0.000857** | 一致 |
| 収録線 N69 Δ≤−0.001 | 未達 | **未達**（0.000857 < 0.001） | 重算確認済み |
| Δ4000（4000 内 5 行） | — | **−0.001** | — |
| pred_exact | 30/24 | **30/24** | 不変 |
| 干渉 | — | 発火集合＝毋系∪combo・逐行 d 加算 gate PASS | 構造保証 |

pred golden（捆綁 uniform）＝4000 **13.453**（sum 53817→53812）・8165 **13.453**（sum 109849→109842）。**任務書の「捆绑 avg −0.000857 仍不过线——须重算确认」を実測で確認**（数値漂移なし・集計は加算純粋）。

### (e) 探索測定：follow_map 変体（N113 §3 ③ 第二 entry 設計・実機構関数 sim）

site 解剖（白文 norm 後の守り字位置・後继字・got token 対位）：

| 行 | 毋 位置 | 後继字 | exp 字形 | got tokens | 対位 |
|---|---|---|---|---|---|
| ichijicho-1 | 8 | **吾** | 毋かれ | ['ことなき'] | 成立 |
| rongo1125-1 | 25 | **吾** | 毋かれ | ['ことなき'] | 成立 |
| shindoku-1 | 7 | **自** | 毋き | ['ことなき'] | 成立 |
| daigaku06-1 | 7 | **自** | 毋き | ['ことなき'] | 成立 |

- **判別字 吾（毋かれ组）×自（毋き组）＝完全分離・衝突 0**→ 第 2 entry `("ことなき",("毋",),{"吾":"こと毋かれ"},"こと毋き")` の follow_map が意味論を持つ。
- 実機構関数 `_guard_followup_sites` sim＝**4 行全部 mode=follow（対位成立・fail_safe 0）**・**4 changed 4 better 0 変差・−6 字（Δ−0.000735）**・per_row＝ichijicho-1 **15→13**・rongo1125-1 **33→31**（各 −2 字上乗せ）・shindoku-1 32→31・daigaku06-1 12→11（default 同値）＝**per-row で uniform に劣る行なし**（N106 §2.3「実現値は (a) に per-row 劣る行なし」の毋系版再確認）。
- 参考捆綁（follow 変体入）＝**−9 字（Δ−0.001102）＝収録線超え**（破线不要の実現値・4000 内 −6 字→golden_4000 13.453（sum 53811）・8165 13.453（sum 109840））。
- 本測定は**探索測定（非 gate）**＝N102 per-guard 探索・N113 (e) 同框架。実施拍板の材料であり、本夜は実施しない。

## 3. 形態判定＋選肢（N118 §3 同款四肢）

### 3.1 既有条目の所在（規則層現状・判定の前提）

- **ことなき は字母規則に条目を持たない**：Rule N（N_KANA_TO_KANJI 13 条）のことな族＝ことなかれ prefix keys のみ（N92 拒案「ことなき→こと莫き 2 変差」）。bare ことなき の字形選択は **N111 follow_map 機構**（GUARD_FOLLOWUP_RULES 莫 entry・default こと莫き）が管轄（N112 附注记＝N113 §3 項 6 行「字形選択は機構の管轄に移管」）。
- 毋系 4 行は guard 莫 不一致で機構不発火＝**N111 zero-touch**（N113 H10 四归档同一→本夜 night111↔night119 byte 同一で延長実証）。ことなく 残 5 行は GUARD_FOLLOWUP_TOKEN_RE 外（token＝こと系 莫-token のみ）＝機構対象外。

### 3.2 实施形态四选一判定

| 形态 | 判定 | 根拠 |
|---|---|---|
| **(a) follow_map guard 条目（毋系第二 entry）** | **採用** | 機構既実装（N111・4 元組 entry・chain 尾 1 行接続）・N113 §3 ③ 登録済み設計（「N111 4 元組と同型の第二 entry＝ことなき guard 毋 follow_map 毋き/毋かれ 判別・site 4」）のそのもの・本夜実測＝**対位 4/4 成立・判別字 吾/自 衝突 0・per-row uniform 非劣・変差 0**・収益上振れ（−0.000735）・default_repl fallback＝「発火不増・変差不増の構造保証」（N106 §1.3 第 3 条）内 |
| (b) 新規則字母（Rule W (ことなき,こと毋き,(毋,))） | **不適** | 単一 repl 制約で毋かれ判別分（−2 字×2 行）を取れない＝uniform 止まり（−0.000490）・字形選択管轄の二重化（N112 附注记の機構移管と衝突）・N118 §3.2 (b) 採用条件「既有条目を持たない」を満たさない（ことなき は機構 entry を持つ＝N118 では「既有条目が無いから字母を切る」が (a) 採用理由で、本夜はその逆） |
| (c) 既有規則 guard 扩展（N107 C1/C4 型） | **不適** | N107 先例＝**既有条目の guard tuple 扩形のみ（repl 不変）**——莫 entry (莫,)→(莫,毋) は毋行に こと莫き を飛ばす＝exp 毋き/毋かれ と字形不一致（N103 文法実証の系譜・d 改善 0 か字形破壊）・per-guard repl 機構（guard 字ごとに repl を変える）は実装不存在（N102 探索止まり）＝機構新設が前提になり N107 型の軽量性を失う |
| (d) 字形統一 | **不复活** | N103 否决済み（「字形混在」誤診・機械統一は文法破壊・変差 1 行残存・expected 改訂コスト＞収益）✓＝本夜不复活 |

### 3.3 実施点（実施夜 allowlist）・回帰预期・API 契约

- **allowlist**：backend/kundoku_rules.py（**GUARD_FOLLOWUP_RULES 第 2 entry 1 行**＝`("ことなき", ("毋",), {"吾": "こと毋かれ"}, "こと毋き")`・**莫 entry の後に追加**＝莫+毋 併存行は莫 entry が先に処理し ことなき 残量なし＝毋 entry 不発火の順序保証。関数本体 `_guard_followup_sites`/`style_guard_followup`・chain 呼び出し・GUARD_FOLLOWUP_TOKEN_RE（ことなき 既含）・GUARD_FOLLOWUP_LONGER_WORDS（ことなき: () 既存）は**変更不要**）＋tests/test_night111_followmap.py（**毋系不発火 lock「ichijicho-1 行型＋毋 3 行型」の update**＝第二 entry で毋行が発火するため・**链序 lock は style_guard_followup 1 呼び出しのまま不変**）＋新 test（正例 4 行実文・guard 反例＝白文非毋不発火・対位 fail_safe＝default 全置換・吾/自 判別表・site 4 lock・冪等・zero-touch＝非毋行不触）＋README 数字行＋tools/verify_readme_facts.py（归档源切替＋毋 entry 断言追加 **27→28**）＋NIGHT_ARTIFACTS 登记（実施夜の新归档）。**backend/main.py は零改动**（機構は kundoku_rules 内完結・N111 §2 同型）。
- N111 §7-5「entry 追設時は token 族の再確定」の留意：本 entry の kana は ことなき のみ・対位 token は既存 RE 全体（こと系 莫-token）で計る＝毋系 4 行は tokens 1×毋 1 で対位成立実測（fail_safe 0）。**ことなく は token RE 外**＝item 8 combo 5 行への波及なし（干渉なしの構造根拠）。
- **回帰预期（(a) 毋系 follow entry 単独・推奨形）**：pytest **519+N**（新 test N 条＋followmap lock update込み）・真跑 diff **恰 4 行**（ichijicho-1 15→13・rongo1125-1 33→31・shindoku-1 32→31・daigaku06-1 12→11＝follow 変体 sim 実測値）・計画外 0・欠落 0・変差 0・exact 24/30 不変・**golden_4000 13.454→13.453（sum 53817→53813）・golden_8165 13.454→13.453（sum 109849→109843）**・verify **27→28**。tools は night121 型 eval クロン 2 本（基线 night119→新归档）。
- （参考・uniform (b) 型なら）：diff 4 行（各 −1 字）・golden_4000 **13.454 維持**（sum 53817→53814）・golden_8165 13.454→13.453（sum 109849→109845）。
- **API 契约**：不触碰。response schema・text_type・note・hakubun 字段不変・kakikudashi 内容の変化は 4 行の预期改写のみ（スキーマ無関係）。

### 3.4 四选一＋執行者建议（拍板はユーザー・本夜は実施しない）

| 選択肢 | 内容 | 收益／代价／回帰预期 |
|---|---|---|
| **①破线実施** | 毋系単独で実施夜（(a) follow_map 第 2 entry・follow_map {吾: こと毋かれ}＋default こと毋き・収録線 Δ≤−0.001 を毋系限定で撤廃する個別拍板） | 収益＝4 行改善 **−6 字・Δ−0.000735**（follow 変体）の実質取込・毋系在庫消滅。代价＝収録線破线拍板 1 回（**N119 項 7 先例＝ユーザーが N118 §3.4 ①を点选して Rule V 破线実施済み**）・収益は線の 74%。回帰＝diff 恰 4 行・変差 0・golden_4000 13.453（53813）・8165 13.453（109843）・pytest 519+N・verify 28。根拠＝**4 夜 byte 稳定**（N103→N109→N113→N121・d0 15/32/12/33 不変）・0 変差・幂等 bad 0・guard miss 0・**非 scramble patch**（N103 recon＝exp 毋かれ/毋き と語彙 1:1 対位の正当字形・収録線が防ぐ scan 由来過拟合に該当しない）・N111 機構零触碰実証・N113 §3 ③ 登録済み設計の該当肢・実施夜は entry 追加型 1 夜完結（N111 型 22s sim＋真跑同型） |
| ②捆綁実施 | 毋系＋item 8 per-guard combo を 1 実施夜で一括（2 entry 追加＋b1/b2 2 条） | 収益＝uniform 版 7 改善 −7 字 **−0.000857（線未達）**／**follow 変体版 −9 字 −0.001102（線超え＝破线不要）**。代价＝combo は**構造行 2 行（rikutou21-2・koshi19_01-8＝発火するが d±0・テキストは変わる）**を含む＋N102 が combo を「収録線未達在庫化」と明記した経緯＋**2 族一括の先例なし**（N118 §3.4 ②「集計越えは会計上の越えで線の risk 管理目的を代替しない」の指摘が follow 版でも構造行の取扱いには残る）・作業量 2 entry 分・回帰面 9 行。回帰＝diff 恰 9 行（follow 版 −9 字・golden_4000 13.453（53811）・8165 13.453（109840））・combo 分は別拍板に分離可能（毋系だけ①で出し combo は在庫維持も可） |
| ③維持在庫 | 実施せず拍板表在庫のまま | 収益＝収録線規律維持。代价＝**攒够線の見込みが実質ない**（嗟やは N119 で消滅・項 9 は N116 実施済み・判错 3 行は機構外・残在庫＝毋系 −0.000490＋combo −0.000367 の合計 −0.000857 が上限）＝④放弃と同義化するリスク・在庫再測コストが毎回発生 |
| ④放弃 | 毋系 4 行を恒久放棄 | 収益なし・0 変差の純改善（−0.000490〜−0.000735）を永続取込漏れ・N103 recon 実証済みの正当な語彙対位を棄てる |

- **執行者推奨＝①破线実施**（毋系単独・(a) follow_map 第 2 entry・follow 変体付き）。理由＝毋系は残在庫中**証拠最強**（4 夜 byte 稳定＋0 変差＋冪等＋guard miss 0＋非 scramble＋機構零触碰）で、N113 §3 ③ 登録済み設計の該当肢そのもの・follow 変体は per-row で uniform に劣らず −2 字上乗せ 2 行を取る・**N119 に同型の破线拍板先例**（項 7・ユーザー点选済み）・②は構造行 2 行を含む一括で先例なし（N118 ②と同型のリスク）＝item 8 combo は毋系と分けて別拍板にできる（combo 単独 −0.000367 は線未達のまま在庫維持が規律上一貫）。③は攒够線の見込みが実質なく④と同義。**拍板・夜の開工はユーザー**（本夜は材料のみ）。

## 4. 工具与产物

- `tools/night121_sim.py`（night118 型克隆・TestClient 全链 8165 真跑＋byte-identical gate＋基线再計算＋5 候补測定＋site 解剖＋follow 変体探索＋冪等＋drift 報数制・LF・195s・verdict PASS）＋ `eval/night121_sim.json`・`eval/night121_sim.txt`・`eval/night121_sim_run.txt`（INFO 洪水込み run log・判定は exit code＋落盘 txt）
- `eval/night121_append_shift.py`・`night121_append_shift2.py`（心跳 append スクリプト・blob canary 断言付き・untracked 惯例）
- SHIFT_LOG.md 心跳（开工＋進度＋收工・**LF 追加維持**＝N120 定形）・ACCEPT_LOG.md（accept 121 FAIL/PASS 两行とも残す＝N100/N104/N109/N113/N116/N117 先例）・eval/accept_night_121.json（final＝wrap-up 提交）
- ROADMAP.md 末尾 Night 121 行（形式「- 状態: DONE - Night 121(…」＝N113/N116/N118/N119 先例・N115 変体不使用）
- 禁碰区遵守：backend/（**diff=0 実測**＝sim byte-identical gate・TestClient 真跑）・词库（1531）・golden expected・README・tools/verify_readme_facts.py・tests/（519 全过）・tools/accept_night.py・REPORT_NIGHT98〜120・night106–120 分支＝全部未動・**拍板表正文未動**（REPORT_NIGHT113 §3 のまま）
- eval 出力は未跟踪新ファイルのみ（既跟踪归档 night119_results_*.json は読み専用＝byte-identical gate で消費・禁覆写遵守）

## 5. 坑位

1. **gate() の報文は引数評価が eager**——条件 True でも報文文字列の %s 数不足で TypeError（初跑 exit 3・1 回）。gate 報文の書式は実引数と同数の %s で書く（報文は cond 判定前に構築される）。
2. **dict 一括 norm の TypeError**（`exp_mu = norm(exp_of)`→辞書内包修正・初跑 exit 3・1 回）＝クロン時の変数型取り违いは py_compile では検出されない・初跑前の小区間 print 断形が有効。
3. **進度心跳の blob 取得は HEAD 指定**——開工心跳が未提交の間は master blob と等価だが、working 先頭＝HEAD blob 断言で追加順序（開工→進度→收工）を保証する（本夜実装・前夜定形の安全側拡張）。
4. 継承坑位（N118）：TestClient INFO ログ洪水（run log は grep -v INFO・判定は exit code＋落盘 txt）・JSON dump に set/tuple 键禁・CJK console redirect は mojibake＝UTF-8 落盘＋exit code 判定・PowerShell 5.1 `&&` 禁。
5. **follow_map 第 2 entry の対位は token RE 全体×guard 字出現数**——ことなく は token RE 外＝item 8 combo 5 行は毋 entry 対象外（干渉なしの構造根拠）。entry 追設時は token 族再確定（N111 §7-5）を entry 固有に再確認（本夜は ことなき のみで対位 4/4 成立・fail_safe 0 実測）。

## 6. 验收

- 回帰门（产品代码零改动＝数字全数不動）：pytest **519 passed**（32.47s）・golden_4000 **13.454/24/0**（byte-identical gate＋基线再計算 53817 実測）・golden_8165 **13.454/30/0**（sum 109849 実測）・词库 **1531 不動**・verify 27/27（未改・実施夜で 28）
- accept 121：提交前試跑 FAIL＝repo_clean 1 項のみ（設計行為・N96/N100/N104/N107/N109/N113/N116/N117/N118 先例・FAIL 行も ACCEPT_LOG に残す）→ 主提交後終跑 **PASS fail=0 skip=1**（skip=eval_integrity＝報告-only・NIGHT_ARTIFACTS[121] 不登記）
- 分支 night121-mukei-decision 两提交：主提交＝本报告所在提交＋wrap-up＝次提交（ACCEPT_LOG FAIL/PASS 两行＋eval/accept_night_121.json final＋SHIFT_LOG 收工心跳）・**未合 master・未推远程**・master 596b8c1 未動
- 拍板表正文未動（REPORT_NIGHT113 §3 が現行表・毋系行は在庫のまま＝本夜は §2 重測値と §3 四选一材料でユーザー拍板待ち）
