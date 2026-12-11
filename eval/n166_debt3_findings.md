# N166 工程债 3：D6 sidecar 去向——现状、依赖关系、三种处置的代价

- 开始时间：2026-12-12 01:15:19
- 结束时间：2026-12-12 01:47:50（比约 30 分钟的上限多出约 2.5 分钟，多出的时间用来补 A2 的盘上数据）
- 性质：只读调查。没有改任何已有文件、没有构建、没有启动任何可执行文件；去留给用户拍板。
- 取证方式：每条结论后附 `文件:行号`，或标「今晚实测」。没测的写「未实测」。

---

## A. 现状

### A1. 它是什么、怎么构建、怎么启动

| 环节 | 事实 | 证据 |
| --- | --- | --- |
| 入口 | `sidecar_entry.py`（79 行）：从 8000 起找第一个空闲端口（试 40 个），`stdout` 打印 `KANBUN_PORT=<n>`，默认设 `KANBUN_SIDECAR=1`，然后 `uvicorn.run(app, host="127.0.0.1", port=…)` | `sidecar_entry.py:23-32`、`:66-67`、`:69`、`:74` |
| 入口附带动作 | 若随包带 `ocr_site/`、`ocr_runtime/src`，则写 `KANBUN_OCR_SITE` / `KANBUN_OCR_SRC` 环境变量 | `sidecar_entry.py:52-57` |
| 打包配置 | `kanbun_sidecar.spec`：PyInstaller **onedir**；收 `backend/`、`frontend/dist`（改名为 `frontend_dist`）、`udkundoku`、`unidic2ud`、`udkanbun` 数据（排除 `supar-kanbun`）、`ocr_runtime/`（排除 `samples/`）、`ocr_site/`（只收 onnxruntime/PIL/lxml/flatbuffers/packaging，来源默认 `D:\dlkotenocr-lite\site-packages`）；排除 torch 系 | `kanbun_sidecar.spec:4-5`、`:57-58`、`:61-68`、`:75-81`、`:85-87`、`:93-100`、`:124-134` |
| 入口与包名 | 入口 `sidecar_entry.py`，`pathex=[ROOT]`，`ROOT` = spec 文件所在目录；exe 名 `kanbun-sidecar`，`console=True`（为了保留 stdout） | `kanbun_sidecar.spec:28`、`:137`、`:156`、`:161`、`:176` |
| 构建命令 | `python -m PyInstaller --noconfirm kanbun_sidecar.spec`（文档记录约 3.5 分钟，今晚未实测） | `tools/day6_stage_sidecar.py:49`、`REPORT_DAY6.md:368-369` |
| 暂存 | `python tools/day6_stage_sidecar.py` 把 `dist/kanbun-sidecar` 整目录复制到 `frontend/src-tauri/sidecar` | `tools/day6_stage_sidecar.py:22-23`、`:69-76` |
| 壳的资源声明 | `tauri.conf.json` 的 `bundle.resources: ["sidecar/**/*"]`（相对 `src-tauri/`）；`beforeBuildCommand: npm run build`；`frontendDist: ../dist`；`devUrl: http://localhost:5173` | `frontend/src-tauri/tauri.conf.json:6-11`、`:18-23` |
| 壳拉起子进程 | `setup()` 里先探测本机 8000–8009 有没有在监听的后端，有就复用；没有就依次在候选路径找 `kanbun-sidecar.exe`，带 `KANBUN_LAZY_ENGINE=1` 与 `KANBUN_SIDECAR=1` 启动 | `frontend/src-tauri/src/main.rs:25-26`、`:37-39`、`:47-73`、`:75-95`、`:83-84`、`:141-152` |
| 等端口就绪 | **不是**轮询端口或 `/health`，而是从子进程 `stdout` 读第一行 `KANBUN_PORT=<n>`，最多等 60 秒；读不到就回落 8000。入口是在 `uvicorn` 绑定端口**之前**打印这一行的，窗口打开后由前端轮询 `/health` | `frontend/src-tauri/src/main.rs:98-126`、`:148-149`；`sidecar_entry.py:64-74`；`frontend/src/App.tsx:574-600` |
| 窗口 | `WebviewUrl::External("http://127.0.0.1:<port>/")`，1280×860，标题「漢文 → 書き下し文」 | `frontend/src-tauri/src/main.rs:163-167` |
| 清理 | `RunEvent::Exit` 时 `child.kill()` 再 `wait()`（硬杀，不是优雅退出） | `frontend/src-tauri/src/main.rs:172-184`；`REPORT_DAY6.md:314-319` |
| 后端懒加载 | `lifespan` 读 `KANBUN_LAZY_ENGINE`：设了就先 `yield`、后台线程加载引擎；否则同步加载 | `backend/main.py:235-268`（`:249-259` 是懒加载分支） |
| 后端托管前端 | 模块导入时若 `KANBUN_SERVE_WEB` 为真值或 `KANBUN_SIDECAR=1`，调用 `_mount_web()`：有 `_MEIPASS` 就找 `frontend_dist`，否则找仓库根 `frontend/dist`；把 `/` 分流到 `index.html`、挂 `/assets`、SPA 回落 | `backend/main.py:70-71`、`:74-76`、`:307-315`、`:1580-1616`、`:1585-1588`、`:1601`、`:1606-1613`、`:1619-1621` |
| 前端 | 挂载时轮询 `/health`（每秒 1 次、最多 90 次），按 `engine_loaded` / `engine_error` 显示「引擎加载中…」或「引擎未就绪」 | `frontend/src/App.tsx:300-301`、`:571-600`、`:596`、`:1006-1007` |
| 安装包 | NSIS 安装包从未产出（tauri CLI 传参报错＋需联网下载 NSIS 插件）；Night 15 挂「延期（TODO）」 | `REPORT_DAY6.md:286-301`、`:386-395`；`ROADMAP.md:57`；今晚实测 `frontend/src-tauri/target/release/bundle/` 不存在 |
| 壳的依赖 | 只有 `tauri = "2"`、`tauri-build = "2"`；`frontend/package.json` 里没有 `@tauri-apps/cli` | `frontend/src-tauri/Cargo.toml:6-10`；`frontend/package.json:11-21` |

两处代码与注释不一致（顺带发现，未改）：
- `sidecar_entry.py:15-16` 的文档串说 Rust 侧「先尝试 graceful 关，超时再 kill」，但 `main.rs:178` 只有 `kill()`。
- `frontend/src/App.tsx:572` 注释说轮询期间「禁用重新訓读」，但 `engine ===` 只命中 `:1006-1007` 两处展示代码，是否有禁用逻辑未核实（见 D）。

### A2. 今晚实测的盘上产物（只读 `ls -la` / `du` / `find`）

| 路径 | 大小（今晚实测） | 文件数 | 修改时间 | 是否被跟踪 | 忽略规则 |
| --- | --- | --- | --- | --- | --- |
| `dist/kanbun-sidecar/` | `du -sh` = **496M**（约 520 MB 十进制） | 733 | exe 2026-11-18 21:32 | 否 | `.gitignore:21` `dist/` |
| `dist/kanbun-sidecar/kanbun-sidecar.exe` | 14,802,129 字节（约 14.1 MiB） | — | 2026-11-18 21:32 | 否 | 同上 |
| `dist/kanbun-sidecar/_internal/` | 含在上面 496M 内 | 含在上面 733 内 | 2026-11-18 21:32 | 否 | 同上 |
| `build/kanbun_sidecar/` | `du -sh` = **47M** | 未数 | 目录 2026-11-18 21:31；内含 `kanbun-sidecar.exe` 14,802,129 字节、2026-11-18 20:46 | 否 | `.gitignore:20` `build/` |
| `frontend/src-tauri/sidecar/` | `du -sh` = **15M** | **1**（只有 exe，没有 `_internal/`） | exe 2026-11-18 21:32；目录 2026-11-19 19:06 | 否 | `.gitignore:17` |
| `frontend/src-tauri/target/release/sidecar/kanbun-sidecar.exe` | 14,802,129 字节 | 该目录只见这一个 exe | exe 2026-11-18 20:46 | 否 | `.gitignore:13` |
| `frontend/src-tauri/target/release/kanbun-kakikudashi.exe` | **7,909,888 字节（约 7.54 MiB）** | — | 2026-11-18 21:24 | 否 | `.gitignore:13` |
| `frontend/src-tauri/target/`（整个） | `du -sh` = **1.4G** | 4,294 | — | 否 | `.gitignore:13` |
| `frontend/dist/` | 约 01:18 第一次看：**空目录，0 个文件**；01:43:22 再看：有 `index.html`（411 字节）和 `assets/` | 未数 | `index.html` 与 `assets/` 的 mtime 都是 2026-12-12 01:16 | 否 | `.gitignore:21` `dist/`（`git check-ignore -v` 实测命中） |
| `frontend/src-tauri/target/release/bundle/` | **不存在**（没有 NSIS 安装包） | — | — | — | — |
| `frontend/dist/` | **空目录，0 个文件** | 0 | 目录 mtime 2026-12-12 01:16 | 否 | `.gitignore:21` `dist/`（`git check-ignore -v` 实测命中） |

由此可下的结论：
1. **完整可运行的 sidecar 产物只有一份**：`dist/kanbun-sidecar/`（exe ＋ `_internal/`，733 个文件、496M）。另外两处 `kanbun-sidecar.exe`（`frontend/src-tauri/sidecar/`、`target/release/sidecar/`）旁边没有 `_internal/`。onedir 产物必须整个目录一起走（`kanbun_sidecar.spec:155`、`:169-177`），所以这两个孤立的 exe 单独跑不起来（按布局推断，未实测）。
2. `_internal/` 被删是 Day 13 的拍板结果：`tools/day13_purge_old_copies.py:29-30` 列了这两个目录；`tools/day14_append_shift.py:23`、`:35` 记录删除 1,571 文件 / 976MB；`:42` 记录「两个 `kanbun-sidecar.exe` 仍留着（删了会让 Tauri resources 引用悬空）」。
3. `frontend/src-tauri/sidecar/` 现在只有 exe、没有 `sidecar/**/*` 的其余内容，所以**现在直接 `cargo build` 打出来的壳，resources 里只有 exe、不带 `_internal/`**（按 `tauri.conf.json:22` 的 glob 与目录现状推断，未实测）。要打完整包必须先重新跑 `tools/day6_stage_sidecar.py`。
4. **盘上产物是 2026-11-18 的后端快照**。exe 时间戳是 2026-11-18 21:32，而之后仓库又进了 N159–N165 等提交（当前 HEAD `dcfa415` N165）。包里是否含认证／配额等后续代码我没有解包核对，按时间戳推断为「不含」（见 D）。
5. 体积对不上：`du` 的 496M（MiB）比报告的 493.4 MB（`REPORT_DAY6.md:25`、`ROADMAP.md:57`）大约 25 MiB；壳 exe 实测 7,909,888 字节，报告写 7.4MB（`ROADMAP.md:57`、`REPORT_DAY8.md:58`）。两处差异的原因未查（见 D）。
6. `frontend/dist/` 在我调查开始时是空的，01:43 再看时里面已有 `index.html` 与 `assets/`（时间戳 01:16）。这说明**调查期间有别的会话构建了 Web 前端**。本调查没有跑 `npm run build`，也没有往该目录写任何东西。这个并行构建与 sidecar 无关，但说明今晚的结论是在「有人同时在改盘上状态」的环境里取的，盘上的数字请以报告里标注的取数时间为准。

### A3. `.gitignore` 相关条目

| 行 | 内容 | 性质 |
| --- | --- | --- |
| `.gitignore:12-13` | `# Tauri / Rust 编译产物` ／ `frontend/src-tauri/target/` | 仅桌面壳 |
| `.gitignore:15-17` | 两行注释（D6 暂存给 Tauri resources 的 sidecar）＋ `frontend/src-tauri/sidecar/` | 仅桌面（暂存拷贝） |
| `.gitignore:19-20` | `# PyInstaller 产物与中间目录` ／ `build/` | PyInstaller 中间目录；但 `build/` 是通用模式，任何叫 `build` 的目录都会被忽略 |
| `.gitignore:21` | `dist/` | **两用**：既忽略根目录 `dist/kanbun-sidecar`（PyInstaller），也忽略 `frontend/dist/`（Vite 的 Web 构建输出）——今晚 `git check-ignore -v frontend/dist` 实测命中这一行 |

### A4. 产品定位（README／ROADMAP 原话）

- `README.md:1`：「Yomir — 漢文（白文）→ 書き下し文 変換 Web MVP」；`README.md:5`：「…変換する Web アプリケーション」。
- `README.md:97`：「ビルド済みフロントを同一アプリから配信するデスクトップシェルモード（Tauri sidecar）もあります（`KANBUN_SERVE_WEB`／`KANBUN_SIDECAR`）。」——措辞是「也有」，属附带能力。
- `README.md:113`：`KANBUN_LAZY_ENGINE`「（デスクトップシェル用）」；`:114`：`KANBUN_SERVE_WEB`「`1` で `frontend/dist` を同一アプリから配信」；`:115`：`KANBUN_SIDECAR`「`1` で `KANBUN_SERVE_WEB` と同義（Tauri sidecar 用）」。
- README 的「セットアップ」五步（`README.md:45-97`）只有后端／qkana／OCR／前端／启动与测试，**没有**桌面版的构建步骤；桌面构建步骤只出现在 `REPORT_DAY6.md:359-382`。
- README「数字」表（`README.md:16-28`）里**没有**任何 sidecar／桌面版的行。
- `ROADMAP.md:56`：「### Night 13–15 — 桌面壳（Tauri 2）」；`ROADMAP.md:57`：Night 13「DONE-范围限定」、Night 14「**DONE**（白天 D6 完成，提交 899894b：sidecar 随壳打包 493.4MB…）」、**「Night 15 **延期（TODO）**：壳已验证…只缺 NSIS 封装…恢复需能联网的机器 + 用户拍板」**。
- `ROADMAP.md:58-60` 三条任务原文：Night 13「Tauri 2 脚手架套现有 Web，本地能跑起来…」；Night 14「桌面版离线：后端随壳启动、OCR 模型随壳打包、断网能跑訓読…」；Night 15「桌面版安装包打出来，在本机装一次实测…」。
- `ROADMAP.md:153`（Night 124 在库盘点行）原话：「D6 sidecar 去向＝已記録（REPORT_DAY6 完成・去向登記 REPORT_DAY8・onedir 493.4MB・N115/N116 拍板①で注记 sidecar 不実施確定）＝已閉鎖」。即「去向已登记」这件事在 Night 124 被标成已闭锁；保留／归档／移除这个处置决定当时没有做。
- 注意一个同名不同义：`ROADMAP.md:146` 的 N115 拍板①「剥下注记去向三选一（丢弃〔sim 既定〕/sidecar/输出重贴）」里的「sidecar」指「剥下来的夹注另存一份」，与桌面 sidecar 可执行文件无关。
- 部署清单 `docs/auth_deploy_checklist.md:97` 写「反向代理（Nginx / Caddy）必须设置」，`:181-182` 列了 `KANBUN_TRUSTED_PROXIES` / `KANBUN_ALLOWED_ORIGINS`；`docs/` 下对 `tauri|桌面壳|pyinstaller|src-tauri|sidecar` 的 `git grep` 命中 **0 行**（今晚实测）。清单里没有写生产环境是否用 `KANBUN_SERVE_WEB` 由 FastAPI 托管 `frontend/dist`（`KANBUN_SERVE_WEB|frontend/dist` 在两份部署文档里 0 命中）。
- 桌面版在路线图上**没有被宣布取消**：Night 15 仍是 TODO，但依赖联网与用户拍板。本次读到的报告与 ROADMAP 行里没有 2026-11-18 之后的推进记录（没有用 git 历史核对）；当前方向（部署清单）全是 Web。

---

## B. 依赖关系

### B1. `git grep -n -i "sidecar"` 全部命中（今晚实测：105 行、25 个文件）

命令原文按要求执行，输出存在 `eval/n166_debt3_grep_sidecar.txt`。按文件计数：`frontend/src-tauri/src/main.rs` 31、`tools/day6_stage_sidecar.py` 11、`tools/day13_purge_old_copies.py` 7、`kanbun_sidecar.spec` 7、`ROADMAP.md` 5、`tools/day6_pyz_audit.py` 4、`tools/day6_import_audit.py` 4、`backend/main.py` 4、`tools/day6_sidecar_e2e.py` 3、`tools/day6_offline_audit.py` 3、`tools/day14_append_shift.py` 3、`.gitignore` 3、`tools/day6_startup_time.py` 2、`tools/day6_sizes.py` 2、`tools/day6_sidecar_size.py` 2、`tools/day6_import_audit2.py` 2、`tests/test_lifespan_migration.py` 2、`sidecar_entry.py` 2、`README.md` 2、`tools/scan_roadmap.py` 1、`tools/day6_ocr_probe.py` 1、`tools/day12_append_shift.py` 1、`tests/test_web_mount.py` 1、`frontend/src/App.tsx` 1、`frontend/src-tauri/tauri.conf.json` 1。

分类口径：**R**＝Web 版上线也会执行的代码；**R-闲置**＝在运行时代码里、但环境变量不设就不生效；**D**＝只在桌面／打包／构建路径生效；**T**＝测试；**Doc**＝文档或注释；**Hist**＝一次性历史脚本。

| 文件：行 | 类别 | 说明 |
| --- | --- | --- |
| `backend/main.py:1620` | **R-闲置** | `or os.environ.get("KANBUN_SIDECAR", "") == "1":`。模块导入时必执行（Web 版也会），不设环境变量即为假 |
| `backend/main.py:241`、`:246`、`:1577` | Doc | `lifespan` 文档串与两处注释 |
| `sidecar_entry.py:69` | D | `os.environ.setdefault("KANBUN_SIDECAR", "1")`，只在 sidecar 入口里 |
| `sidecar_entry.py:2` | Doc | 文档串 |
| `frontend/src/App.tsx:571` | Doc | 注释；它下面 `:574-600` 的轮询代码本身是 **R**（见 B2） |
| `.gitignore:15-16` | Doc | 注释 |
| `.gitignore:17` | D | `frontend/src-tauri/sidecar/` |
| `README.md:97`、`:115` | Doc | 说明文字与环境变量表 |
| `ROADMAP.md:57`、`:96`、`:146`、`:147`、`:153` | Doc | 其中 `:146` 的「sidecar」是夹注去向的同名词 |
| `frontend/src-tauri/tauri.conf.json:22` | D | `"resources": ["sidecar/**/*"]` |
| `frontend/src-tauri/src/main.rs:1-…`（31 行） | D | 候选路径、`spawn_sidecar`、`read_sidecar_port`、日志 |
| `kanbun_sidecar.spec:2`、`:7`、`:15`、`:24`、`:137`、`:156`、`:176` | D | 打包配置 |
| `tools/day6_stage_sidecar.py`（11 行）、`tools/day6_pyz_audit.py`（4）、`tools/day6_import_audit.py`（4）、`tools/day6_import_audit2.py`（2）、`tools/day6_sidecar_e2e.py`（3）、`tools/day6_offline_audit.py`（3）、`tools/day6_startup_time.py`（2）、`tools/day6_sizes.py`（2）、`tools/day6_sidecar_size.py`（2）、`tools/day6_ocr_probe.py`（1） | D | Day 6 打包／验收／探查脚本 |
| `tests/test_lifespan_migration.py:9`、`:84` | T | 文档串与 `test_lifespan_lazy_mode_loads_in_background` 的 docstring |
| `tests/test_web_mount.py:35` | T | docstring |
| `tools/day12_append_shift.py:49`、`tools/day13_purge_old_copies.py`（7 行）、`tools/day14_append_shift.py:23`、`:35`、`:42` | Hist | Day 12–14 的记录／清理脚本 |
| `tools/scan_roadmap.py:13` | Hist | 扫 ROADMAP 的关键词表里有 `"sidecar"`、`"Tauri"` |

小结：字面上含 sidecar 的**运行时代码**只有 2 行——`backend/main.py:1620`（Web 版会执行）与 `sidecar_entry.py:69`（不在 Web 路径上）。`backend/main.py` 其余 3 处、`frontend/src/App.tsx` 的 1 处都是注释。

### B2. Web 版运行时路径上与 D6 相关的代码（不限于字面 "sidecar"）

**`backend/main.py`（6 处）**

| 行 | 内容 | Web 版是否必需 |
| --- | --- | --- |
| `:249`（及 `:250-259`） | 读 `KANBUN_LAZY_ENGINE`，设了就后台线程加载引擎 | 非必需。Web 版不设，走 `:260-266` 同步加载 |
| `:312-313` | `root()` 里 `if _WEB_DIST: return _web_index()` | 非必需。`_WEB_DIST` 默认 `None`（`:70`），返回 JSON |
| `:1580-1616` | `_mount_web()` 定义 | Web 开发模式不用（vite 代理，`frontend/vite.config.ts:11-14`、`README.md:85`）。**生产部署是否用它未写明** |
| `:1585` | `getattr(sys, "_MEIPASS", 仓库根)` | 非必需（只在 `_mount_web()` 里） |
| `:1619-1620` | 导入时判断 `KANBUN_SERVE_WEB` 或 `KANBUN_SIDECAR` | 非必需，但每次导入都执行 |
| `:322-325` | `/health` 返回 `engine_loaded` / `engine_error` | 被前端轮询读取（见下） |

**`frontend/src/App.tsx`（3 处）**

| 行 | 内容 | Web 版是否必需 |
| --- | --- | --- |
| `:300-301` | `engine` / `engineErr` 状态 | 非必需，但一直执行 |
| `:574-600` | 挂载时轮询 `/health`，最多 90 次；失败时置 `failed` | 非必需，但 Web 版每次打开页面都会跑一遍（第一次就 `engine_loaded=true` 即停，`:583-585`）；`:1007` 的「引擎未就绪」提示在 Web 版后端没起来时也会显示 |
| `:1006-1007` | 两行状态提示 | 非必需 |

另外两处只有注释：`frontend/src/App.tsx:6-12`（`apiBase()` 在 `:45-47`）、`:299`；`frontend/src/vite-env.d.ts:3-5`。

**`.gitignore`**：`:13`、`:17` 仅桌面；`:20` 实际只服务 PyInstaller；**`:21` 的 `dist/` 与 Web 版有关**（忽略 `frontend/dist/`），无论哪种处置都不该删。

一句话结论：Web 版默认不依赖 `KANBUN_SIDECAR`、`KANBUN_LAZY_ENGINE`；`KANBUN_SERVE_WEB`／`_mount_web()` 是 D6 为桌面壳做的「同源托管」，Web 版开发态不用，生产态用不用取决于部署方案（清单没写）。上面的代码删或留，Web 版默认行为都不变（静态阅读代码得出，今晚只跑了 B3 的两个测试文件佐证）。

### B3. 测试覆盖与今晚实测

| 文件 | 函数 | 行 | 测什么 | 与 sidecar 的关系 |
| --- | --- | --- | --- | --- |
| `tests/test_lifespan_migration.py` | `test_no_on_event_handlers_registered` | `:38` | 路由上没有 on_event 注册 | D12 迁移回归，共用代码 |
| 同上 | `test_lifespan_is_wired_into_app` | `:46` | app 用了 `lifespan` | 同上 |
| 同上 | `test_lifespan_calls_init_db` | `:53` | 先建表 | 同上 |
| 同上 | `test_lifespan_sync_mode_loads_engine` | `:67` | 普通模式同步加载 | 同上（Web 默认路径） |
| 同上 | `test_lifespan_lazy_mode_loads_in_background` | `:83` | `KANBUN_LAZY_ENGINE=1` 时立刻 yield、后台线程加载 | **直接对应 sidecar 模式** |
| 同上 | `test_lifespan_swallows_engine_failure` | `:101` | 引擎失败也启动 | 共用代码 |
| 同上 | `test_lifespan_closes_cleanly` | `:118` | yield 后无异常 | 共用代码 |
| 同上 | `test_import_has_no_startup_deprecation_warning` | `:129` | 子进程 `-W error` 导入 `backend.main` | 共用代码 |
| 同上 | `test_frontend_has_no_kanbun_api_base_global` | `:150` | 前端源码不再读 `window.__KANBUN_API_BASE__` | D6 预留、Rust 从未注入的死代码守卫（`REPORT_DAY6.md:303-312`） |
| `tests/test_web_mount.py` | `test_api_only_mode_root_returns_json` | `:34` | 默认不挂前端，`/` 返回 JSON | 锁 Web 默认行为 |
| 同上 | `test_root_switches_to_index_when_web_dist_set` | `:46` | `_WEB_DIST` 设了后 `/` 返回 `index.html`、`/health` 不受影响 | 对应 `_mount_web()` |
| 同上 | `test_mount_web_skips_when_dist_missing` | `:67` | dist 缺失时返回 False、不留半开状态（用到 `_MEIPASS`） | 对应 `_mount_web()` |
| 同上 | `test_web_index_unset_fails_loudly` | `:81` | 未挂载时 `_web_index()` 抛错 | 对应 `_web_index()` |

实测（今晚）：
- 命令：`python -m pytest tests/test_lifespan_migration.py tests/test_web_mount.py -q -p no:cacheprovider`
- 环境：`KANBUN_DB` 指到临时目录（`/tmp/tmp.A44srj0zbo/kanbun_debt3.db`，仓库外）；6 个 `KANBUN_LLM_*` 变量已 unset，启动前 `env | grep -c '^KANBUN_LLM_'` = 0；另加 `PYTHONDONTWRITEBYTECODE=1` 和 `-p no:cacheprovider`，避免往仓库里写 `.pytest_cache`／`__pycache__`。
- 输出末行：`13 passed in 101.43s (0:01:41)`
- 退出码：**0**
- 起止：01:23:38 → 01:26:02
- 原始输出：`eval/n166_debt3_pytest.txt`
- 101 秒的原因未单独计时；推测是 `test_web_mount.py:38`、`:56` 用 `with TestClient(m.app)` 触发真实引擎加载（推断）。
- 仓库根 `kanbun.db` 没被本调查改动：测试后 `ls -la kanbun.db` 为 1,474,560 字节、mtime 2026-12-10 11:50，与调查开始时一致（今晚实测）。

### B4. 文档依赖：`tools/verify_readme_facts.py`

- 检查项清单 `CHECKS` 在 `tools/verify_readme_facts.py:114-142`，字面 27 项，加上 `:155` 追加的测试计数共 28 项（今晚按行号数过），内容是新字体对数、合并词数、规则词数、评测均值、golden 组数、OCR GT 行数与 CER、割注右先率等。**没有任何一项与 sidecar、Tauri、桌面版有关**。
- 唯一会连带的是测试计数：`:146-155` 用 `pytest tests --collect-only -q` 数出条数，再断言 README 里含 `**<n> passed**`。测试条数一变，`README.md:18` 就必须同步，否则这项 FAIL。
- README 里的两处 sidecar 文字（`README.md:97`、`:115`）不受这个脚本检查。
- 今晚**没有运行**这个脚本（它会调用 `pytest tests --collect-only`，超出本次允许跑的 pytest 范围）。
- 顺带发现一处既有的 README 不一致（未改）：`README.md:18` 写「全量 **672 passed**」，`README.md:93` 的注释仍写「テスト（659 条）」；脚本只断言 `**672 passed**` 在位，所以没报。

### B5. 谁引用 sidecar 的源文件

`git grep -l "sidecar_entry|kanbun_sidecar"`（排除 eval／报告／日志）只命中 4 个文件：`kanbun_sidecar.spec`、`sidecar_entry.py`、`tools/day6_pyz_audit.py`、`tools/day6_stage_sidecar.py`。没有任何 Python 文件 `import sidecar_entry`，也没有工具或测试把 `kanbun_sidecar.spec` 当输入。`tools/accept_night.py` 对 `sidecar|tauri|src-tauri` 0 命中。

---

## C. 三种处置各自的代价（只列，不决定）

文件条数与影响面都是按代码**静态推断**；除了 B3 的 13 条，其余测试今晚没跑。

### C1. 保留现状

- **要动的文件**：无。
- **测试**：不变。
- **README 数字表／verify**：不用改。
- **代价与风险**：
  1. 盘上继续占着 `dist/` 496M、`build/` 47M、`frontend/src-tauri/sidecar/` 15M，外加 `frontend/src-tauri/target/`（大小未实测）。都不进仓库。
  2. 盘上这份 sidecar 是 2026-11-18 的快照，现在要用也得重新打包；重打包时间未实测（报告记录 PyInstaller 约 3.5 分钟、Rust release 全量约 63 分钟，`REPORT_DAY6.md:368`、`:339`）。
  3. Web 版继续带着两段为桌面写的分支（懒加载、后端托管前端）和一处 `/health` 轮询；以后改启动、`lifespan`、`root()` 都要同时顾到这两条路径。
  4. `ROADMAP.md:57` 的 Night 15 仍挂着「延期（TODO）」，路线图上一直有一项名义上未完成的桌面任务。
  5. Rust 工具链与 Tauri 依赖现在还能否原样编译：未实测。`Cargo.toml:7`、`:10` 只写了主版本 `"2"`，具体版本靠 `frontend/src-tauri/Cargo.lock` 固定（lock 文件在）。
  6. 安装包仍然没有产出过；做出来也需要联网环境（`REPORT_DAY6.md:299-301`）。

### C2. 归档（代码移到 `tools/` 或 `archive/`，文档标「已停用」）

- **要动的文件**：
  1. 移动 `sidecar_entry.py`、`kanbun_sidecar.spec`（必须一起移，见第 3 条）。
  2. 视确认结果移动 `tools/day6_*.py`：被跟踪的有 15 个（`day6_check_cors`、`day6_engine_layout`、`day6_import_audit`、`day6_import_audit2`、`day6_ocr_probe`、`day6_ocr_site_size`、`day6_offline_audit`、`day6_pyz_audit`、`day6_show_fetch`、`day6_sidecar_e2e`、`day6_sidecar_size`、`day6_size_probe`、`day6_sizes`、`day6_stage_sidecar`、`day6_startup_time`）。其中哪些纯属 sidecar 我没逐个读（见 D）。
  3. 必改的路径引用：`kanbun_sidecar.spec:28` 的 `ROOT` 取自 spec 自己的位置，`:57`、`:58`、`:85` 的数据目录和 `:137` 的入口都相对它——spec 一挪，不改 `ROOT` 就打不了包。`tools/day6_stage_sidecar.py:22-23`、`:49` 的路径与提示文字也要跟着改。`tools/day6_pyz_audit.py:68` 用的是 `build/kanbun_sidecar/…`，按 `:66` 的用法看是相对仓库根，应不受影响（该文件里 `ROOT` 的定义行我没读到）。
  4. 文档标注：`README.md:97`、`:113-115`；`ROADMAP.md:56-60` 的状态。
  5. 测试是否跟着移是另一个选择，见下。
- **测试（推断）**：
  - 只归档代码、测试留在 `tests/`：仍是 13 条，全量数字不变（README 的 672）。
  - 两个测试文件也移走：`pytest.ini:10` 的 `testpaths = tests` 会让它们不再被收集，全量 672 → 659；文件内 `ROOT` 的算法（`tests/test_lifespan_migration.py:25-26`、`tests/test_web_mount.py:17-18`）也要改。
- **README 数字表／verify**：只归档代码则不用改。测试一起移则 `README.md:18` 必须改成新数字，否则 `tools/verify_readme_facts.py:155` 那项 FAIL；脚本本身不用改。
- **风险**：
  1. Tauri 壳不受影响——它只按候选路径找 exe（`main.rs:47-73`），不读这些源码的位置。
  2. Web 版行为不变：不碰 `backend/`、`frontend/src/`。
  3. 盘上产物与占用不变；要彻底腾空间还得另外清 `dist/`、`build/`（未跟踪，删了无法从 git 恢复）。
  4. `tools/day13_purge_old_copies.py:29-30`、`:77` 里写死的旧路径是历史记录，可不动；这个脚本默认 dry-run。
  5. 桌面版仍「能构建」，只是命令里的路径变了；`REPORT_DAY6.md:359-382` 的复现步骤会与实际不符。

### C3. 移除

#### C3a. 只删 sidecar，保留 Tauri 壳

- **要动的文件**：
  - 删：`sidecar_entry.py`、`kanbun_sidecar.spec`、`tools/day6_stage_sidecar.py`（它唯一的用途是把 PyInstaller 产物搬进 Tauri resources）、`frontend/src-tauri/sidecar/`（未跟踪）、`.gitignore:15-17`。
  - 改：`frontend/src-tauri/tauri.conf.json:22`（去掉 `resources`）；`frontend/src-tauri/src/main.rs:41-126`（`sidecar_candidates`、`spawn_sidecar`、`read_sidecar_port`）、`:146-152`（调用点）、`:1-13`（头注释）；`backend/main.py:1620`（去掉 `or KANBUN_SIDECAR`，连带 `:1577` 等注释）；`README.md:97`、`:115`。
- **后果**：
  - 桌面壳不能再自启后端。剩下的只有「复用 8000–8009 上已在监听的后端」，否则落到 8000（`main.rs:37-39`、`:141-145`、`:153`），用户得自己先跑 `start_backend.bat`（`start_backend.bat:41`）。
  - Night 14 的要求（后端随壳启动、OCR 模型随壳打包、断网可訓读，`ROADMAP.md:59`）等于作废；桌面版变成「一个指向本机 8000 的窗口」。
- **测试（推断）**：不删测试则全量不变。4 条 web mount 测试仍有效（它们走 `_WEB_DIST`／`KANBUN_SERVE_WEB`，不依赖 `KANBUN_SIDECAR`）；懒加载那条也仍有效（`KANBUN_LAZY_ENGINE` 由 `main.rs:83` 独立设置）。
- **README 数字表／verify**：数字表不用改（没有 sidecar 行）；verify 脚本不用改。`README.md:97`、`:115` 的文字要改。
- **风险**：
  1. Web 版：只影响「有人显式设了 `KANBUN_SIDECAR=1`」这一种情况（不再挂载前端）；默认路径与 `KANBUN_SERVE_WEB=1` 路径不变。
  2. 壳变成半成品：能编译（未实测），但没有离线能力，Night 13–15 这一组任务实际上失去意义。
  3. 盘上产物成为无源之物的孤儿文件，需要另行清理。

#### C3b. 删 sidecar ＋ 删 Tauri 壳

- **要动的文件**（在 C3a 之上再加）：
  - 删：`frontend/src-tauri/` 整个目录（`Cargo.toml`、`Cargo.lock`、`build.rs`、`tauri.conf.json`、`src/main.rs`、`icons/`、`gen/`），`frontend/src-tauri/target/`（未跟踪），`.gitignore:12-13`，`tools/cargo_config_setup.py`（`:2`：写 `~/.cargo/config.toml` 镜像配置），`tools/night13_make_icon.py`（`:10`：生成 `src-tauri/icons` 的图标）。
  - 可选（后端里为桌面留的两段）：
    - 懒加载分支 `backend/main.py:246-259`，连带删 `tests/test_lifespan_migration.py:83` 那一条（672 → 671）。
    - 后端托管前端 `backend/main.py:1570-1621` 整块、`:70-76`、`:312-313`，连带删 `tests/test_web_mount.py` 4 条（再 671 → 667）。
    - 前端 `/health` 轮询与状态提示 `frontend/src/App.tsx:299-301`、`:571-600`、`:1006-1007`。
- **后果**：
  - 桌面版不能再构建；恢复只能靠 git 历史（被跟踪部分）加重新打包。`REPORT_DAY6.md:359-382` 的复现步骤全部失效。
  - 不再需要 Rust 工具链。
- **测试（推断）**：
  - 只删壳与打包文件，后端两段都留：13 条都在，全量不变。
  - 两段全删、两个测试文件都删：672 → 659（少了 13 条）。
- **README 数字表／verify**：
  - 数字表本身没有 sidecar 行。
  - 只要删了测试，`README.md:18` 的 `**672 passed**` 必须同步，否则 verify 的测试计数项 FAIL（`tools/verify_readme_facts.py:146-155`）。脚本本身没有 sidecar 检查项，不用改。
  - `README.md:93` 的「（659 条）」现在就已与 `:18` 不一致，顺手一并校对。
  - 文字要改：`README.md:97`、`:113-115`；`ROADMAP.md:56-60`。
- **风险**：
  1. **Web 版有没有行为变化，取决于删不删 `_mount_web()`**。开发态不用它（vite 代理）。生产态如果打算由 FastAPI 托管 `frontend/dist`，就不能删；如果由 Nginx／Caddy 托管静态文件，删了没影响。部署清单只写了「反向代理（Nginx / Caddy）必须设置」（`docs/auth_deploy_checklist.md:97`），没写静态文件由谁发——这一点未确定。
  2. 删懒加载分支对 Web 默认路径无影响。
  3. 删前端轮询对 Web 功能无影响，只是少了「引擎未就绪」提示。
  4. 未跟踪的产物（`dist/`、`build/`、`frontend/src-tauri/target/`）删了无法从 git 恢复；重打包需要 PyInstaller 与 Rust 依赖都在本机或可联网。
  5. 测试里有两处对前端的静态检查会受牵连：`tests/test_lifespan_migration.py:150-168` 读 `App.tsx` 与 `vite-env.d.ts`，只要不把 `__KANBUN_API_BASE__` 写回去就仍通过。

---

## D. 未实测／不确定

1. **没有重新构建 sidecar**。现在能否打出包、耗时、体积：未实测。
2. **没有跑 `cargo build` 或 tauri CLI**，也没查本机 Rust 版本。壳现在能否编译：未实测。
3. **没有启动 `kanbun-sidecar.exe` 或 `kanbun-kakikudashi.exe`**。盘上产物现在能否启动、能否訓读与 OCR：未实测。
4. 没跑 `tools/day6_sidecar_e2e.py`、`day6_offline_audit.py`、`day6_startup_time.py`、`day6_pyz_audit.py` 等（其中 `day6_startup_time.py` 会启动 exe）。
5. **全量 pytest 没跑**，只跑了 B3 点名的两个文件（13 条）。全量 672 是 `README.md:18` 的数字，今晚没复核；C 节的条数变化全是静态推断。
6. 没运行 `tools/verify_readme_facts.py`（它会调用 `pytest tests --collect-only`）。
7. `frontend/src-tauri/target/` 的总大小是 01:39–01:43 之间第二次 `du` 才测出来的（1.4G、4,294 个文件）；第一次没在命令超时前跑完。`build/kanbun_sidecar` 的文件数未数。
8. 盘上的 `kanbun-kakikudashi.exe`（2026-11-18 21:24）是否由当前的 `main.rs` 构建出来：未实测。
9. 体积不一致的原因未查：`dist/kanbun-sidecar` 实测 496M（`du`，按 MiB），报告写 493.4 MB；壳 exe 实测 7,909,888 字节，报告写 7.4MB。
10. `dist/kanbun-sidecar` 里打包的后端代码版本未解包核对。「不含 N159 之后的认证／配额代码」是按时间戳的推断。
11. `frontend/src-tauri/sidecar/` 与 `target/release/sidecar/` 下两个孤立 exe「单独跑不起来」是按 onedir 布局的推断，没有实际执行验证。
12. `frontend/dist/` 在调查期间从空变成了有 `index.html` 与 `assets/`（mtime 2026-12-12 01:16）。是谁构建的未查；不是本调查。里面的文件数与大小未数。
13. `frontend/src/App.tsx:572` 注释说轮询期间禁用「重新訓读」，但我用 `engine ===` 搜索只命中 `:1006-1007` 的展示代码。是否真有禁用逻辑未核实。
14. Contabo 上线后前端静态文件由谁发（FastAPI 的 `KANBUN_SERVE_WEB` 还是反向代理）：部署清单没写明，未确定。
15. `ROADMAP.md`（110,711 字节）只读了第 1–60 行和 `git grep` 命中的几行。Night 15 之后是否还有别的未 DONE 的夜，没有通读统计。
16. `sidecar_entry.py`、`kanbun_sidecar.spec`、`frontend/src-tauri/` 的最后一次提交信息：`git log -- 路径` 命令超时没返回。文中的 `899894b`、2026-11-18 21:46 引自 `ROADMAP.md:57` 与 `REPORT_DAY8.md:34`，没有用 git 复核。
17. 15 个 `tools/day6_*.py` 没有逐个读，哪些纯属 sidecar、哪些是通用的 OCR／引擎探查脚本未区分。
18. 可能的副作用：调查一开始跑过一次不带 `GIT_OPTIONAL_LOCKS=0` 的 `git status --short`。仓库根 `.git` 的目录修改时间从 01:10 变成 01:15，时间上吻合 git 顺手刷新索引 stat 缓存（不改暂存内容），但不能完全排除并行会话也在动。之后的只读 git 命令都加了 `GIT_OPTIONAL_LOCKS=0`。
19. 两个测试文件耗时 101 秒的原因没有单独计时，只是推测。

本次新建的文件（都在 `eval/`，前缀 `n166_debt3_`）：
- `eval/n166_debt3_findings.md`（本文件）
- `eval/n166_debt3_pytest.txt`（pytest 原始输出）
- 辅助证据：`eval/n166_debt3_grep_sidecar.txt`（105 行 grep 原文）、`eval/n166_debt3_grep_related.txt`、`eval/n166_debt3_grep_related_core.txt`、`eval/n166_debt3_grep_desktop.txt`、`eval/n166_debt3_symbols.txt`、`eval/n166_debt3_deploy_grep.txt`。不需要时可以删。
- 仓库外临时文件：Git Bash 的 `/tmp/n166_sidecar_grep.txt`，以及放临时数据库的 `mktemp` 目录。
