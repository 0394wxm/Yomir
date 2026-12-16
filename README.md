# Yomir — 漢文（白文）→ 書き下し文 変換 Web MVP

> リポジトリ名 **Yomir** と開発コード名 **kanbun-kakikudashi** は、同じプロジェクトの二つの名前です（漢文を「書き下す」= kakikudashi することから）。

漢文（白文）を訓読して書き下し文へ変換する Web アプリケーション。二つの入口が同じ訓読パイプラインに集約されます。

- **入口 A**: 活字漢文テキストを貼り付けて訓読
- **入口 B**: 画像をアップロード（くずし字対応。国立国会図書館の ndlkotenocr-lite エンジンを内蔵）

出力は 4 点：①返り点付き原文（縦書き＋ルビ）②書き下し文（送り仮名を含む）③現代語訳（API key 未設定時はプレースホルダ）④語釈（文語 2361 語の辞書引き）。行単位の対照表示、逐行修正、履歴と行単位キャッシュ、EPUB 書き出し（縦書き）を備えます。

---

## 数字（2026-12-11 時点、Night 164（起点 master 0858c0a）のコード／アーカイブから実測。pytest 全量 **659 passed** は同日オフライン実測）

| 項目 | 数値 |
| --- | --- |
| テスト | `pytest tests` 全量 **759 passed**（N175 で 6 件追加；N174 で 8 件追加；N173 で 5 件追加；N172 で 4 件追加；N171 で 5 件追加；N170 で 16 件追加；N169 で 6 件追加；N166 で 7 件追加；N165 で 13 件追加；N163 で 9 件追加；N162 で 18 件追加；N161 で 12 件追加；N159 で 2 件追加；N157 時点は 618；N156 時点は 615；N153 時点は 611；Night 133 時点は 607） |
| 評価セット | `eval/golden_4000.json` **4000 組**（白文ユニーク 3975。kanbun.info の白文・書き下し文ペアから構築。拡張版 `golden_7908.json` **7908 組**も同梱済みだが、既定の評価口径は golden_4000 のまま） |
| 規則エンジン | 平均編集距離 **13.453** ／ 完全一致 **24/4000**（error 0。N68 で Rule J（かな→漢字第 6 系列・7 語）と SHINJITAI 29 組（246→275）、N70 で Rule K（仮名遣い转换・Xぞ族拆分の第 7 系列・8 語）、N72 で Rule L（かな→漢字第 8 系列・9 語＋N69/N70 拒案翻案）、N73 で Rule M（かな→漢字第 9 系列・8 語＋禁止族 guard 分割）、N78 で Rule N（かな→漢字第 10 系列・13 語＋ことな族活用形分割）、N86 で Rule O（かな→漢字第 11 系列・3 語＋はざる接続者補完＋\u7232-完了形族）、N92 で Rule Q（かな→漢字第 12 系列・2 語＋1 字块锚定长键手測）を追加、N94 で Rule R（かな→漢字第 13 系列・1 語＋1 字块 3〜5 行区长键手測）を追加、N96 で Rule S（かな→漢字第 14 系列・1 語＋micro 区带 rows<=2 主力＋B2 (べ,可) prefix 分離 副切面）を追加、N99 で Rule T（かな→漢字第 15 系列・3 語＋拍板夜変差許容）を追加、N104 で Rule U（かな→漢字第 16 系列・1 語＋拍板夜変差許容・なかれ復活＝N98 §3 拍板項 3）を追加、N107 で guard 変体字拡張（Rule L がため guard \u7232/為・Rule M 何のごとく guard 奈/柰・規則数不変）を実施、N111 で守り字後继字機構を収録（ことなき guard 莫・follow_map 10 字・default こと莫き・链尾追加）、N116 で剥夹注管線を実施（engine 分支注记行の進規則鏈前剥離＝N115 Stage 0/1・剥下物丢弃・hakubun 返原文・detect_text_type/kana 分支不変）、N119 で Rule V（かな→漢字第 17 系列・1 語＋項 7 収録線破线拍板・歎詞データ欠の後処理補完）を追加、N122 で毋系 follow entry（ことなき guard 毋・follow_map 1 字・default こと毋き）を収録（4 行改写・変差 0・d 13/31/31/11＝ichijicho-1/rongo1125-1/shindoku-1/daigaku06-1）、N67 口径の 13.716／24/4000・error 0 から改善。正規化口径：空白を除いた文字単位比較。N122 の `eval/night122_results_4000.json` 口径（毋系 follow entry 収録後・vs night119 diff 恰 3 行＝ichijicho-1 15→13・shindoku-1 32→31・daigaku06-1 12→11・rongo1125-1 は 4000 外・其余 3997 行 byte-identical・sum 53817→53813・exact 24 不変・計画外 0・欠落 0）） |
| 規則エンジン（拡張評価） | `eval/golden_8165.json` **8165 組** 全量：平均編集距離 **13.453** ／ 完全一致 **30/8165**（error 0。N122 毋系 follow entry 収録後の `eval/night122_results_8165.json` 口径（vs night119 diff 恰 4 行＝ichijicho-1 15→13・rongo1125-1 33→31・shindoku-1 32→31・daigaku06-1 12→11・其余 8161 行 byte-identical・sum 109849→109843・exact 30 不変・計画外 0・欠落 0；N119 Rule V の 3 行は各収録済みで本夜は含まれない）——N84 ruby 夹注 kana 分流 fallback（N78 §8 交班の空 got 249 行解消）に続き N116 で engine 分支側の注记残渣 2 行を解消。拡張归档で既定の評価口径は golden_4000 のまま） |
| ルールチェーン | Rule A（表示スタイル：ふ→う、「は曰く」→「曰く」）／ Rule C'（て而して→て、「顧みて而して」はガードで保持）／ Rule D（これ→之、白文ガード付き）／ Rule E・F・G・H（かな→漢字の 4 系列、**5+4+4+3 の 16 語**、いずれも白文ガード＋長語マスク付き）／ Rule I（かな→漢字の第 5 系列、**6 語**：けだし→蓋し、いずくんぞ→焉くんぞ、もし→如し、それ→夫れ、ただ→惟だ、なかれ→毋かれ。いずれも白文ガード＋長語マスク付き）／ Rule J（かな→漢字の第 6 系列、**7 語**：まさに→方に、ごとし→若し／如し、ごとく→若く／如く、ごとき→若く／如き。ごとし族は白文の 如／若 で目標語を分け、いずれも白文ガード付き）／ Rule K（仮名遣い转换＋Xぞ族拆分の第 7 系列、**8 語**：ひて→いて、へて→えて、はず→わず、へず→えず（歴史的→現代仮名遣いの無条件转换・guard 空）、いやしくも→苟くも、なんぞ→盍ぞ／奚ぞ／曷ぞ（白文の 盍／奚／曷 で三分）。なんぞ 3 条は同じ kana を白文ガードで互斥、いずれも N69 离线模拟＋N70 真跑 0 変差）／ Rule L（かな→漢字の第 8 系列＋N69/N70 拒案翻案、**9 語**：つひに→終に、いずくんぞ→安んぞ／悪んぞ（白文の 安／惡 で二分——守り字は旧字体、新旧両形を照合）、ただ→但だ、ゆえ→由、はじめ→始め、がため→為（N68/N69 拒案翻案：repl 為は exp 実在形で全字形と漢字を共有）、はざるなり→わざるなり、はざるを→わざるを（接続拆分で N69 の唯一変差行 はざるとも を回避）。いずれも N72 离线模拟＋真跑 0 変差）／ Rule M（かな→漢字の第 9 系列＋禁止族 guard 分割、**8 語**：なかれ→勿かれ（I 毋かれ と同構の guard 分割・勿——莫 白文行は exp 莫かれ／莫し 混在で不収）、そく→即ち（守り字は新旧両形 即／卽 を照合）、はあるいは→或いは（エンジンの余計な は を含む連鎖ごと）、ゆき→之（之其所… 系列 5 行）、はそれ→其れ（I それ→夫れ の guard 其 分割）、何のごとし→奈何・何のごとく→奈何ぞ（J の 如／若 に対する guard 奈 分割）、もし→若（裸形 repl＝exp 実在形・若し は 1 変差で拒）。いずれも N73 离线模拟＋真跑 0 変差）／ Rule N（かな→漢字の第 10 系列＋ことな族活用形分割＋現代語副詞族、**13 語**：することなかれ→すること莫かれ、ざることなかれ→ざること莫かれ、なることなかれ→なること莫かれ、うことなかれ→うこと莫かれ、ることなかれ→ること莫かれ（ることなかれ 1 本で なる／する／ざる／〜る 系 61 行を substring 覆盖——死行 kokyo09-5 は すことなかれ 行で全键非該当、umbrella ことなかれ は N58/N68/N73 と同死因で拒＝白文構文判別の要る機構境界）、はいよいよ→弥〻・いよいよ→弥〻（守り字は新旧両形 弥／彌 を照合）、しばしば→屢〻、ほとんど→殆、はやや→稍く（やや→稍 の長 key 先行）、やや→稍、たま→偶、なんぞ→胡（K の 盍／奚／曷 に対する guard 胡 分割）。いずれも N78 离线模拟＋真跑 0 変差）／ Rule O（かな→漢字の第 11 系列＋はざる接続者補完＋\u7232-完了形族、**3 語**：はざる者→わざる者（N72 拍板待ち 2 行＋N84 rerun 行 4 行＝6 行 0 変差・kanji 含み key＝M 何のごとし 前例）、たりせ→為ら（白文 \u7232 の完了形 たり 出力・guard \u7232/\u7232 新旧両形）、なきか→莫し（白文 莫〜 反語構文・guard 莫）。いずれも N86 离线模拟＋真跑 0 変差）／ Rule Q（かな→漢字の第 12 系列・1 字块锚定长键手測、**2 語**：ことなく→こと莫く（白文 莫〜 構文の否定連用形对位・guard 莫——Rule O なきか→莫し のなく系兄弟）、すべからず→可からず（白文 可〜 構文・(べ,可) 1 字块锚定の prefix 長键＝N88 べきなり発見経路の回収）。いずれも N92 离线模拟＋真跑 0 変差）／ Rule R（かな→漢字の第 13 系列・1 字块 3〜5 行区长键手測、**1 語**：ゆく→之く（白文 之〜 構文の got「ゆく」対位・guard 之＝Rule L ゆき→之 の兄弟键）。N94 离线模拟＋真跑 0 変差）／ Rule S（かな→漢字の第 14 系列・micro 区带 rows<=2 主力＋B2 (べ,可) prefix 分離 副切面、**1 語**：なきなり→勿かれ（ことなきなり→こと勿かれ 型の B2 micro 新長键・guard 勿＝Rule M なかれ→勿かれ の活用形分割兄弟・論語憲問・孫子・越絶書 4 行（うち 1 行＝rerun 行・guard 上下文＝尾段））／ Rule T（かな→漢字の第 15 系列・拍板夜変差許容、**3 語**：べからず→可からず（白文 可〜 構文のべからず族・変差 5 行＝shushu-4／shukateki-1／ryojo-3／saio-x13／toushisen216-7・exp 自写仮名死因＝N86 定性）、べからざる→可からざる（変差 1 行 shiseinishite-1）、べきなり→可きなり（変差 1 行 p-gekirin-1・白文 可＝可狎義と guard 可 非分離＝N88 §7 移交①「変差 1 行許容」拍板）——変差 6 行は全て N98 §3 実測 ID と一致・用户 2026-11-25 拍板で撤 0 変差硬门（saio-x13 は combo で交互作用により持平＝変差外）。N99 离线模拟＋真跑 変差 6 行拍板収録・幂等 bad 0）／ Rule U（かな→漢字の第 16 系列・拍板夜変差許容・禁止族 guard 分割の最後の一片、**1 語**：なかれ→莫かれ（白文 莫〜 のなかれ対位・I 毋かれ／M 勿かれ に続き I→M→U で守り字三分割完了・変差 1 行 kokyo09-5＝白文「嚴父莫大於配天」のすことなかれ 行・莫大 co-occurrence 死因＝N58/N68/N73/N78 定性の再現・U_LONGER_WORDS は なかれ主義（事勿れ主義）マスク 1 件）——変差 1 行は N98 §3 実測 ID と一致・用户 2026-11-26 拍板で撤 0 変差硬门。N104 离线模拟＋真跑 変差 1 行拍板収録・幂等 bad 0）／ Rule V（かな→漢字の第 17 系列・項 7 収録線破线収録＝歎詞データ欠の後処理補完、**1 語**：嗟や→嗟乎（白文 嗟〜 の嗟や対位・guard 嗟＝ENGINE（udkundoku 读み層）が 乎 を や と読んで産出する嗟や の後処理規則＝既有 21 規則は嗟や を産出も消費もせず＝N118 §3.1 trace 実測・実測 3 改写 3 改善 0 変差 same 8162＝enjaku-3 12→11・shiwaonore-2 51→50・shika-1 77→76・全部 4000 内・Δ8165 −0.000367＝−3 字・Δ4000 −0.001・幂等 bad 0・guard miss 0・V_LONGER_WORDS は空壳（後続成形語なし）・嗟乎 は定形歎詞で後继字分化なし＝follow_map 不設＝N118 §3.2 (c) 不適判定）——収録線 Δ≤−0.001 未達（−0.000367）だが 0 変差の純改善として項 7 限定で収録線撤廃＝用户 2026-11-28 点选 N118 §3.4 選肢①（根拠＝N94→N109→N113→N118 の 4 夜 byte 稳定・非 scan scramble patch＝歎詞データ類で収録線の設計目的〔scramble/過拟合防護〕に抵触しない）。N119 离线 sim（N118 §2 重測）＋真跑 diff 恰 3 行逐位一致・幂等 bad 0＝N119 で Rule V（嗟や→嗟乎・guard 嗟）を収録（3 行改写・変差 0・d 11/50/76＝enjaku-3/shiwaonore-2/shika-1））／ 守り字後继字機構（N111・N106 §1 設計の実装・新 Rule 字母は切らず chain 尾に 1 行追加＝既存 E〜U 全規則は一字も変えない）：rule entry を（kana, guard, follow_map, default_repl）4 元組に拡張し、白文 guard 字直後 1 字（後继字）で repl 変体を選ぶ。本夜 1 条＝ことなき（guard 莫）・follow_map 10 字（由/予/我/之/能/己→莫き・大→莫し・知/吾→莫からん・如→莫かる＝N106 §2.3 多数決＋语料多数形 tie-break 莫き優先）・default_repl＝こと莫き。containment guard は第一 gate・対位失敗/表外後继字は default（＝単一 repl 動作と完全同値＝発火不増・変差不増の構造保証）。発火 15 行・変体改写 5 行・d 改善 4 行・変差新增 0（rikutou26-5 53→54 は拍板許容行＝語順構造差・N106 §1.4）。N111 离线 sim＋真跑 変体 5 行逐位一致・冪等 bad 0。N122 で毋系第 2 entry（ことなき guard 毋・follow_map 1 字＝吾→こと毋かれ・default こと毋き）を追加＝発火 4 行・変差 0・N129/N130：2 区 burn（詞庫 1529→2067，収録 538／排除 2036（538／2036），2574 形全判完）；U+7232 代码点转义登记机制（源文件 \u7232 转义、永不写实字形；内存解码为实字供 find_in_lexicon2 匹配；response 层不动）・N132：無\u7232（讀 ぶい）转义登记（詞庫 2067→2068）・無執哨兵復原・中間文件转义化・N121 §2(e) 判別字 吾/自 分離） |
| 正字化 | `SHINJITAI_MAP` 旧字体→新字体 **275 組**（N64 で 99 組追加、N68 で 29 組追加——総数は `backend/kundoku_rules.py` の len 実測。出力表示層のみ。白文入力は原文のまま保持） |
| 固有名詞結合 | `MERGE_WORDS` **21 語**（短文限定。長文では merge ガードが作動） |
| OCR 精度 | 人工採録 GT **92 行**（`eval/ocr_gt_100.tsv`）で CER raw **0.3568** ／ 正規化 **0.3053** |
| OCR 版面処理 | ゴミ行（検出枠）フィルタ、レイアウト幾何フィルタ（頁脚帯・上部書き入れ長条）、行順クラスタリング、主欄の並列枠の並べ直し、割注対の右先並べ直し（右先率基線 **98.57% / 98.63%**、厳密層 296 対 **100%**） |
| OCR 速度 | 1 行あたり約 1〜3 秒（CPU） |
| 語釈辞書 | 文語 2361 語（`backend/glossary_lexicon.py`＋`backend/glossary_lexicon_extra.py`＋`backend/glossary_lexicon_extra2.py`。自動整理・未人力校正） |

上記の主要数字は次のコマンドでプログラム的に再照合できます：

```bash
python tools/verify_readme_facts.py
```

### ブランチ統合状況（Night 65 時点）

以前「未統合」と記載していた 2 つの作業ブランチは、いずれも 2026-11-21 に `master` へ統合済みです（`498cfcb`＝night64-rulei、`e576172`＝night62-eval10000。その後の文書同期を含む最終 HEAD が `9fca166`）。上の「数字」表はすべて統合後の `master` 実測値です。

- **`night64-rulei`（統合済み）**：Rule I（かな→漢字第 5 批・6 語、白文ガード付き）と `SHINJITAI_MAP` 99 組追加（147→246）を反映。golden_4000 上で平均編集距離 13.889→**13.719**、完全一致 19→**24**（`eval/night64_results_4000.json`）。OCR GT CER は bit 単位で不変。
- **`night62-eval10000`（統合済み）**：拡張評価セット `golden_7908.json`（4000 基盤＋追加 3908。kanbun.info サイト全体 2696 ページの実査により「追加 6000／総量 10000」は制約内で到達不能と実証済み）をリポジトリへ取り込み済み。**既定の評価口径は golden_4000 のまま**で、7908 全量の実測は `eval/night62_results_7908.json` にアーカイブ（規則エンジン：平均編集距離 **13.241**／完全一致 **25**、n=7905・error 3）。

---

## セットアップ

### 1. バックエンド（Python 3.12）

```bash
python -m pip install -r backend/requirements.txt
```

`udkundoku==2.3.0` とその依存（udkanbun, unidic2ud, ufal.udpipe, mecab-python3, deplacy など）が入ります。

### 2. qkana shim（インポートに必要）

`import udkundoku` は UniDic の qkana 辞書を要求し、未取得なら配布元（clrd.ninjal.ac.jp）から自動ダウンロードを試みます。**このサーバに到達できないネットワーク環境ではインポートが固まる**ため、PyPI の `unidic-lite`（unidic-cwj compact）から代替辞書（shim）を生成するスクリプトを同梱しています：

```bash
pip install unidic-lite        # 未インストールなら
python -I tools/make_qkana_shim.py          # 生成済みならスキップ
python -I tools/make_qkana_shim.py --force  # 再生成
```

shim は漢字見出しの代替辞書で、公式の qkana（假名見出し）とは一部の送り仮名推定が異なることがあります。到達可能な環境では `python -X utf8 tools/fetch_official_qkana.py` で公式辞書（280MB・レジューム対応）を取得し、shim を自動置換できます。**公式辞書を取得する前に shim を消さないでください**（`import udkundoku` が失敗します）。

### 3. OCR エンジン（入口 B を使う場合のみ）

エンジン本体・モデル（約 80MB）はリポジトリに含めません。NDL が配布する **ndlkotenocr-lite**（CC BY 4.0）の Windows 版 GUI に同梱される `app.zip` を展開します：

```bat
python -I -m zipfile -e "<ndlkotenocr-lite を展開した場所>\data\flutter_assets\app\app.zip" ocr_runtime
```

`ocr_runtime/` は .gitignore 済み。場所は環境変数 `KANBUN_OCR_SRC` で変更できます。展開しなくても入口 A（テキスト訓読）は動作します。

### 4. フロントエンド（Node.js）

```bash
cd frontend
npm install
npm run dev    # http://localhost:5173/
```

バックエンド URL は既定で開発サーバのプロキシ経由（`vite.config.ts` → `http://127.0.0.1:8000`）です。別の場所に立てたバックエンドに向ける場合は `VITE_API_BASE` を設定します。

### 5. 起動とテスト

```bash
# バックエンド（http://127.0.0.1:8000）
python -X utf8 -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# テスト（**709 passed**）
python -X utf8 -m pytest tests -q
```

`start_backend.bat` ／ `start_frontend.bat` でワンクリック起動もできます。ビルド済みフロントを同一アプリから配信するデスクトップシェルモード（Tauri sidecar）もあります（`KANBUN_SERVE_WEB`／`KANBUN_SIDECAR`）。

---

## 環境変数（すべて任意）

`backend/` のコードが実際に読む変数の全量です。

| 変数 | 役割 | 既定 |
| --- | --- | --- |
| `KANBUN_DB` | SQLite のパス | `<repo>/kanbun.db` |
| `KANBUN_LLM_API_KEY` | 現代語訳・語釈の LLM key。未設定時は現代語訳＝プレースホルダ、語釈＝辞書引き | 未設定 |
| `KANBUN_LLM_BASE_URL` | OpenAI 互換エンドポイント | `https://api.openai.com/v1` |
| `KANBUN_LLM_MODEL` | モデル名 | `gpt-4o-mini` |
| `KANBUN_KANA_RATIO` | この比率を超えるかな入力を「訓読しない」分岐に送る閾値（N169 から書き下し文は原文のまま返し、現代語訳と語釈のみ生成） | `0.3` |
| `KANBUN_TIMING` | `1` で `/api/kundoku` の区間タイミングをログ出力 | 無効 |
| `KANBUN_LAZY_ENGINE` | `1` でポートを先に開けて訓読エンジンをバックグラウンド読込（デスクトップシェル用） | 無効 |
| `KANBUN_SERVE_WEB` | `1` で `frontend/dist` を同一アプリから配信 | 無効 |
| `KANBUN_SIDECAR` | `1` で `KANBUN_SERVE_WEB` と同義（Tauri sidecar 用） | 無効 |
| `KANBUN_OCR_SITE` | kotenocr-lite 側の依存パッケージ（onnxruntime 等）のディレクトリ | kotenocr-lite のインストール先 |
| `KANBUN_OCR_SRC` | OCR エンジンの展開先 `src` | `<repo>/ocr_runtime/src` |
| `KANBUN_OCR_ORDER` | 行順 `native`（公式順）／`cluster`（縦書き版式の列順クラスタリング） | `cluster` |
| `KANBUN_OCR_JUNK_FILTER` | `0` でゴミ行フィルタ（色票・定規・朱印などの検出枠）を無効化 | `1` |
| `KANBUN_OCR_LAYOUT_FILTER` | `0` でレイアウト幾何フィルタ（頁脚帯・上部手書き長条）を無効化 | `1` |
| `KANBUN_OCR_MAINCOL` | `0` で主欄の並列枠の並べ直しを無効化 | `1` |
| `KANBUN_OCR_WARICHU` | `0` で割注対の右先並べ直しを無効化 | `1` |

---

## API 一覧

| メソッド | パス | 機能 |
| --- | --- | --- |
| GET | `/health` | 稼働確認（`engine_loaded` 等） |
| POST | `/api/kundoku` | 訓読本体。返り点付き原文・書き下し文・現代語訳・語釈・`request_id` を返す |
| GET | `/api/history` | 履歴一覧 |
| POST | `/api/ocr` | 画像 1 枚の OCR＋訓読 |
| POST | `/api/ocr/batch` | 同期の一括 OCR |
| POST | `/api/ocr/batch/async` | 非同期一括（`GET /api/ocr/batch/{job_id}` で進捗照会、`.../cancel` で中止） |
| GET | `/api/export/epub?ids=…` | 履歴項目から EPUB 3 書き出し |
| POST | `/api/export/epub` | 白文テキストの直渡し EPUB（訓読前の本文書き出し） |

EPUB は EPUB 3・`writing-mode: vertical-rl` の縦書き（非対応リーダーでは横書きに自動フォールバック）、目次付き、内容から決定論的 UUID を派生。フロントのボタンは「EPUB 出力」（訓読結果を保存済みのとき有効）と「白文 EPUB」（OCR／訂正済みの白文をそのまま書き出し）の 2 種類。

一冊丸ごとの取り込みは `tools/import_pid.py`：NDL デジタルコレクションの IIIF マニフェスト（PID 指定）→ 1400px 画像 → OCR → 訓読 → `book.md`。実績として『信長公記』巻之上の 51/51 ページ取り込み済み。

---

## 既知の問題（現状の実測に基づく）

1. **訓読の完全一致は 24/4000**（N72 口径 `eval/night72_results_4000.json`、error 0）。24 条はすべて 20 字以内の文（3043 条、平均編集距離 7.679）で、21 字超は 0。文体別では漢詩 6.868／詩経 5.108 に対し故事 20.547／論語 26.044（N72 口径）。長文の助詞挿入位置、名詞化、動词条目などは mecab-kanbun／UD 系の解析層の課題で、表面規則では届かない。
2. **再読文字は「未」のみ**（udkundoku の既知上限）。應・當・須・蓋・宜・將 は未対応。
3. **現代語訳は key なしではプレースホルダ**。語釈の 2361 語辞書は自動整理で未人力校正。
4. **かな比率 >30% の入力は訓読しない**（N169 から書き下し文は原文のまま返し、現代語訳と語釈のみ提供。分岐自体は正しい挙動だが、侯文・明治文書の訓読は引き続き対象外）。
5. **OCR は印刷物中心の精度**。草書・草仮名や絵本の散字ページは苦手で、GT 92 行も印刷物中心に人工採録した小規模なもの（人工 GT の作成が困難な草仮名・草書類 3 冊は対象外）。
6. **cached 経路で 2.4 秒級の外れ値が出ることがある**。原因は特定済み（D4：SQLite 書き込みの fsync が遅いディスクでは数十倍遅くなる環境依存。高速なディスク・`KANBUN_DB` 移設で緩和）。
7. **guwenbert（BERT 依存解析）は後端未統合**。チェックポイント互換はローダで解決済み、オフライン比較では漢詩系短句で規則エンジンと互角〜やや優勢（Night 60 口径。N62 の拡張分 3907 条対決では guwenbert **12.466** に対し規則 **12.577**、規則勝 1366／guwenbert 勝 1390／引分 1151）。統合は製品判断として保留中。

---

## 構成

```
backend/       FastAPI(8000)：main / kundoku_rules / ocr_engine / ocr_layout /
               ocr_postfix / db / llm / epub_export / glossary_lexicon(+extra)
frontend/      Vite + React + TS(5173)：行別対照・履歴・EPUB 出力・レスポンシブ
tests/         pytest 759 条
eval/          評価セット（golden*.json）＋実行結果アーカイブ＋OCR GT（ocr_gt_100.tsv）
tools/         評価・一括取り込み・検証・shim 生成などの補助スクリプト
ocr_runtime/   （非同梱）OCR エンジン展開先（.gitignore 済）
docs/          設計メモ
ROADMAP.md     夜間開発のタスクキュー
REPORT_*.md    各夜・各日の作業報告（数字はすべて eval/ のアーカイブ付き）
ACCEPT_LOG.md  毎夜の検収（tools/accept_night.py）の運行記録
```

## 出典・クレジット

- OCR エンジン・モデル：国立国会図書館 **ndl-lab/ndlkotenocr-lite**（CC BY 4.0）。推理フローは同梱 GUI の `main.py` をプロセス内に移植したもので、アルゴリズムは未改変。
- 評価セット：kanbun.info の白文・書き下し文のページペアから構築（expected は一字も改変しない運用ルールを厳守）。
- OCR GT（92 行）：NDL デジタル資料の印刷物から人工採録。
- 書誌取り込み：NDL デジタルコレクション IIIF。

## 開発ログ

本リポジトリは夜間バッチ開発で進めています。1 夜＝1 仕事単位で、計画は `ROADMAP.md`、実行報告は `REPORT_NIGHT*.md`／`REPORT_DAY*.md`、検収（テスト・評価アーカイブの整合性・規則回帰・性能包絡）は `tools/accept_night.py` が `ACCEPT_LOG.md` に記録します。負の結果（採用しなかった実験）もすべて報告・アーカイブ化しています。

## ライセンス

本リポジトリは **Apache License 2.0** で公開されます（リポジトリ直下の [`LICENSE`](LICENSE) に標準テキスト全文を同梱）。
