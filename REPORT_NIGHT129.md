# REPORT_NIGHT129 — Night 129：词库 2 区 burn chain（N89 方法论续跑・批 1-4 完成・批 5-6 partial＝硬停线超过）

执行者：ZCode（单会话）。分支 `night129-lexicon-zone2-burn`（自 master `228a481`＝N128 wrap-up 分出）。主仓 D:\kanbun-kakikudashi・不推远程（合完等用户手推）。禁 OCR、禁 guwenbert、网络＝weblio 辞書页のみ（N89 同款）。U+7232 字形防护：本报告与生成词条は U+7232 非含有（コードポイント表記のみ）。

## 0. 结论（先说）

1. **本夜＝词库 2 区 burn chain、批 1〜4（rank 500-2499・2000 形）完成＝词库 1529→2067（extra2 1031→1569・収録 538／排除 1462）**。挖矿双基线验证（`tools/night129_freq.py`）：Phase1＝N89 時点基线 1969 で zone2 **3074 再現**・[0:500]＝night89_candidates 語形順序完全一致；Phase2＝現行基线 2467 で残余 **2574＝Phase1[500:] 順序一致**（rank 500..3072・N89 番号継続・batch＝500 形切片：500×5＋74）。N127 死条目 2 条は `night127_decisions_dead.json` から程序化復元。
2. **每批批验收全绿**：pytest 533→**563 passed**（＋30＝batch1/2/3/4 各 7 条＋totals 2 条）・verify **28/28**・golden_4000 **13.453/24/0 sum 53813**・golden_8165 **13.453/30/0 sum 109843**＝**各批ごとに** night122 归档 vs 全行 byte-identical diff 0 行（语料形のみ追加で出力零影響の実測・`tools/night128_eval_*.py` assert-only 复用・不写归档）。
3. **硬停運用の如实記録**：批 3 检查点（2026-11-30 02:36）の後、机器休眠推定で时钟が **2026-12-01 11:31** まで跳変（任務書 09:00 硬停線を超过）。在线恢复後の指示「继续」を以て**批 4 の検証收尾のみ**実施（批 4 判定/build は硬停線前の 02:23-02:40 台に済み）・**新批（批 5/6）は開かず**。批 5/6（rank 2500-3073・**2074 形**）＝**partial**（weblio 抓取未実施・cache 2000/2574）＝ユーザー拍板待ち。
4. **accept 129＝终跑 PASS fail=0 skip=0（50.5s・七门全绿）**・试跑 FAIL（11:43:09 fail=1＝repo_clean 1 項設計行為）両行 ACCEPT_LOG 残置。NIGHT_ARTIFACTS＝**129 登记**（`night122_results_4000.json`・归档源维持＝N112/N114/N117/N120/N123/N125/N127/N128 先例）。
5. **本夜分支 6 提交**（批 1 `51e1088`・批 2 `196b373`・批 3 `492abeb`・批 4 `ab8725d`・登记 `e75d584`・wrap-up）**未合 master・未推远程**（origin/master=007ff81・rev-list 超前 **15**＝N128 链 9＋本夜 6＝等你手推）。

## 1. 开工核验（2026-11-30 00:40-00:47）

- `git checkout master`：HEAD＝**228a481**（N128 wrap-up・REPORT_NIGHT128 §0 SHA 一致）✓・`pytest tests -q`＝**533 passed 32.30s** ✓・已跟踪文件零改动 ✓
- origin/master＝**007ff81（rev-list 超前 9 実測）**＝N128 合并夜链（N126 两＋N127 两＋N128 五）✓
- 分支 `night129-lexicon-zone2-burn` 新建 ✓・SHIFT_LOG 开工心跳（`tools/night129_hb.py`＝night128_hb v2 克隆・00:47・LF 二进制追加）
- **任务书指 N124 §4.2 に 2574 の直接記述なし**（§4.2＝旧账 12 項表）→ 2574 の実源＝N89 §1.1 zone2 総量 3074−N89 已判 500＝REPORT §6 偏差注记（N125 坑位①「预估以実測为准」の適用）
- 移交阅读：REPORT_NIGHT89（2 区方法论全文：形源＝golden_8165 汉字 run 2-8 字文書頻度 zone2・查法＝weblio 聚合页・收录标准＝辞書＋语料双证据门・工具链＝freq/weblio/digest/compact/judge/audit/build・验收＝pytest/golden/verify）＋REPORT_NIGHT124 §4.2＋REPORT_NIGHT128 §0

## 2. 逐批结果（§0 表・任務書 §2 項目順）

| 批 | rank | 形数 | 収録 | 排除 | 词库总数 | pytest | golden_4000 | golden_8165 | verify | 检查点 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 500-999 | 500 | **241** | 259 | 1770 | 540 | 13.453/24/0 diff 0 | 13.453/30/0 diff 0 | 28/28 | `51e1088` |
| 2 | 1000-1499 | 500 | **248** | 252 | 2018 | 549 | 〃 diff 0 | 〃 diff 0 | 28/28 | `196b373` |
| 3 | 1500-1999 | 500 | **29** | 471 | 2047 | 556 | 〃 diff 0 | 〃 diff 0 | 28/28 | `492abeb` |
| 4 | 2000-2499 | 500 | **20** | 480 | 2067 | 563 | 〃 diff 0 | 〃 diff 0 | 28/28 | `ab8725d` |
| 5 | 2500-2999 | 500 | — | — | — | — | — | — | — | **未实施（partial）** |
| 6 | 3000-3073 | 74 | — | — | — | — | — | — | — | **未实施（partial）** |

- **収録 538 内訳**＝noun 445／proper 52／verb 4／modifier 37／function 0。排除 1462＝404・構文断片（X曰 呼称部・X+有/無・数え構文・主語＋動詞連接・四字構文）が主力＝N89 §1.3 断片系予測の通り（批 3/4 で顕在化：len 3-4 字区は収録率 6%/4%）。
- 判定特色：双読み併記（幾度・弓箭・柳色・微風・海風・白波・白雪・白鳥・相対・落魄・長夜・甲子 等＝N89 一月先例）；多义語の义選択（心中＝しんちゅう 义のみ・成功＝せいこう 义のみ・明王＝めいおう 賢王义・愛敬＝あいけい＝あいぎょう 义・東海＝とうかい・江陵＝中国义・河東＝黄河东义）；植物名辞典 3 条収録（蒹葭・石蘭・酴醿＝N82 許可済線）＋2 条対位せず排除（細草・花枝）；実用日本語表現辞典許可済成語（剛毅木訥・勇猛果敢・天網恢恢・巧言令色・破天荒・大器晩成 等＝DE 手差し）；字形变体両収（戦戦兢 kkd 形〔批 3〕＋戰戰兢 hb 旧字形〔批 4〕＝同読み同义）；sense-mismatch 排除（関西＝日本三関义・長門＝山口県义・老生＝歌舞伎役柄义・食尽＝日月食义・風来＝通りすがり义・天地明察＝小説名义・愛人/知人＝現代义）；解析 artifact 排除（我先・日高・民具・本立・東郷・神知・道生・舟止・風来）。
- **U+7232 字形防护 2 件実動**：無爲〔rank 2090〕＝大辞泉 ぶい【無為】条目実在も语料字形自体に U+7232 を含むため**排除**（将来拍板項：コードポイントエスケープ収録の可否）；無執〔rank 2089〕＝CE の白文サンプルに U+7232 含有→**□ 哨兵置换で収録**。候補 2574 中 U+7232 含有＝40 形（批 5/6 区に 30 形集中＝判定時注意）。

## 3. fallback（未触发・硬停運用の記録）

- 任務書 fallback 条件＝「2 区跑完仍未到 09:00 时」——2 区は未完（残余 2074 形）で硬停線（11-30 09:00）を超过したため **fallback ①②③ いずれも不該当・未実施**。
- 硬停経過＝批 1-4 判定/build/検証は 11-30 00:47-02:40 台に連続実施（SHIFT_LOG 00:47/01:40/01:48/02:10/02:36/02:37・批 3 まで检查点 committed）。02:36 以降机器休眠推定で无活动、12-01 11:31 に再開（ユーザー「继续」指示）→ 批 4 の未了検証（tests 修復・pytest/verify/golden・检查点提交）のみ実施して新批不開。**批 5/6 partial の再開方法**＝`tools/night129_weblio.py 2500 500`（批 6 は 3000 74）→ digest/compact → 判定（本报告 §2 判定特色と §4 坑位③④ を踏襲）→ `night129_build.py 5/6` → tests/test_night129_batch5/6＋totals 更新 → 批验收。工具链・候補 JSON・判定体裁はすべて残置済みで再開可能。

## 4. 坑位（本夜発生＋継承運用）

1. **build 事後 U+7232 gate は append 後に発火**（append_to_extra2 が先に extra2 を書く→gate fail でも追記が残留）→ 失敗時 `git checkout -- backend/glossary_lexicon_extra2.py` で revert して再跑（批 1-3 が済コミット済みだったため安全・未コミット夜では非冪等に注意＝N127 build 非冪等教訓の N129 版）。修正は decisions 側（無執 CE 哨兵置换）で再走＝3 回目で PASS。
2. **U+7232 の字面断言は三重转义（JSON→bash heredoc→Python）で実字形化する**＝`"\u7232"` リテラル検査が `chr(92)+'u7232'` 連結なしでは不可能（本夜 1 fail→chr(92) 方式に統一）。テストの U+7232 断言は **include の word/reading/meaning のみ**に限定（exclude reason は記録＝N128 坑位② 継承）。
3. **総数断言は批跨ぎで壊れる**（batch1 の totals テストが 1770 を固定→批 2 build で破綻）→ `tests/test_night129_totals.py` に集約（N_N129 一箇所追記のみ・批別テストは集合断言に限定）＋ 既存 night79/80/82/89/127 系は累計値の機械的伴随置换（各批で 7 文件）。
4. **test_night79 dual-evidence glob だけが night129_decisions を読む**（test_night80/82/89 は「本波追加条目が本波底稿に在る」限定计数のため glob 追加すると hits 計数が破綻→追加して revert・全量覆盖は test_night79 が担う）。
5. **判定ファイルの pipe 列数**＝I 行は 7 欄（`rank|word|V|cat|reading|meaning|note`）・X 行も 7 欄（`rank|word|X||||reason`）— 初回 35 行「列数!=7」・rank/word 不一致 1 件（圣人云→聖人云）・DE: 必要 4 件（楓樹・粒粒・剛毅木訥/勇猛果敢/天網恢恢）を judge 展開器の機械検証が全捕捉＝audit COMPLETE まで回す運用（N89 §3 方法注记⑤ 継承）。
6. **README/ROADMAP 計数は每批機械伴随**（README テスト行・词库数 3 箇所＝verify 28/28 の前提；ROADMAP 行の分類计数を誤記→wrap-up で小片段訂正・訂正履歴は本節に記録）。
7. 継承運用：CJK は落盘→Read（console 直出禁）・SHIFT_LOG v2 追記式＋blob HEAD 指定・長跑 exit code 判定・pytest と真跑 serial・字形裸書き回避（生成文 U+7232 非含有・無爲 は語形自体が対象のため判定で処理）・clone/checkout 後の autocrlf 注意（blob 比較は行尾正規化）。

## 5. 验收（交付順）

- accept 129：试跑 **FAIL**（2026-12-01T11:43:09・fail=1 skip=0・44.0s＝repo_clean 1 項設計行為・六门既緑）→ 登记 `e75d584` → 终跑 **PASS fail=0 skip=0（50.5s）** 七门全绿＝repo_clean／pytest **563 passed＝563 collected**／eval_integrity（NIGHT_ARTIFACTS[129] 登記済み・night122_results_4000.json 真跑）／rule_regression／engine_smoke／perf_envelope／order_rate（off 98.57% on 98.63%・基线差 +0.00pp）。**両行 ACCEPT_LOG 残置**（N100〜N128 先例）・eval/accept_night_129.json は终跑値。
- 词库实测＝old 207＋extra 291＋extra2 **1569**＝_ORDERED_ALL **2067**（test_night129_totals 2 条＋night127 分解断言で担保）。
- 分支 night129-lexicon-zone2-burn **6 提交**（`51e1088`/`196b373`/`492abeb`/`ab8725d`/`e75d584`/wrap-up）＝**未合 master・未推远程**（origin/master=007ff81・rev-list 超前 **15**＝等你手推）。

## 6. 待拍板（ユーザー判断事项）

1. **批 5/6（2074 形）の継続要否**——工具链・候補・判定体裁は残置済み（REPORT §3 の再開手順）。U+7232 含有候補 30 形がこの区に集中（無爲 型＝辞書条目実在も語形に U+7232 → 収録可否＝コードポイントエスケープ収録の新拍板が必要）。
2. **無爲〔U+7232 語形〕の扱い**＝大辞泉 ぶい【無為】条目は実在・语料も老子の核心語。収録する場合は word を「無□」でなく実字形にする必要＝\u7232 エスケープ登録の機構拍板（N127 㡯 U+386F は語形自体が U+386F で削除された先例・参照）。
3. 硬停線超過の運用确认（本夜は在线指示「继续」で批 4 收尾のみ実施・批 5/6 は不開＝この解釈で妥当か）。
