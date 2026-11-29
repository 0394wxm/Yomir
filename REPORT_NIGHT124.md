# REPORT_NIGHT124 — 在庫夜（拍板表折叠＋ROADMAP 格式统一＋全在庫重测・報告-only・ZCode 单会话）

执行者：ZCode（单会话）。任务书：在庫夜（N113 先例）。只改文档与工具，不改 backend、不改 tests、不改拍板表以外的报告、不推远程。分支 night124-inventory 自 master 18b5a10 分出。

## 0. 结论（先说）

1. **本夜＝報告-only 在庫夜・全验收 PASS**：拍板表折叠（REPORT_NIGHT113 §3）＋ROADMAP 格式统一＋全在庫重测（sim-first・N113 方法论）＋旧账 12 項定状態。**backend／词库／golden expected／tests／拍板表以外的报告＝一字未改**（真跑 serial・長跑 exit code 判定・N119/N110 坑位継承）。
2. **拍板表折叠＝恰 3 行 diff**（REPORT_NIGHT113 §3・行 82/83/85）：項 7→**已実施（N119 Rule V・master 自 N120）**・項 9→**已実施（N116 剥夹注・master 自 N117）**・項 6 在庫残①毋系→**已実施（N122 follow entry・master 自 N123）**——数値はいずれも**元夜報告原文からの逐位転記**（N119＝pytest 519・golden 两口径 13.454・diff 恰 3 行 enjaku-3 12→11・shiwaonore-2 51→50・shika-1 77→76・verify 27/27／N116＝Δ−82／8165・rikutou59-2 224→155・soji07-6 36→23・4000 diff 0・pytest 511・verify 26/26／N122＝Δ−6／8165（−0.000735）・Δ−4／4000・diff 4 行 ichijicho-1 15→13・rongo1125-1 33→31・shindoku-1 32→31・daigaku06-1 12→11・pytest 526・verify 28/28）。**項 6 状態核对＝不動**（発火 15 行/変体 5 行/改善 4 行/変差 rikutou26-5 1 行拍板許容の現行表記は N111 原文「変差新增 0 行・rikutou26-5（53→54）＝拍板許容行のまま維持」（§0-1/§0-2）と同一事実＝唯一の変差行が拍板許容済行で新增ゼロ）。**項 8 行・(c) 行・変更日志＝一字不動**。改后核对＝diff 恰 3 行（全て §3 表内）・新文の「在庫」は項 6 在庫残②判错 3 行のみ・項 7/9 行は在庫語消滅＋夜号＋数値付き・**U+7232 字形守恒 blob 4→4 実測**。**变更日志（N109 §3 → N113 §3）は歴史記録として不動**（N98/N109 歴史記録不変先例・N113 時点の記述のまま＝N124 折叠は ROADMAP Night 124 行＋本報告に記録・grep 核对の「在庫」対象は表の現行セル）。
3. **ROADMAP 格式统一**：Night 115 行（146 行目・N116 合并で原样带入され本夜が初触碰）に前缀「- 状態: DONE - 」補完＝**恰 1 行 diff・13 字符追加・行体 byte 不動**（前缀は Night 116 行から実測取得の 13 字符）＋Night 124 行追加（末尾・標準形式带前缀・1 行 2931 字符）。working diff＝恰 2 行（1 変更＋1 追加）。
4. **全在庫重测＝tools/night124_sim.py（night121_sim 方法论克隆・文件名 token 交換・基线 night122・assert-only・backend 零改動）・210s・verdict PASS・drift 0 項**：①TestClient 全链 8165 真跑→②vs night122_results_8165.json **全行 byte-identical（diff 0 行）**→③基线再計算＝禁抄旧数（**8165 13.453/30/0 sum 109843・4000 13.453/24/0 sum 53813**）→④词库 gate **209+291+1031=1531**（night102_sim S3 同式）→⑤census＝**got 残 ことなき 0 行（N122 実施済）**・ことなく 残 5 行（白文守り字構成 毋1勿4）・勿かれ 42・莫かれ 88（post-N111 口径維持）・got 毋 14（10+4）→⑥**現値確認 17 行 gate 全对**（項 7＝11/50/76・項 9＝155/23・毋系＝13/31/31/11・判错 3 行＝54/28/63・combo 5 行＝58/12/45/122/22・night122 归档実測取得）→⑦**零触碰链延長＝combo 5 行 got night111↔night119↔night122↔live byte 同一**＋毋系 4 行 night119 15/33/32/12→night122/live 13/31/31/11＋変体文本実在＝N122 実施証拠→⑧**item 8 combo 重測＝b1 こと勿く 4 発火 2 改善 0 変差 −0.000245・b2 こと毋く 1 発火 1 改善 0 変差 −0.000122・combo 5 発火 3 改善 0 変差 Δ−0.000367（−3 字）・Δ4000 −0.001・構造行 rikutou21-2 122→122・koshi19_01-8 22→22 維持・幂等 bad 0・pred_exact 30/24**＝N113→N121 記録の実跑再確認・収録線 N69 Δ≤−0.001 未達のまま在庫→⑨drift 对照（N121 記録 b1/b2/combo 全項）＝**drift 0 項**。
5. **判错 3 行 d0 重核＝rongo1442-1 54・tonan-1 28・utsuryo03-7 63**（sim ⑥ 現値確認＋night122 归档実測の両立・**機構外・文法構造差・不入捆綁数学＝N113 §2(d) 一致**・N111→N119→N122 と 3 归档不変）。
6. **旧账 12 項定状態（只读已存報告・不新掘不実施）＝仍在庫 10・已閉鎖 2・須另夜 0**：仍在庫＝N79 同語彙 3＋Wikipedia 8（拍板待ち・已按現状入库）・N80 Wikipedia-only 4（翻案可拍板待ち）・N82 Wikipedia-only 20（同款）・N89 Wikipedia-only 10＋未許可専門辞典 9（同款）・死条目 5（N76 §3.3・削除/保持拍板待ち）・玷く（N75 idx135・古語辞典级来源待ち）・活用形展开（N75 §3・拍板待ち残課題）・N77 §5 六处差异処理（処理済・定案拍板待ち）・flaky test_ocr_batch_progress（N74/N77 先例・対策を行うなら別夜）・评测偏科（N72 ⑯ 観測記録・別工程）／已閉鎖＝D6 sidecar 去向（REPORT_DAY6 完成・去向登記 REPORT_DAY8・N115/N116 拍板①で注记 sidecar 不実施確定）・N84 夹注残渣（N116 剥夹注実施・残差＝対齐ずれ语料整形別課題）。明細＝§4 总表。
7. **验证全绿**：pytest tests -q＝**526 passed**（19.46s・0 新增＝tests 一字未改）・golden_4000＝**13.453/24/0 sum 53813・vs night122 全行 byte-identical diff 0 行 exit 0**（tools/night123_eval_4000.py assert-only 复用・不写归档）・golden_8165＝**13.453/30/0 sum 109843・diff 0 行 exit 0**（同款）・verify＝**28/28 exit 0**（tools/verify_readme_facts.py・归档源 night122 維持）・词库＝**209+291+1031=1531 不動**（sim ④ gate）。
8. **accept 124＝试跑 FAIL（repo_clean 1 項のみ設計行為 40.3s・六门既緑）→ 终跑 PASS fail=0 skip=1**（skip=eval_integrity＝**報告-only・NIGHT_ARTIFACTS 不登記**＝N113/N118/N121 先例・兩行とも ACCEPT_LOG 残置）。分支 night124-inventory 两提交（主＋wrap-up）**未合 master・未推远程**。

## 1. 开工核验

- `git checkout master`：HEAD＝**18b5a10**（N123 wrap-up）✓・`pytest tests -q`＝**526 passed**（18.39s）✓・已跟踪文件零改动 ✓（untracked は歴夜 eval 産物のみ＝従来どおり触らず）
- origin/master＝**18b5a10**（**rev-list=0 実測**＝ユーザーが N123 链 9 提交を push 済み）✓
- git 身份：user.name=wang・user.email=wang@localhost（設定済み確認）
- 分支 `night124-inventory` 自 master 分出 ✓
- SHIFT_LOG.md 开工心跳 **17:16** 追加（tools/night124_hb.py＝night123_hb v2 克隆・**HEAD 指定** blob 原字节・v2 追記式＝N122 坑位①修正継承・行形式「YYYY-MM-DD HH:MM N124 …」＝N114 形）
- 移交阅读：REPORT_NIGHT113 §2/§3（在庫夜方法论＋拍板表全文）＋REPORT_NIGHT111 §0（項 6 数値）＋REPORT_NIGHT116 §0/§3（項 9 数値）＋REPORT_NIGHT119 §0/§3（項 7 数値）＋REPORT_NIGHT121 §2/§3（毋系・combo 重測）＋REPORT_NIGHT122 §0/§3（毋系実施数値）＋REPORT_NIGHT123 §0（合并確認）読済（git show 落盘→Read＝CJK console 直出禁）
- U+7232 字形防护：生成文（報告・ROADMAP N124 行・commit 文）は字形裸書き禁止（コードポイント表記のみ）・REPORT_NIGHT113.md の U+7232 総数 blob 4＝working 4 実測（折叠 diff 行にも新規裸字形なし＝night124_check_fold.py 断言）

## 2. 拍板表折叠（REPORT_NIGHT113.md §3）

- 方法＝**小片段置换**（Edit 3 回・いずれも 1 行丸ごと置換）・diff＝**恰 3 行**（L82 項 6 在庫残 cell・L83 項 7 行・L85 項 9 行・eval/night124_check_fold.py 断言＋git diff 3 insertions/3 deletions 実測）・他行（1a〜5・6 状態/根拠夜・8・(c)・表頭・変更日志）＝一字不動
- **項 7**：「**在庫**」→「**已実施（N119 Rule V・master 自 N120）**」・数値＝N119 原文（pytest 519 passed・golden 两口径 13.454〔4000 sum 53820→53817・8165 sum 109852→109849〕・diff 恰 3 行＝enjaku-3 12→11・shiwaonore-2 51→50・shika-1 77→76・verify 27/27・変差 0）・収録根拠＝ユーザー 2026-11-28 点选 N118 §3.4 選肢①（破线実施）・根拠夜链に N113→N119→N124（折叠）追記
- **項 9**：「**在庫**」→「**已実施（N116 剥夹注・master 自 N117）**」・数値＝N116 原文（Δ−82／8165 sum 109934→109852・rikutou59-2 224→155・soji07-6 36→23・4000 diff 0＝全行 byte-identical・pytest 511 passed・verify 26/26）・残差＝内容対齐ずれ（rikutou59-2＝exp は白文第 2 段のみ・soji07-6＝exp は尾段のみ）＝语料整形別課題（N115 §2(B)/N116 §3）
- **項 6 在庫残①毋系**：「4 行在庫（Δ−0.000490・N111 4 元組と同型の第二 entry 候補）」→「**已実施（N122 follow entry・master 自 N123）**」・数値＝N122 原文（Δ−6／8165 sum 109849→109843（−0.000735）・Δ−4／4000 sum 53817→53813・diff 4 行＝ichijicho-1 15→13・rongo1125-1 33→31・shindoku-1 32→31・daigaku06-1 12→11・pytest 526 passed・verify 28/28・変差 0）・**①②構造維持**（(c) 行の「項 6 在庫残②へ分離記載」参照が寿命のまま有効）・**在庫残②判错 3 行は原文どおり不動**
- **項 6 状態核对＝不動判定**：現行「発火 15 行/変体 5 行/改善 4 行/変差 rikutou26-5 1 行拍板許容」は N111 §0-1「**変差新增 0 行**」＋§0-2「**rikutou26-5（53→54）＝拍板許容行のまま維持**」と同一事実の表記（唯一の変差行＝拍板許容済行・新增ゼロ）＝任務書「已对则不动」該当・そのまま残す
- **項 8 行＝一字不動**（在庫残 per-guard combo・5 発火 3 改善 0 変差・Δ−0.000367・線未達・構造 2 行＝rikutou21-2・koshi19_01-8〔N109 订正済行名のまま維持〕＝本夜 (iii) 重測 drift 0 で数值確認済み）・**(c) 行＝一字不動**（残＝判错 3 行参照）
- **grep 核对**：表の現行セル内「在庫」＝L82（在庫残＝②判错 3 行）・L84（項 8 在庫残 combo）・L86（(c) 残＝判错 3 行）のみ・L83/L85（折叠行）は在庫語消滅＋夜号＋数値付き＝**任務書「在庫只剩項 8 combo 与判错 3 行相关表述」成立**。变更日志（L88-95・N109 §3 → N113 §3 の過渡記録）は歴史記録として不動（N98/N109 先例・在庫語を含むのは N113 時点の記述＝本夜の折叠記録は ROADMAP Night 124 行と本報告が担う）
- U+7232 守恒：blob 4 字＝working 4 字（折叠 3 行の新規裸字形 0）

## 3. ROADMAP 格式统一

- **Night 115 行**（146 行目）：前缀「- 状態: DONE - 」補完（**13 字符・Night 116 行から実測取得の同款 prefix**）・行体 2576→2589 字符＝**byte 不動**（eval/night124_roadmap_prefix.py 断言：pre-edit drift 0・post-edit 恰 1 行）＝N116 合并で原样带入された行の初触碰
- **Night 124 行**（末尾・152 行目）：標準形式带前缀 1 行 2931 字符追加（eval/night124_roadmap_append.py 断言：恰 2 行差＝N115 変更＋N124 追加・U+7232 非含有断言）
- 本提交後 `git show night124-inventory:ROADMAP.md` で N115 前缀在位＋N124 行在位を再核对（§6）

## 4. 全在庫重测（sim-first・N113 方法论）＋旧账总表

### 4.1 sim（tools/night124_sim.py・210s・verdict PASS・exit 0）

- **方法论**＝night121_sim.py の程序化克隆（**ファイル名 token 交換** night121→night124・**基线 night119→night122 归档切替**・毋系 N122 実施済みに伴う census 変更＝ことなき残 gate 0 行・毋系/捆綁候补と follow 探索の削除＝実施済み・**現値確認 17 行 gate 新設**・零触碰链 3 归档延長）・assert-only・sim 層・backend 一字不动・lev＝纯 Python 回退（.night72_deps 無し＝归档同一算法・N86/N98/N111/N113/N121 先例）・出力 eval/night124_sim.json＋night124_sim.txt＋night124_sim_run.txt（归档不書き出し）
- **G0 归档前提**：8165/4000 行序・包含・白文/expected 一致・night122 summary 自报 13.453/30/0/sum 109843・13.453/24/0/sum 53813 → PASS
- **① 真跑**：TestClient 全链 8165 行（/api/kundoku・db.save_kundoku モックのみ）・約 200s
- **② byte-identical gate**：vs night122_results_8165.json 全行 4 鍵＝**diff 0 行**
- **③ 基线再計算（禁抄旧数）**：8165 **13.453/30/0 sum 109843**・4000 **13.453/24/0 sum 53813**＝归档自报と一致
- **④ 词库 gate（night102_sim S3 同式）**：core 500（old 209）＋extra 291＋extra2 1031＝**_ORDERED_ALL 1531** ✓
- **⑤ census（N122 実施後）**：got 残 ことなき **0 行**（N122 で 4 行変換済）・got 残 ことなく **5 行**＝['koshi19_01-8', 'p-haigun-1', 'rikutou04-2', 'rikutou21-2', 'toushisen080-8']・白文守り字構成 **毋1勿4**（p-haigun-1 毋・他 4 行勿＝N102 記録）・勿かれ **42**・莫かれ **88**（post-N111 口径維持）・got 毋 **14**（night119 口径 10＋N122 実施 4）・exp 毋 15・hb 毋 16・exp 毋かれ 9・exp 毋き 2
- **⑥ 現値確認 17 行 gate 全对**（night122 归档実測取得＝eval/night124_extract_d.txt・byte-identical gate と独立の転記誤り検出）：

| 行群 | 行 | d（本夜実測＝归档） |
|---|---|---|
| 項 7（N119 Rule V） | enjaku-3・shiwaonore-2・shika-1 | **11・50・76** |
| 項 9（N116 剥夹注） | rikutou59-2・soji07-6 | **155・23** |
| 毋系（N122 follow entry） | ichijicho-1・rongo1125-1・shindoku-1・daigaku06-1 | **13・31・31・11** |
| 判错 3 行（機構外） | rongo1442-1・tonan-1・utsuryo03-7 | **54・28・63** |
| combo 5 行（在庫） | p-haigun-1・toushisen080-8・rikutou04-2・rikutou21-2・koshi19_01-8 | **58・12・45・122・22** |

- **⑦ 零触碰链延長＋毋系実施証拠**：combo 5 行 got＝night111↔night119↔night122↔live **byte 同一**（N111 以後の全夜で item 8 在庫行零触碰継続）・毋系 4 行＝night119 d 15/33/32/12（実施前＝N121 記録値）→night122/live **13/31/31/11**＋got 変体文本実在（ichijicho-1/rongo1125-1＝こと毋かれ〔後继字 吾〕・shindoku-1/daigaku06-1＝こと毋き〔後继字 自〕）＝**N122 follow entry 実施の証拠**
- **⑧ item 8 combo 重測**（N113 run() 同式・guard 語义 any(g in hb) エンジン同型）：

| 候补 | 発火 | 改善 | 変差 | Δ8165 | Δ4000 | per_row |
|---|---|---|---|---|---|---|
| b1 こと勿く（guard 勿） | 4 | 2 | 0 | −0.000245（−2 字） | −0.000 | rikutou04-2 45→44・toushisen080-8 12→11・rikutou21-2 122→122・koshi19_01-8 22→22 |
| b2 こと毋く（guard 毋） | 1 | 1 | 0 | −0.000122（−1 字） | −0.000 | p-haigun-1 58→57 |
| **combo**（b1+b2） | **5** | **3** | **0** | **−0.000367（−3 字）** | **−0.001** | 上記 5 行・4000 内 2（p-haigun-1・toushisen080-8） |

- 構造 gate：b1∪b2＝combo 発火集合 ✓・**構造行 rikutou21-2 122→122・koshi19_01-8 22→22 維持**（発火するが d±0＝N109 订正済行名）・冪等 bad 0（b1/b2/combo）・pred_exact 30/24 不変・pred golden＝4000 13.453（sum 53813→53811）・8165 13.453（sum 109843→109840）＝**収録線 N69 Δ≤−0.001 未達のまま在庫**（単独 −0.000367）
- **⑨ drift 对照（N121 記録・報数制）**：b1/b2/combo の 14 項＋per_row＋yukare 42＝**全項一致・drift 0 項**＝任務書「drift 0（vs N121）」成立

### 4.2 旧账 12 項定状態总表（只读已存報告・不新掘不実施）

| # | 旧账項 | 状態 | 源（報告§） | 次の一手 |
|---|---|---|---|---|
| 1 | N79 同語彙 3 条＋Wikipedia 8 条 | **仍在庫**（已按現状入库・拍板待ち） | N79（同語彙路子・404 ありのまま記録）→N82 §0→N89 §0「一字未動」 | ユーザー拍板（認めるか削るか＝削れば词库 1531→戻る分あり） |
| 2 | N80 Wikipedia-only 4（令尹・元王・宰我・大象） | **仍在庫**（保守排除・翻案可拍板待ち） | N80 §0-3・排除 239 分类 | 後日承認なら翻案可＝ユーザー拍板 |
| 3 | N82 Wikipedia-only 20（斉王・昌意…尾生） | **仍在庫**（同款） | N82 §0-3・排除 250 分类 | 同上 |
| 4 | N89 Wikipedia-only 10（一経・上六…小白）＋未許可専門辞典 9 | **仍在庫**（同款） | N89 §0-2/§34・排除 270 分类 | 同上（読みの対位判別有効＝N89 方法注记） |
| 5 | 死条目 5（鼓腹撃壌・三人虎・㡯・食ぶ・孟母断機） | **仍在庫**（削除/保持拍板待ち） | N76 §3.3「语料无实例 5 条」→N77 §6 | ユーザー拍板（削除なら词库減） |
| 6 | 玷く（idx 135） | **仍在庫**（证据不足不動） | N75 §「不改」→N77 §6「古语辞典级来源核对」 | 古語辞典级来源の入手＝ユーザー側 |
| 7 | 活用形展开（find_in_lexicon 子串匹配限界） | **仍在庫**（ユーザー拍板待ち） | N75 §3-3「是否引入活用形展开由用户拍板」→N77 §6 残課題 | 機構改修を伴う＝拍板の上で別工程 |
| 8 | N77 §5 六处差异処理（孰・牧す・乃ち・大いに・一朝一夕・利し） | **仍在庫**（処理済・定案拍板待ち） | N77 §5（任務書と底稿の差异・6 件の処理記録）→N77 §6 | 本夜 §5 の 6 处を執行方向通り定案＝ユーザー拍板 |
| 9 | flaky 测试 test_ocr_batch_progress（async 时序） | **仍在庫**（現行 526 全緑・対策なら須另夜） | N74（首発 306 passed/1 failed）→N77 §4（accept FAIL→复跑 PASS・単独复跑 6 passed） | 脆弱性対策（sleep/mocking）を入れるなら別夜・現状は先例どおり复跑運用 |
| 10 | 评测偏科（分桶・文体別） | **仍在庫**（観測記録・別工程） | N72 ⑯（s4000/s3908/s257・shibu02・漢詩/詩経/故事/論語 分桶） | 別工程扱い（N72 記録のまま・新規掘り不実施＝本夜任務書） |
| 11 | D6 sidecar 去向 | **已閉鎖**（記録完結） | ROADMAP（sidecar 随壳打包 493.4MB・断网审计 12/12・e2e 6/6＝REPORT_DAY6・去向登記 REPORT_DAY8）＋N115/N116 拍板①（注记 sidecar 不実施確定） | —（安装包未産出は DAY6 §7 の別件・本体已完成） |
| 12 | N84 夹注残渣 | **已閉鎖**（N116 実施） | N84 →N98 §3 9→N113 §2(e)→N115→N116（剥夹注管線実装・Δ−82） | 残差＝内容対齐ずれ＝语料整形別課題（N115 §2(B)） |

- 参考残余（本表外＝実施済み帳消し）：項 7（N119）・項 9（N116）・毋系（N122）＝§2 折叠済・項 8 combo＝**唯一の規則系在庫**（§4.1 収録線未達のまま）

## 5. 坑位（本夜発生＋継承運用）

1. **工作区 EOL 混在＝行比較は行尾正規化で**：REPORT_NIGHT113.md working＝**CRLF**（歴史 checkout 重写・ls-files --eol i/lf w/crlf）に対し ROADMAP.md/SHIFT_LOG.md＝LF——blob 比較を素の split("\n") で行うと全行差の偽陽性（開発中 1 回・assert len(diff)==3 が 119 行差で FAIL）。**行尾正規化比較＋git diff の行数確認（3 insertions/3 deletions）の二段で判定**＝git clean filter が提交時に LF へ戻す（blob 形態不変）。
2. **变更日志の歴史記録性**：拍板表折叠後の「在庫」grep は**表の現行セルが対象**——REPORT_NIGHT113 §3 の变更日志（N109 §3 → N113 §3 の過渡記録）は N113 時点の記述のまま不動（N98/N109 歴史記録不変先例）。折叠記録は ROADMAP Night 124 行＋本報告 §2 が担う（报告-only 夜で歴史行を書き換えない）。
3. **验收门の夜番号未登記＝skip の正体**：accept 124 の skip=1 は **NIGHT_ARTIFACTS に 124 が未登記**（報告-only 先例）による eval_integrity の自動 skip——tools/accept_night.py は 1 字も変えずに済んだ（N113/N121 同型・実施夜/合并夜のみ条目追加がいる）。
4. 継承坑位運用：CJK console redirect は mojibake＝UTF-8 落盘＋exit code 判定・多行 python -c 禁（短い -c は結果確認のみに使用）・長跑は exit code 判定（N110）・pytest と真跑 serial（N119 坑位②・本夜は sim→verify→pytest→4000→8165 直列）・gate 報文は eager 評価＝%s 数一致（N121 坑位 1・本夜は事前整形 str 連結で回避）・JSON dump に set/tuple 键禁・SHIFT_LOG 心跳＝v2 追記式＋blob HEAD 指定（N122 坑位①/N121 坑位③・開工 17:16→進度 17:28→收工の追加順序保持）・U+7232 字形防护（生成文裸字形禁止・blob 4 字守恒実測）

## 6. 验收

- 回帰门（产品代码零改动＝数字全数不動）：pytest **526 passed**（19.46s・0 新增）・golden_4000 **13.453/24/0 sum 53813 diff 0 行 exit 0**・golden_8165 **13.453/30/0 sum 109843 diff 0 行 exit 0**（両儀 tools/night123_eval_*.py assert-only 复用・不写归档・基线 night122）・verify **28/28 exit 0**（归档源 night122）・词库 **209+291+1031=1531 不動**・U+7232 blob 4 字守恒
- accept 124：提交前试跑 **FAIL fail=1 skip=1**（repo_clean 1 項のみ設計行為・40.3s・六门既緑＝pytest 526/eval_integrity〔skip〕/rule_regression/engine_smoke/perf_envelope/order_rate・N96/N100/N104/N109/N113/N116/N117/N119/N120/N122 先例・FAIL 行も ACCEPT_LOG 残置）→ 主提交後終跑 **PASS fail=0 skip=1**（skip=eval_integrity＝報告-only・NIGHT_ARTIFACTS 不登記＝N113/N118/N121 先例）
- 分支 night124-inventory 两提交（主＝本報告所在＋wrap-up＝次提交）：**未合 master・未推远程**・master 18b5a10 未動・rev-list 超前 origin＝2（等你手推）
- 禁碰区遵守：backend/・词库（1531 実証）・golden expected・README.md・tools/verify_readme_facts.py・tests/（526 全过・0 新增）・tools/accept_night.py・REPORT_NIGHT98〜123（**REPORT_NIGHT113 §3 の 3 行以外**＝歴史記録）＝全部未動・eval 出力は未跟踪新ファイル＋sim/accept 関連 5 本（主提交に同梱＝N121 先例）
- 次夜建议（只建议・未开工・全部ユーザー拍板待ち）：①旧账拍板群（§4.2 #1〜8・特に N79/80/82/89 の Wikipedia-only 34 条＋死条目 5 の削除/翻案一括拍板＝词库構成が動くので実施夜が必要）②item 8 combo の破线/放弃拍板（−0.000367・N119/N122 同型の破线先例あり）③flaky 対策・评测偏科・対齐ずれ语料整形（別工程群）
