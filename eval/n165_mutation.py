# -*- coding: utf-8 -*-
"""n165_mutation.py — Night 165 变异核对：把被测代码在内存里改坏，看新测试会不会变红。

**不落盘**：读 backend/main.py 源码 → 在内存里做一处替换 → exec 进一个顶替
backend.main 的模块对象 → 在同一进程里跑 pytest。工作区文件一个字节都不动。
每处替换先断言「原串在源码里恰好出现 1 次」，对不上就报错退出。

用法: python -X utf8 eval/n165_mutation.py <M1..M9>
输出: 退出码＝pytest 退出码；stdout 里有 -rf 的失败清单。
"""
import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["KANBUN_DB"] = os.path.join(tempfile.mkdtemp(prefix="n165_mut_"), "m.db")
for _k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL"):
    os.environ.pop(_k, None)
os.environ.pop("KANBUN_TRUSTED_PROXIES", None)
sys.path.insert(0, ROOT)

_LIM = 'is_rate_limited(rate_key, max_attempts=10, window_seconds=60)'
_CHECK = ('            if auth.RATE_LIMITER.%s:\n'
          '                raise HTTPException(status_code=429, detail="OCR 请求过于频繁，请稍后再试")\n'
          '            auth.RATE_LIMITER.record_attempt(rate_key)\n') % _LIM
_RECORD_FIRST = (
    '            auth.RATE_LIMITER.record_attempt(rate_key)\n'
    '            if auth.RATE_LIMITER.%s:\n'
    '                raise HTTPException(status_code=429, detail="OCR 请求过于频繁，请稍后再试")\n') % _LIM

MUTS = {
    # async 单文件上限：> 改成 >=（恰好 20MB 就该被拒）
    "M1": ('if len(data) > 20 * 1024 * 1024:\n            raise HTTPException(status_code=413, detail="文件 %s 超过 20MB 限制"',
           'if len(data) >= 20 * 1024 * 1024:\n            raise HTTPException(status_code=413, detail="文件 %s 超过 20MB 限制"'),
    # async 张数上限：> 20 改成 >= 20（恰好 20 张就该被拒）
    "M2": ('    if len(files) > 20:\n        raise HTTPException(status_code=400, detail="批量 OCR 最多 20 张图片")\n    payload = []',
           '    if len(files) >= 20:\n        raise HTTPException(status_code=400, detail="批量 OCR 最多 20 张图片")\n    payload = []'),
    # 阈值 10 改成 11
    "M3": (_LIM, 'is_rate_limited(rate_key, max_attempts=11, window_seconds=60)'),
    # 窗口 60 改成 61
    "M4": (_LIM, 'is_rate_limited(rate_key, max_attempts=10, window_seconds=61)'),
    # 被拒的请求也记账（封锁期会被往后拖）
    "M5": (_CHECK, _RECORD_FIRST),
    # 进度查询去掉 owner 校验
    "M6": ('        raise HTTPException(status_code=404, detail="job 不存在（进程重启会清空作业表）")\n    _check_job_owner(job, request)\n',
           '        raise HTTPException(status_code=404, detail="job 不存在（进程重启会清空作业表）")\n'),
    # 取消接口去掉 owner 校验（整本导入的取消路由里有一段缩进相同的代码，
    # 所以带上 OCR 取消路由自己的 docstring 作上下文，保证只命中这一处）
    "M7": ('    """D7: 请求取消作业。当前这张图跑完后停止，已在跑的推理不打断。"""\n'
           '    with _JOBS_LOCK:\n'
           '        job = _JOBS.get(job_id)\n'
           '        if job is None:\n'
           '            raise HTTPException(status_code=404, detail="job 不存在")\n'
           '        _check_job_owner(job, request)\n',
           '    """D7: 请求取消作业。当前这张图跑完后停止，已在跑的推理不打断。"""\n'
           '    with _JOBS_LOCK:\n'
           '        job = _JOBS.get(job_id)\n'
           '        if job is None:\n'
           '            raise HTTPException(status_code=404, detail="job 不存在")\n'),
    # 建作业时不记 owner（同样的赋值行整本导入里也有一行，带上下文区分）
    "M8": ('    owner_type, owner_id = (subject[0], subject[1]) if subject else (None, None)\n'
           '\n'
           '    job_id = uuid.uuid4().hex[:12]\n'
           '    job = {\n'
           '        "job_id": job_id,\n'
           '        "status": "queued",\n'
           '        "total": len(payload),',
           '    owner_type, owner_id = None, None\n'
           '\n'
           '    job_id = uuid.uuid4().hex[:12]\n'
           '    job = {\n'
           '        "job_id": job_id,\n'
           '        "status": "queued",\n'
           '        "total": len(payload),'),
    # 限流不分 IP（所有人对一个桶计数）
    "M9": ('rate_key = f"ocr_ip:{client_ip}"', 'rate_key = "ocr_ip:all"'),
    # async 单文件上限放宽到 40MB（20MB+1 就该被放行）
    "M10": ('if len(data) > 20 * 1024 * 1024:\n            raise HTTPException(status_code=413, detail="文件 %s 超过 20MB 限制"',
            'if len(data) > 40 * 1024 * 1024:\n            raise HTTPException(status_code=413, detail="文件 %s 超过 20MB 限制"'),
    # async 张数上限放宽到 21（21 张就该被放行）
    "M11": ('    if len(files) > 20:\n        raise HTTPException(status_code=400, detail="批量 OCR 最多 20 张图片")\n    payload = []',
            '    if len(files) > 21:\n        raise HTTPException(status_code=400, detail="批量 OCR 最多 20 张图片")\n    payload = []'),
    # async 只查第一个文件的大小
    "M12": ('if len(data) > 20 * 1024 * 1024:\n            raise HTTPException(status_code=413, detail="文件 %s 超过 20MB 限制"',
            'if len(data) > 20 * 1024 * 1024 and f is files[0]:\n            raise HTTPException(status_code=413, detail="文件 %s 超过 20MB 限制"'),
}

mid = sys.argv[1]
old, new = MUTS[mid]
path = os.path.join(ROOT, "backend", "main.py")
with open(path, encoding="utf-8") as f:
    src = f.read()
assert src.count(old) == 1, "%s: 原串出现 %d 次，应为 1" % (mid, src.count(old))
src = src.replace(old, new)

import backend  # noqa: E402,F401  (先有包，再顶替里面的 main)

mod = types.ModuleType("backend.main")
mod.__file__ = path
mod.__package__ = "backend"
sys.modules["backend.main"] = mod
exec(compile(src, path, "exec"), mod.__dict__)     # noqa: S102 —— 变异体只在本进程内存里

import pytest  # noqa: E402

sys.exit(pytest.main(["tests/test_night165_ocr_limits.py", "-q", "-p", "no:cacheprovider",
                      "--tb=no", "-rf"]))
