# REPORT_NIGHT120 — N118＋N119 合并夜（ZCode 单会话・N108/N110/N112/N114/N117 先例）

## 0. 结论

- **本夜＝合并夜**：night118-item7-decision（6c4a907 項 7 嗟や→嗟乎 决策夜（報告-only）＋a8ec509・wrap-up）＋night119-item7-impl（7528dcf 項 7 Rule V 実施夜＋c2cf046・wrap-up）を **--no-ff 2 回順次合流**（N118→N119・N108 先例＝決策夜＋実施夜一起合）。master＝e6f01d0 ＋ N118 两提交 ＋ N119 两提交。
- **冲突実測＝m1 恰 1 处（SHIFT_LOG）＋m2 恰 3 处（SHIFT_LOG／ROADMAP／ACCEPT_LOG）**＝预期通り。接缝一律 byte-safe union（tools/night120_merge_log.py＝night117_merge_log.py 方法论克隆・assert-only・纯字节操作・禁整文件 decode・_ID extractor を 120 まで拡張）：
  - m1 SHIFT_LOG：base 167992＋ours 424（N120 开工行）＋theirs 1946（N118 群 3 行）＋接缝 0＝**merged 170362 B**（夜序 118＜120）。
  - m2 SHIFT_LOG：base 167992＋ours 2370（N118 群 1946＋N120 行 424）＋theirs 1809（N119 群 3 行）＋接缝 0＝**merged 172171 B**（夜序 118＜119＜120・N118 群＝ours 追加段前缀与 a8ec509 blob−base 逐位相等断言）。
  - m2 ROADMAP：base 73399＋ours 3147（Night 118 行）＋theirs 3539（Night 119 行）＋接缝 0＝**merged 80085 B**（118@73416＜119@76563）。
  - m2 ACCEPT_LOG：base 14152＋ours 170（118 试跑＋终跑 2 行）＋theirs 170（119 试跑＋终跑 2 行）＋接缝 0＝**merged 14492 B**（118@14173＜119@14343）。
- **夜序 118＜119＜120 成立**（机械并集会逆序＝N110/N112/N114 教训・心跳行锚定目视段行位置断言）。**canary 并集前后实测**＝LF blob [800]=243／[807]=63 ✓＋CRLF 虚拟形态 [807]=243 ✓（両 merge とも）。**哨兵守恒**＝N111…N120 全 token 计数 merged＝base＋两侧追加之和 ✓（最終 N118=5／N119=5／N120=1・N118/N119 の base 0＋本夜开工行内言及 1＋各夜群行由来）。
- **坑位①（N117 §4 同款）クリア**：合后 master:ROADMAP.md＝**Night 118 行（「- 状態: DONE - Night 118(…」＝分支側のみだった行）＋Night 119 行（「- 状態: DONE - Night 119(…」）の两行实测**（1 行欠即停の门＝通過）。
- **grep 防回滚全过**：backend/kundoku_rules.py 含 V_KANA_TO_KANJI（2）／style_kana_to_kanji_v（2）・blob 級 e6f01d0..master diff＝**kundoku_rules.py +48 のみ・backend/main.py diff 0**（禁碰区完全・working tree での diff=True は autocrlf CRLF 伪象＝blob 級复核で 0）・tools/verify_readme_facts.py 归档源＝night119_results_4000.json・README 含 519 passed／13.454×2／Rule V・tools/accept_night.py 含 119 条目（＋本夜 120 条目追加）。
- **验证全绿**：pytest tests -q＝**519 passed**（511＋8・20.83s・0 新增）・実施文件 blob 级同一＝`git diff c2cf046 master --name-only`＝**N118 带入 11 文件＋union 3 文件のみ・N119 実施内容（backend/tests/tools/eval/README/verify/accept_night）は 1 字不改で带入＝合并零改动の直接証拠**・golden_4000＝**13.454／24／0・vs night119_results_4000.json 全行 byte-identical（diff 0 行・exit 0）**・golden_8165＝**13.454／30／0・sum 109849・vs night119_results_8165.json 全行 byte-identical（diff 0 行・exit 0）**・verify＝**27/27 exit 0**（归档源 night119・N119 Rule V 检查含 d 11/50/76）・词库＝**1531 不变**。
- **accept 120：试跑 FAIL＝repo_clean 1 項（設計行為）＋终跑 PASS fail=0 skip=0・七门全绿**（两行留 ACCEPT_LOG＝N100/N104/N109/N113/N116/N117 先例）。NIGHT_ARTIFACTS 加 **120: ["night119_results_4000.json"]**（归档源维持 night119＝N112/N114/N117 先例・**118 不登记＝報告-only N98/N102/N103/N106/N109/N113/N115 先例**）。
- **拍板表正文未動**（合并夜＝N114/N117 先例）。本夜代码零改动（tools 3 本新規＝merge_log 1＋eval クロン 2・accept_night.py 1 行条目追加＋README header 1 行置換のみ・backend/词库/golden expected/tests 一字未改）。
- **本夜 5 提交**（心跳 331bfd6・merge118 b8bca34・merge119 ca112f3・登记〔本报告所在〕・wrap-up）・**未推远程**（origin/master＝e6f01d0・rev-list 超前＝**9**＝本夜 5＋N118 两＋N119 两・等你手推）。

## 1. 开工

- `git checkout master`（自 night119-item7-impl・本会话开工时残置）：HEAD＝**e6f01d0**（N117 wrap-up）✓・origin/master＝e6f01d0（**rev-list 双向 0 実測**）✓・已跟踪文件零改动（git ls-files -m 空・git diff --cached 空）✓・pytest tests -q＝**511 passed**（20.87s）✓。
- 分支核验：night118-item7-decision tip＝**a8ec509**（父 **6c4a907**）・night119-item7-impl tip＝**c2cf046**（父 **7528dcf**）・merge-base 均为 **e6f01d0** ✓。
- diffstat 実測（git diff --stat master...分支）：**N118＝14 文件＋15022**（ACCEPT_LOG＋2／REPORT_NIGHT118＋112／ROADMAP＋1／SHIFT_LOG＋3／tools/night118_sim.py＋482／eval/night118_ 9 本＋accept_night_118.json・**backend diff=0**＝報告-only 与报告一致）；**N119＝23 文件＋127541−12**（backend/kundoku_rules.py＋48／tests/test_night119_rule_v.py＋142（8 条）／test_night111_followmap.py 6 改（链序 18→19）／tools/accept_night.py＋1（119 条目）／tools/verify_readme_facts.py＋20（归档源切替＋N119 新检查）／README 10／ROADMAP＋1／SHIFT_LOG＋3／ACCEPT_LOG＋2／tools/night119_ 3 本＋night119_hb.py／eval/night119_ 13 本含新归档 2 本（results_4000 36027 行級・results_8165 73514 行級）＋accept_night_119.json）＝触碰范围与两报告逐项一致 ✓。
- **撞名检查**：未跟踪 672 文件×合入 34 文件＝**collisions 0**（merge 无阻）。
- 読済：REPORT_NIGHT118 **§2/§3**（112 行全文）＋REPORT_NIGHT119 **§0/§2/§5**（80 行全文）（git show 分支侧落盘→Read＝N119 坑位④・禁 console 直出 CJK）＋REPORT_NIGHT117 全文（合并夜程序模板）＋tools/night117_merge_log.py／night117_eval_4000.py／night117_eval_8165.py 全文（克隆源）。
- **SHIFT_LOG 工作区 LF 再规范（本夜坑位①）**：checkout master が autocrlf=true で SHIFT_LOG.md を CRLF 重写（blob は LF のまま・git ls-files --eol＝i/lf・git diff 0 行＝内容零改动の伪象清洗）。blob 原字节（167992 B）を工作区へ再書き→LF 形态復帰（canary LF [800]=243／[807]=63 実測）→**开工心跳は LF 二进制追加**（追加バイト \r 非在 assert・blob 168416 B＝167992＋424）＝任务书「工作区现为 LF・禁 CRLF 追加」遵守（N117 坑位④の checkout 後適用形）。
- 心跳提交 **331bfd6**（master 先落 1 行＝N100 坑位①・行形式「YYYY-MM-DD HH:MM N120 …」＝N114 形＝N117 坑位①）。

## 2. 合并

### merge ①：night118-item7-decision → **b8bca34**

- `git merge --no-ff night118-item7-decision`：**冲突恰 1 处＝SHIFT_LOG.md**（ours＝心跳 1 行 424 B・theirs＝N118 群 3 行 1946 B。ROADMAP/ACCEPT_LOG は ours 未触碰で無冲突・auto 带入）。
- byte-safe union（tools/night120_merge_log.py m1）：两侧纯追加断言 ✓・锚定 ids＝ours {N120}／theirs {N118}（N118 群 3 行とも行首 datetime＋N114 形式で捕捉）・夜序 118＜120（N118 群 offset 167992–169228＜N120 行 offset 169938）・接缝 0・canary 并集前后実測 ✓・哨兵守恒 ✓・字节账 167992＋424＋1946＋0＝170362 B。
- `git add SHIFT_LOG.md`＋commit（「Merge branch 'night118-item7-decision'」＝59ca4cd/094b408 先例の一行样式）。parents＝331bfd6＋a8ec509 実測。带入確認＝REPORT_NIGHT118・tools/night118_sim.py・eval/accept_night_118.json・ROADMAP Night 118 行。

### merge ②：night119-item7-impl → **ca112f3**

- `git merge --no-ff night119-item7-impl`：**冲突恰 3 处＝ACCEPT_LOG.md／ROADMAP.md／SHIFT_LOG.md**（预期通り・其余文件 clean 带入＝backend/kundoku_rules.py 等 blob 級同一）。
- byte-safe union（m2）：
  - **SHIFT_LOG**：ours 追加段＝N118 群＋N120 行の 2 段構成。N118 群＝`a8ec509:SHIFT_LOG.md`−base を再構成し ours 前缀逐位一致断言 ✓。並集＝base＋N118 群（1946）＋theirs（N119 群 1809）＋N120 行（424）＝**172171 B・夜序 118＜119＜120**（offset 167992–169228＜169938–170949＜171747）・接缝 0・canary ✓・哨兵守恒 ✓（N118=5・N119=5・N120=1）。
  - **ROADMAP**：ours 追加＝Night 118 行 3147 B・theirs 追加＝Night 119 行 3539 B・base 无 Night 118/119 断言 ✓（実測 0/0）・並集＝**80085 B・118＜119**（@73416＜@76563）。
  - **ACCEPT_LOG**：ours 追加＝118 两行 170 B（FAIL skip=1＋PASS skip=1）・theirs 追加＝119 两行 170 B（FAIL skip=0＋PASS skip=0）・**両分支各 2 行全数并入**・base 无「 | 118 | ／ | 119 | 」断言 ✓・並集＝**14492 B・118＜119**（@14173＜@14343）。
- `git add` 3 文件＋commit（「Merge branch 'night119-item7-impl'」）。parents＝b8bca34＋c2cf046 実測。
- **坑位① 実測**：合后 master:ROADMAP.md 含 **Night 118(**×1＋**Night 119(**×1（欠一行即停の门＝通過）。
- **grep 防回滚**（§0 記載の通り全过・blob 級）。

## 3. 验证

- **pytest tests -q＝519 passed（511＋8・20.83s・exit 0）**（N119 Rule V 锁 8 条含める・合并零改动で预期通り）。
- **実施文件 blob 级同一**：`git diff c2cf046 master --name-only`＝**N118 带入 11 文件（REPORT_NIGHT118・tools/night118_sim.py・eval/night118_ 8 本・accept_night_118.json）＋union 3 文件（SHIFT_LOG/ROADMAP/ACCEPT_LOG）のみ**＝N119 実施内容は blob 級で c2cf046 と 1 字不改（合并零改动の黄金証拠＝N117 §3 同款）。backend/ blob 級 diff＝kundoku_rules.py +48 のみ・**main.py 0**。
- **golden_4000 真跑**（tools/night120_eval_4000.py＝assert-only 克隆・基线 night119_results_4000.json・不写归档）：**13.454／24／0・diff 0 行＝全行 byte-identical**（exit 0）。
- **golden_8165 真跑**（tools/night120_eval_8165.py＝同款克隆）：**13.454／30／0・sum 109849・diff 0 行＝全行 byte-identical**（exit 0・stderr httpx 洪水は捨てて exit code 判定＝N110 教训）。
- **verify 27/27 対上・exit 0**（tools/verify_readme_facts.py・归档源＝night119 実測・N119 Rule V 检查 d 11/50/76 含む）。
- **词库 1531 不变**（GLOSSARY_LEXICON 500＋LEXICON_EXTRA2 1031 実測）。
- **accept 120**：试跑 **FAIL fail=1（repo_clean 1 項＝README/accept_night.py 登记改动中・其余 6 门 PASS）**＝設計行為 → 登记 commit 後终跑 **PASS fail=0 skip=0・七门全绿**（ACCEPT_LOG 两行残置・eval/accept_night_120.json＝final）。

## 4. 坑位

1. **checkout master が autocrlf=true で工作区を CRLF 重写する**（跨提交 checkout で blob LF→working CRLF・N119→master 遷移で発生）——任务书前提「工作区现为 LF」は checkout 後には既に古い。**blob 原字节再書きで LF 再规范→LF 追加**が正解（git ls-files --eol＝i/lf・git diff 0 行で内容零改动確認・N117 時代の「開工心跳だけは CRLF 追加」とは逆運用＝本夜以降の定形）。canary [800]/[807] は LF 形态でのみ意味を持つので union 前に必ず復帰。
2. **working tree との raw byte 比較で禁碰区误报**（backend/main.py diff=True＝CRLF 伪象）——禁碰区・合并零改动の判定は**必ず blob 級**（git diff <ref> master -- <path>）で行う（本夜実測：blob 級 diff 0＝伪象箇所）。
3. **N120 开工行内に N118/N119 の大文字言及在り**（「diffstat N118 14 文件…／N119 23 文件…」）——哨兵計数に反映（N118=4→5・N119=1→5 は merge 後の正規値）・extractor は行内首个夜 token（N120）で锚定するため夜序判定には無影響。以後の心跳行も時刻直後 N120 を最初の token とすれば安全。
4. **N118 群の SHIFT_LOG 行は N114 形式で行首 datetime 在り**（N115 変体問題の再発なし）——night117 extractor をそのまま流用でき・_ID のみ 120 対応へ拡張（`(?:Night |N)(11[0-9]|120)`）。
5. 継承坑位（N117/N118/N119）：CJK console redirect は mojibake＝UTF-8 落盘＋Read（git show 分支 blob も落盘経由）・多行 python -c 禁（heredoc 使用）・JSON dump に set/tuple 键禁・lev 纯 Python 回退・長跑は exit code 判定・README 大行手編集は小片段置換（needle count==1 assert・本夜の header 置換も同款）・PowerShell 5.1 `&&` 禁（Git Bash 使用）・pytest と 8165 真跑の並行で perf 伸びる（本夜は直列）。

## 交付对照（任务书「①开工核验＋②合并」の数値欄）

- **Night 120 完成，全部验收通过。**
- 开工：HEAD＝master＝e6f01d0 ✓・pytest 511 passed（20.87s）✓・目录 D:\kanbun-kakikudashi ✓・已跟踪文件零改动 ✓・origin/master＝e6f01d0（rev-list 双向 0）✓・N118 tip a8ec509（父 6c4a907）＋N119 tip c2cf046（父 7528dcf）・merge-base 均 e6f01d0 ✓・diffstat N118 14 文件（backend diff=0）／N119 23 文件＝两报告触碰范围逐项一致 ✓。
- 合并：N118（--no-ff b8bca34）＋N119（--no-ff ca112f3），冲突 m1 恰 1 处＋m2 恰 3 处（byte-safe union，字节账 m1 167992＋424＋1946＋0＝170362 B・m2 SHIFT_LOG 167992＋2370＋1809＋0＝172171 B／ROADMAP 73399＋3147＋3539＋0＝80085 B／ACCEPT_LOG 14152＋170＋170＋0＝14492 B；夜序 118＜119＜120；canary 并集前后実測＝LF blob [800]=243／[807]=63＋CRLF 虚拟 [807]=243 ✓・哨兵守恒 ✓）；ROADMAP 含 Night 118＋119 两行 ✓；grep 防回滚全过（V_KANA_TO_KANJI/style_kana_to_kanji_v 在 master・verify 源 night119・README 519/13.454・accept_night.py 119 条目・backend/main.py blob 級 0）。
- 验证：pytest **519 passed**（511＋8）・golden_4000 **13.454／24／0**（全行 byte-identical vs night119・diff 0 行）✓・golden_8165 **13.454／30／0（sum 109849・全行 byte-identical vs night119・diff 0 行）**✓・verify **27/27 exit 0** ✓・词库 **1531 不动** ✓。
- 验收：accept 120 **PASS**（fail=0 skip=0・七门全绿・试跑 FAIL＝repo_clean 1 項設計行為・FAIL/PASS 两行留 ACCEPT_LOG）・本地提交 **331bfd6＋b8bca34＋ca112f3＋登记＋wrap-up**（5 提交）・未推远程——origin/master＝e6f01d0，rev-list 超前＝**9**（本夜 5 提交＋N118 两提交＋N119 两提交，等你手推）。报告见 REPORT_NIGHT120.md。
