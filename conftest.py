# -*- coding: utf-8 -*-
"""conftest.py — pytest 根配置（NIGHT50 建 / NIGHT54 扩）。

**为什么存在**：`tools/` 下有 4 个「名字像测试、其实是脚本」的文件——
它们**在模块导入时就执行 OCR / 加载引擎 / 写文件**，不是 pytest 测试：

  tools/test_ocr.py           导入即加载引擎 + 识别 1 页（写 stdout）
  tools/test_ocr_samples.py   导入即识别 4 页 × 2 模式，**重写
                              eval/ocr_samples/*_clean__*.txt（已跟踪文件）**
  tools/test_ocr_chain.py     需要 8000 端口后端在跑
  tools/test_udkundoku.py     导入即加载 udkundoku 引擎（44s+）

2026-11-20（Night 49）踩过：无路径跑 `pytest` 会把它们当测试收集并执行，
改写了两个已跟踪的样本 txt。本文件把它们排除出**任何** pytest 收集，
包括显式 `pytest tools/`。脚本本身仍可直接
`python -X utf8 tools/test_ocr_samples.py` 运行，行为不变。

配套的 `pytest.ini` 里还有 `testpaths = tests`（无路径时只跑 tests），
两者是双保险。

**NIGHT54 追加：测试 KANBUN_DB 统一在这里分配**。机制：`backend/db.py` 在
**首次 import** 时读 `KANBUN_DB` 定 `DB_PATH`（之后改环境变量无效）；
conftest 先于一切测试模块被 pytest 导入，所以这里定的值必然赢。
在此之前各测试文件自设环境变量，全套连跑时只有字母序第一个 import
backend 的文件（test_api.py）真正生效，其余文件的环境变量行是死代码——
让人误以为「每文件独立 DB」。现在：会话内全部测试共享一个临时库，
与仓库根 kanbun.db（真实运行数据）物理隔离；逐文件独立跑走同一入口。

**NIGHT164 追加：LLM 环境变量在测试进程里一律剥离**（与上面 KANBUN_DB
同一思路：测试环境与宿主环境的隔离只在这一处做）。背景：宿主 shell 常驻
`KANBUN_LLM_API_KEY / BASE_URL / MODEL`，不带 `env -u` 跑 pytest 时
`backend/llm.py` 的 `_has_key()` 为真，`/api/kundoku` 每次请求都会真去连
LLM——主路由＋回落路由、`modern_translate` 与 `glossary` 各一次＝4 次连接。
基地址不可达时每个请求挂约 85 秒（连接超时），表现为「pytest 挂在
test_db_persistence」；可达时語釈走 LLM 而非离线词库，test_night79/80/82/89
等离线词表断言直接失败（N163 验收门首次误跑 fail=2 的原因）。这不是某一条
测试的毛病：全套 9 个文件 42 处 `/api/kundoku` 调用都受影响。
这里在 import 时剥离＝整套测试恒为离线 LLM 口径（modern 占位、語釈查词库），
与官方验收口径一致。只动测试进程的环境，不碰 backend/llm.py；需要在线分支的
单测自己用 `monkeypatch.setenv` 设 key（tests/test_night140_switchyard_llm.py
即如此，不受影响）。
"""
import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="kanbun_pytest_db_")
os.environ["KANBUN_DB"] = os.path.join(_TMP, "test.db")

_LLM_ENV_KEYS = (
    "KANBUN_LLM_API_KEY",
    "KANBUN_LLM_BASE_URL",
    "KANBUN_LLM_MODEL",
    "KANBUN_LLM_FALLBACK_BASE_URL",
    "KANBUN_LLM_FALLBACK_MODEL",
    "KANBUN_LLM_FALLBACK_API_KEY",
)
for _llm_key in _LLM_ENV_KEYS:
    os.environ.pop(_llm_key, None)

collect_ignore = [
    "tools/test_ocr.py",
    "tools/test_ocr_samples.py",
    "tools/test_ocr_chain.py",
    "tools/test_udkundoku.py",
]

# 显式指定 tools/ 目录时也不收集上述文件（collect_ignore 只对同目录
# 生效，这里再按 glob 兜一层，防有人 `pytest tools/`）
collect_ignore_glob = [
    "tools/test_ocr.py",
    "tools/test_ocr_samples.py",
    "tools/test_ocr_chain.py",
    "tools/test_udkundoku.py",
]

# N176: eval 評価データ（kanbun.info 由来の書き下し文を含む 120 ファイル）は
# 著作権配慮のため公開リポジトリから撤去し、ローカル保持のみとした。
# データが無い環境では依存テストを skip する（ローカルに在れば従来通り実行）。
import pytest as _pytest

_EVAL_DATA_TESTS = {
    "test_golden_3000.py", "test_golden_4000.py", "test_golden_7908.py",
    "test_golden_8165.py", "test_night107_item4_impl.py",
    "test_night115_strip.py", "test_night119_rule_v.py",
    "test_night170_hentai.py",
}
_EVAL_PRESENT = os.path.exists(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "eval", "golden_4000.json"))


def pytest_collection_modifyitems(items):
    if _EVAL_PRESENT:
        return
    skip = _pytest.mark.skip(
        reason="eval データはローカル保持のみ（N176 で公開リポジトリから撤去）")
    for item in items:
        base = os.path.basename(str(item.fspath))
        if base == "test_night170_hentai.py":
            if "golden" in item.name:
                item.add_marker(skip)
        elif base in _EVAL_DATA_TESTS:
            item.add_marker(skip)
