# -*- coding: utf-8 -*-
"""n165_recheck_mutation_auth.py — 补 N165 变异核对的一处空档：把 §5 的修复在内存里退回去。

eval/n165_mutation.py 的 12 处变异全部打在 backend/main.py 上；新测试第 7 条
（test_get_client_ip_ignores_forwarded_header_from_untrusted_peer）是函数级地测
backend/auth.py 的 get_client_ip，那 12 处都碰不到它。这里把 auth.py 的
`if peer_is_trusted:` 改回修复前的 `if trusted:`（REPORT_NIGHT165 §5.3 记的正是这一行），
预期第 6、7 条变红。

做法与 n165_mutation.py 相同，**不落盘**：读源码 → 内存替换（先断言原串恰好出现 1 次）
→ exec 进一个顶替 backend.auth 的模块对象 → 同进程跑 pytest。
backend/main.py 与测试文件都是 `from backend import auth`，所以同时改 sys.modules
和包属性，两边拿到的才是同一个（变异版）模块。

用法: python -X utf8 eval/n165_recheck_mutation_auth.py
输出: 退出码＝pytest 退出码；stdout 里有 -rf 的失败清单。
"""
import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["KANBUN_DB"] = os.path.join(tempfile.mkdtemp(prefix="n165_recheck_mut_"), "m.db")
for _k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL"):
    os.environ.pop(_k, None)
os.environ.pop("KANBUN_TRUSTED_PROXIES", None)
sys.path.insert(0, ROOT)

CONTEXT = "        # X-Forwarded-For 格式: client, proxy1, proxy2\n"
OLD = "    if peer_is_trusted:\n" + CONTEXT
NEW = "    if trusted:\n" + CONTEXT

path = os.path.join(ROOT, "backend", "auth.py")
with open(path, encoding="utf-8") as f:
    src = f.read()
assert src.count(OLD) == 1, "A1: 原串出现 %d 次，应为 1" % src.count(OLD)
src = src.replace(OLD, NEW)

import backend  # noqa: E402,F401  (先有包，再造顶替 backend.auth 的模块)

mod = types.ModuleType("backend.auth")
mod.__file__ = path
mod.__package__ = "backend"
sys.modules["backend.auth"] = mod
backend.auth = mod
exec(compile(src, path, "exec"), mod.__dict__)     # noqa: S102 —— 变异体只在本进程内存里

import pytest  # noqa: E402

sys.exit(pytest.main(["tests/test_night165_ocr_limits.py", "-q", "-p", "no:cacheprovider",
                      "--tb=no", "-rf"]))
