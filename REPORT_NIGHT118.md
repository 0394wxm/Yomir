# REPORT_NIGHT118 — 項 7 嗟や→嗟乎 决策夜（报告-only・ZCode 单会话）

## 0. 结论（先说）

1. **現状重测（sim 層・backend 一字不动・N115 方法论・TestClient 全链 8165 行真跑）＝数値漂移 0 項**：vs night116_results_8165.json **全行 byte-identical（diff 0 行）**＋基线再計算＝禁抄旧数成立（8165 **13.454/30/0 sum 109852**・4000 **13.455/24/0**）。項 7 実測＝**3 改写 3 改善 0 変差・same 8162・Δ8165 −0.000367（−3 字）・Δ4000 −0.001**＝N113/N109 記録**逐位復現**（fired＝enjaku-3 12→11・shiwaonore-2 51→50・shika-1 77→76・**4000 内 3/3**・幂等 bad 0・guard miss 0・**drift 对照 25 項全 OK**）。
2. **嗟や 来源実証（本夜新知見・trace 実測）**：3 発火行とも白文に「嗟乎」あり・**ENGINE raw（udkundoku 读み層）が 乎 を や と読んで「嗟や」を産出**（translate raw=True 直後から嗟や在り）・**全 21 規則链 stage 生存＝既有規則は産出も消費もしない**（style_modern_kana 〜 style_guard_followup 通過後も嗟やのまま）。＝**規則層の修复対象は ENGINE 出力後処理**であり、N94 probe の測り方（新規則候补として probe/sim 測定）がそのまま実施形態に接続する。
3. **实施形态判定＝(a) 新規則（新字母 Rule V）**。(b) 既有規則 guard 変体拡張（N107 項 4 先例）は**構造的に不適**——N107 先例は「既有条目の guard tuple 扩形（規則数不変・新規則系列不設）」で、嗟や→嗟乎 は**既有条目を持たない**（規則链内に嗟や を触る条目は全 21 stage trace で実証済み＝ゼロ）＋R 表に条目追加なら **構造ロック len==1**（tests/test_night94_rule_r.py:130）と**拒案不复活锁**（同 :87「嗟や→嗟乎 収録線未達」）に撞れる。(c) follow_map 式（N111 機構）も**不適**——機構は「対位 token×白文 guard 字直後の後继字」で repl 変体を選ぶ仕組みで、嗟乎 は**定形歎詞**（後继字による字形分化なし＝follow_map の置かれる意味論がない）。
4. **実施点（実施夜 allowlist）＝backend/kundoku_rules.py のみ（backend/main.py 零改动）**：V_KANA_TO_KANJI 1 条（`("嗟や", "嗟乎", ("嗟",))`）＋V_LONGER_WORDS（`{"嗟や": ()}`・実測語料内衝突なし＝guard miss 0・got_嗟や 3 行）＋style_kana_to_kanji_v 新函数＋style_fix_with_hakubun 链 1 行（**U と style_guard_followup の間**＝字母規則世代の慣例位置・N99 T/N104 U 先例）。随伴＝tests（新 test_night1xx_rule_v.py＋**test_night111_followmap.py 链序断言 18→19**）＋README 数字行＋verify 归档源切替＋NIGHT_ARTIFACTS 登记_new archive（実施夜の定例伴随・N78/N107/N111 先例）。**既存テストロックは全て単函数級**（R 不触嗟や・U 不触嗟や）＝Rule V 新函数では撞れない。
5. **回帰预期（実施夜）**：golden_4000 **13.455→13.454**（sum 53820→53817）/exact 24/error 0・golden_8165 **13.454 維持**（sum 109852→109849）/exact 30/error 0・**diff 恰 3 行**（enjaku-3 12→11・shiwaonore-2 51→50・shika-1 77→76・計画外 0・欠落 0）・exact 24/30 不変（pred_exact 実測 30/24）・pytest **511＋N**（V 锁 N 条）・verify **26→27**。**API 契约不触碰**（response schema・text_type/note/hakubun 字段不変・kakikudashi 内容の 3 行変化＝预期改写そのもの）。
6. **三选一决策材料＝①破线実施（執行者推奨）／②打包（毋系＋per-guard combo・合計 Δ≈−0.001225 で集計越え・先例なし）／③继续在庫**。建议＝**①**：0 変差・3/3 改善・幂等・**N94→N109→N113→N118 の 4 夜 byte 稳定**（本夜は真跑で 5 層目の確認）・**非 scan scramble patch**（N94 (b) 3〜5 行区新块＝歎詞データ類・収録線の設計目的〔scramble/過拟合防護〕に抵触しない）・N113 §3 項 7 記録の収録条件「**収録線撤廃（ユーザー拍板）**」そのもの。**拍板はユーザー**（本夜は実施しない）。
7. 数字：pytest **511 passed**（23.37s・开工实测）・golden_4000 **13.455/24/0 diff 0 行 exit 0**・golden_8165 **13.454/30/0 sum 109852 diff 0 行 exit 0**・verify **26/26 exit 0**・词库 **1531 不动**・**产品代码零改动＝回帰门 4 门全数不動の実測成立**。NIGHT_ARTIFACTS[118] 不登記（N98/N102/N103/N106/N109/N113/N115 先例）・**拍板表正文未動**（更新は在庫夜・REPORT_NIGHT113 §3 が現行表のまま）。

## 1. 开工核验

- `git checkout -b night118-item7-decision master` ✓（分支 night118-item7-decision・自 master 分出・git 身份 wang／wang@localhost 実測）
- HEAD＝master＝**e6f01d0**（N117 wrap-up）✓・`pytest tests -q`＝**511 passed**（23.37s）✓・已跟踪文件零改动 ✓（untracked は歴夜 eval キャッシュのみ）
- origin/master＝**e6f01d0**（**rev-list 双向 0 実測**＝ユーザーが N117 記録の 9 提交链を push 済み＝「等你手推」の完了状態）✓
- SHIFT_LOG.md 开工心跳 **21:43** 追加（**LF 二进制追加**・assert LF 尾＋CRLF 非在＝N117 坑位④・行形式「HH:MM N118 …」＝N114 形＝N117 坑位①）
- 移交阅读：REPORT_NIGHT113 §2(a)（項 7 記録）＋§3（現行拍板表・項 7 行）＋REPORT_NIGHT109 §2(a)/§3＋REPORT_NIGHT117 §4（坑位①–④）読済
- 爲 (U+7232) 字形防护：changed_rows/trace の白文・expected 転記は **sim JSON からの byte コピー**（手打ちゼロ）・報告文中の言及はコードポイント併記（shiwaonore-2 白文＝爲 U+7232・expected＝爲 U+70BA 系「為」・N113 §3 記録偏差坑の恒久化）

## 2. 現状重测（sim 層・backend 一字不动）

### 方法论（N115 方法論の N118 適用）

- `tools/night118_sim.py`（**331s・verdict PASS**・LF 落盘・lev＝**纯 Python 回退**（.night72_deps 無し＝归档同一算法・N113/N115 同款）・JSON 键全 str（set/tuple 键禁）・CJK 出力は utf-8 落盘＋exit code 判定）
- **TestClient 完整链 true run 8165 行**（`/api/kundoku`・`db.save_kundoku` モックのみ＝night117_eval 工具と同一経路・归档産生経路そのもの）→ **vs night116_results_8165.json 全行 4 鍵 byte-identical gate（diff 0 行）**→ 基线再計算（禁抄旧数）→ d0_cache から **N113 run() 同式**で候补適用（guard 語义 `any(g in hb)` エンジン同型・`_apply_count`＝substring 置換＋longer マスク）
- N115 方法论坑位の適用実績：**seg=collections.defaultdict(float)** と **normalize_shinjitai 自挂**は ⑦ direct 層再現（3 発火行を `_kundoku_result_for(use_cache=False, seg=…)` で再現・`norm(normalize_shinjitai(kk))`＝API got byte-identical **3/3 ✓**）で実証。API 経路本体は response 層で normalize_shinjitai 済（ortho=True・backend/main.py:414/491）。

### (a) 項 7 重測値（guard 嗟・longer ()）

| 項目 | N113 記録 | N118 実測 | 判定 |
|---|---|---|---|
| 改写 | 3 | **3** | 一致 |
| 改善／変差／不变 | 3 / 0 / 8162 | **3 / 0 / 8162** | 一致 |
| 4000 内改写（改善/変差） | 3（3/0） | **3（3/0）** | 一致 |
| chars8165 | −3 | **−3** | 一致 |
| Δ8165 | −0.000367 | **−0.000367**（round6） | 一致 |
| Δ4000 | −0.001 | **−0.001** | 一致 |
| fired | enjaku-3・shika-1・shiwaonore-2 | **同左**（sorted 同一） | 一致 |
| per_row | 12→11・77→76・51→50 | **同左** | 一致 |
| pred_exact | 30/24 | **30/24** | 一致 |
| 幂等 bad | 0 | **0** | 一致 |
| census（exp 嗟乎/嗟夫/呜呼/于嗟/嗟哉・got 嗟・exp 嗟） | 3/0/0/0/0・12・12 | **3/0/0/0/0・12・12** | 一致 |
| census 拡張参照（exp 嗚呼/於嗟） | 7/0 | **7/0** | 一致 |

- **drift 0 項**（cmp_val 25 項全 OK）。N118 追加観測（N113 記録外＝本夜初測）：**exp_嗟や 0**（expected 側に嗟や を書く行はゼロ＝repl 嗟乎 への改写は exp 系全行に対して中立）・**got_嗟や 3**（改写 3 と一致＝**guard miss 0 行**〔got 嗟や ∧ 白文非嗟＝ゼロ〕）。
- per_row 明細（got は sim JSON byte コピー・歎詞周辺のみ抜粋）：
  - **enjaku-3 12→11**：got「陳渉は太く息みて曰く、**嗟や**、燕雀が安んぞ鴻鵠のを知りて志か。」／exp「陳渉太息して曰く、**嗟乎**、燕雀安くんぞ鴻鵠の志を知らんや、と。」（白文「陳渉太息曰、**嗟乎**、燕雀安知鴻鵠之志哉。」）
  - **shiwaonore-2 51→50**：got「…予譲して遁逃して山の中に曰く、**嗟や**、士は己を知る者たりて死す…」／exp「…曰く、**嗟乎**、士は己を知る者の為に死し…」（白文「…曰、**嗟乎**、士爲知己者死…」〔爲＝U+7232〕）
  - **shika-1 77→76**：got「…上は怒りて曰く、之を亨す。通して曰く、**嗟や**、冤なるか亨するなり。…」／exp「…通曰く、**嗟乎**、冤なるかな、亨らるるや、と。…」（白文「…通曰、**嗟乎**、冤哉亨也。…」）

### (b) 4000 分布（実施回帰 scope 判定）

- **発火 3 行全部 golden_4000 内**（enjaku-3・shiwaonore-2・shika-1・4000 外 0 行）＝実施時の回帰変化は**両口径に同時出現**（4000 diff 3 行・8165 diff 3 行・集合同一）→ 実施夜の golden 判定は **4000 口径の avgDist 数字が動く（13.455→13.454）**・8165 口径は avg 表示位不変（sum のみ −3）。

## 3. 决策材料

### 3.1 嗟や 来源（trace 実測・§3 判定の根拠）

- 3 発火行とも：**白文に嗟乎在り（hb 嗟乎=True）・expected に嗟乎在り・ENGINE raw に嗟や在り・全 21 stage 生存**。＝産出源は **udkundoku 引擎の读み層**（乎 の読み や＝疑問/詠嘆助詞読みの辞書出力）であり、規則链・新字体化層・N84/N116 夹注処理は関与しない（剥注記 branch 適用 False・normalize_shinjitai は嗟/乎/や を含む SHINJITAI_MAP 非在＝実測）。
- 既有規則の関与＝**ゼロ**（chain 表 21 函数を 1 函数ずつ適用し嗟や 存否を追跡・どこでも変化なし）。＝**实施形态は「ENGINE 出力への後処理規則 1 条」**に収まる。
- 語釈側の補足：glossary_lexicon_extra2.py:1018 に（嗟乎，ああ，感動詞）条目在り＝**語釈表示用**で kakikudashi 生成には関与しない（llm.glossary 経路）。「歎詞データ増強」は engine 辞書（udkundoku/unidic2ud 内部・site-packages）の話で**本リポジトリ外の改変**＝実施形態 (a)(b)(c) のどれにも属さない別工程（N94/N98 の「収録条件＝歎詞データ増強」記述の実体）。

### 3.2 实施形态三选一判定

| 形态 | 判定 | 根拠 |
|---|---|---|
| **(a) 新規則（新字母 Rule V）** | **採用** | 候补は新 (kana, repl, guard) 3 元組＝`("嗟や","嗟乎",("嗟",))`・guard 嗟 は guard_forms 単形（SHINJITAI_MAP 両方向に無し＝N113 H 门実測のまま）・字母規則追加の慣例位置＝**U と style_guard_followup の間**（N99 T・N104 U 先例）・鏈 1 行追加上下文で既有規則の挙動不変（嗟や site は他規則の鍵と重ならない＝trace 生存実測） |
| (b) 既有規則 guard 変体拡張 | **不適** | N107 項 4 先例＝**既有条目の guard tuple 扩形のみ**（guard タプル 2 変更・規則数不変・新規則系列不設）——嗟や→嗟乎 は**既有条目が存在しない**ので扩る対象が無い。R 表への条目追加は **test_night94_rule_r.py:130 `len(R_KANA_TO_KANJI)==1` 構造ロック**＋同 :87-88 **嗟や→嗟乎 拒案不复活 assert** の二重衝突（両锁とも R 函数単体への assert＝Rule V 新函数なら不触で済む） |
| (c) follow_map 式（N111 機構） | **不適** | 機構は「対位 token（こと系 莫-token）×白文 guard 字直後 1 字（後继字）」で repl 変体（莫き/莫し/莫からん/莫かる）を選ぶ。嗟乎 は**後继字による字形分化のない定形歎詞**（発火 3 行とも repl は常に嗟乎）＝follow_map の意味論が置けない。guard 嗟 の後继字（乎）は常に固定 |

### 3.3 実施夜の allowlist・回帰预期・API 契约

- **allowlist**：backend/kundoku_rules.py（V_KANA_TO_KANJI＋V_LONGER_WORDS＋style_kana_to_kanji_v＋style_fix_with_hakubun 链 1 行＝U 行 1254 と style_guard_followup 行 1255 の間）＋tests/（新 test_night1xx_rule_v.py・**tests/test_night111_followmap.py:274 链序リスト 18→19**）＋README 数字行＋tools/verify_readme_facts.py（归档源切替＋V 断言追加）＋NIGHT_ARTIFACTS 登記（新归档）。**backend/main.py は零改动**（規則链は kundoku_rules 内で完結・API 分流/夹注処理/レスポンス層不触）。
- **回帰预期**：diff 恰 3 行（enjaku-3 12→11・shiwaonore-2 51→50・shika-1 77→76）・計画外 0・欠落 0・変差 0・exact 24/30 不変・**golden_4000 13.455→13.454（sum 53820→53817）**・**golden_8165 13.454 維持（sum 109852→109849）**・pytest 511＋N・verify 26→27（N107 先例：归档源切替＋guard 断言追加 24→25 の同型）。
- **API 契约**：不触碰。response schema・text_type・note・hakubun 字段不変・kakikudashi 内容の変化は 3 行の预期改写のみ（レスポンス契約上は通常の変換結果変動・スキーマ無関係）。

### 3.4 三选一＋執行者建议（拍板はユーザー・本夜は実施しない）

| 選択肢 | 内容 | 根拠／リスク |
|---|---|---|
| **①破线実施** | 項 7 単独で実施夜（Rule V 1 条・収録線 Δ≤−0.001 を項 7 限定で撤廃する個別拍板） | 根拠＝0 変差・3/3 改善・幂等 bad 0・**4 夜 byte 稳定**（N94→N109→N113→N118）・**非 scan scramble patch**（N94 (b) 3〜5 行区新块＝歎詞データ類で、収録線が防ぎたい「scan 由来の過拟合 scramble」に該当しない）・guard miss 0・repl 構造冪等・実測飽和（got 嗟や 残量は発火 3 行で全部消える＝future 探索の残項なし）。リスク＝最小（diff 3 行・exact 不変）。**N113 §3 項 7 の収録条件「収録線撤廃（ユーザー拍板）」の該当肢そのもの** |
| ②打包 | 項 7＋毋系 ことなき→こと毋き（4 行・−4 字）＋per-guard combo こと勿く/こと毋く（5 行・−3 字）を 1 実施夜で一括（合計 −10 字・**Δ8165 ≈ −0.001225 で集計越え**） | 根拠＝1 回の拍板で在庫 3 族解消・合計では収録線超え。リスク＝**先例なし**（N99 T は 3 条だが当時の個々の測定が収録線クリア済み／N102 は combo を「収録線未達在庫化」と明記）・**各候补は依然個別には線未達**（集計越えは会計上の越えで、線の risk 管理目的を代替しない）・候补間の gate（0 変差/幂等/probe）は個別に要るので作業量は 3 夜分のまま・実施 12 行変化で回帰面が広がる・毋系/per-guard は N111 機構との第二 entry 候補で別設計判断が絡む |
| ③继续在庫 | 実施せず拍板表在庫のまま（次回在庫夜で再測更新） | 根拠＝収録線（N69 hezu −0.001）の規律維持。リスク＝3 行分の恒常的改善取り込み機会損失（Δ−0.000367 は小さいが 0 変差の純改善）・在庫再測コストが每夜発生 |

- **執行者建议＝①破线実施**（項 7 単独・Rule V 新字母）。理由＝項 7 は三候补中**证据最强**（四夜 byte 稳定＋0 変差＋構造冪等＋実測飽和）で、収録線の本来目的に抵触しない唯一の類型（歎詞データ欠＝辞書的欠落の後処理補填）。②を取るなら項 7 に毋系/per-guard の未確定リスクを束ねることになり、③は改善の取り込みを保留するのみ。**拍板・夜の開工はユーザー**（本夜は材料のみ）。

## 4. 工具与产物

- `tools/night118_sim.py`（TestClient 全链 8165 真跑＋byte-identical gate＋基线再計算＋候补測定＋trace＋direct 層再現＋census＋drift 对照・LF・331s・verdict PASS）＋ `eval/night118_sim.json`・`eval/night118_sim.txt`・`eval/night118_sim_run.txt`
- `eval/night118_pytest_start.txt`（开工 pytest 511）・`eval/night118_eval_4000_run.txt`（golden_4000 真跑 exit 0）・`eval/night118_eval_8165_run.txt`（golden_8165 真跑 exit 0）・`eval/night118_verify.txt`（verify 26/26 exit 0）・`eval/night118_probe_golds.txt`・`eval/night118_zai_rows.txt`・`eval/night118_n113_azaiya_read.txt`（勘察補助）
- SHIFT_LOG.md 心跳（开工 21:43＋進度＋收工・**LF 追加維持**＝N117 坑位④）・ACCEPT_LOG.md（accept 118 FAIL/PASS 两行とも残す＝N100/N104/N109/N113/N116/N117 先例）・eval/accept_night_118.json（final＝wrap-up 提交）
- ROADMAP.md 末尾 Night 118 行（形式「- 状態: DONE - Night 118(…」＝N113/N116 先例・N115 変体不使用）
- 禁碰区遵守：backend/（**diff=0 実測**）・词库（1531）・golden expected・README・tools/verify_readme_facts.py・tests/・tools/accept_night.py・REPORT_NIGHT98/109/113/115/116/117・night106–117 分支＝全部未動
- eval 出力は未跟踪新ファイルのみ（既跟踪归档 night116_results_*.json は読み専用＝byte-identical gate で消費・禁覆写遵守）

## 5. 坑位

1. **链前三函数は hakubun を取らない**（style_modern_kana・style_drop_wa_before_iwaku・style_dedup_shite_soshite_guarded＝(text) のみ）——trace の一律 (cur, text) 呼びで TypeError 1 回（初跑 331s をロス）。chain 表は has_hb フラグ付き三項に。N111 テストの链序 regex `t = (style_\w+)\(t, hakubun\)` が「hakubun を取る 18 函数」だけを数えるのと整合（本夜の trace 21 stage＝前 3＋18）。
2. **drift 対照の cmp_val は「記録に無いキー」で None 対比較すると偽 drift**（初版で pred_exact を OLD に入れ忘れて偽陽性 2 回の恐れ）——対照キー集合を実測 JSON から先に揃える。新観測キー（exp_嗟や/got_嗟や）は cmp_val を通さず pr 別記（drift 計数から除外）。
3. **TestClient 8165 リクエストの INFO httpx2 ログが run log を巨大化**（N117 run txt 同款 953KB 級）——読みは `grep -v INFO:httpx`・成否判定は tail＋exit code（既知坑の本夜再確認）。
4. **`from backend.main import ENGINE` は TestClient with ブロック「後」に実行**（lifespan 完了後にグローバル ENGINE が入る・ブロック内 import は None を束縛する恐れ）——本夜は trace/direct ともブロック後に import。N115 は `_load_engine()` 明示呼び出しで同問題を回避（別解）。
5. **爲 (U+7232) 字形防护の運用形**：発火行 shiwaonore-2 の白文は 爲（U+7232）・expected は「為」（U+70BA）——**sim JSON からの byte コピー転記**で手打ちゼロにした（N113 §3「N98/N109 の例示字形 爲→为 slip」坑の恒久化・コードポイント併記）。
6. 継承坑位（N115/N116/N117）：seg=defaultdict(float)（direct 層呼び出し時のみ）・normalize_shinjitai 自挂・JSON dump に set/tuple 键禁（键先转 str）・CJK console redirect は mojibake＝UTF-8 落盘＋exit code 判定・多行 python -c 禁・SHIFT_LOG は **LF 追加**（N117 坑位④）・心跳行形式は「HH:MM N118 …」＝N114 形（N117 坑位①）・PowerShell 5.1 `&&` 禁（Git Bash 使用）。

## 6. 验收

- 回帰门（产品代码零改动＝数字全数不動）：pytest **511 passed**（23.37s）・golden_4000 **13.455/24/0 diff 0 行 exit 0**（tools/night117_eval_4000.py・TestClient 真跑 vs night116 全行 byte-identical）・golden_8165 **13.454/30/0 sum 109852 diff 0 行 exit 0**（tools/night117_eval_8165.py 同款）・verify **26/26 exit 0**・词库 **1531 不動**
- accept 118：提交前试跑 FAIL＝repo_clean 1 項のみ（設計行為・N96/N100/N104/N107/N109/N113/N116/N117 先例・FAIL 行も ACCEPT_LOG に残す）→ 主提交後终跑 **PASS fail=0 skip=1**（skip=eval_integrity＝報告-only・NIGHT_ARTIFACTS[118] 不登記＝N98/N102/N103/N106/N109/N113/N115 先例）
- 分支 night118-item7-decision 两提交：主提交＝本报告所在提交＋wrap-up＝次提交（ACCEPT_LOG FAIL/PASS 两行＋eval/accept_night_118.json final＋SHIFT_LOG 收工心跳）・**未合 master・未推远程**・master e6f01d0 未動
- 拍板表正文未動（REPORT_NIGHT113 §3 が現行表・項 7 行は在庫のまま＝本夜は N113 §3 項 7 在庫残の再測値と本報告 §3 の三选一材料でユーザー拍板待ち）
