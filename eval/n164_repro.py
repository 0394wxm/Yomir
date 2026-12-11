# -*- coding: utf-8 -*-
"""n164_repro.py — Night 164 flaky 复现驱动：带 dummy LLM 变量跑 pytest，带墙钟上限，超时杀进程树并落盘进度。

用法: python eval/n164_repro.py <out.txt> <cap_sec> <refused|timeout> <pytest args...>

flavor:
  refused  dummy 基地址 = http://127.0.0.1:9/v1   （本机无监听端口：连接被拒，快速失败）
  timeout  dummy 基地址 = http://192.0.2.1:9/v1   （RFC 5737 文档地址，不可路由：连接挂到超时）

两种形态都只写「不可达」的假地址，key/model 都是假值；回落路由 KANBUN_LLM_FALLBACK_BASE_URL 也指到同一
假地址——否则 llm._chat 在主路由失败后会带假 key 去打真实的 Kaggle 回落网关（不该发生的对外请求）。
真实 key 不被读取、不被使用（先从子进程环境里剥掉再放假值）。
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out_path, cap, flavor = sys.argv[1], float(sys.argv[2]), sys.argv[3]
pytest_args = sys.argv[4:]

DUMMY_URL = {
    "refused": "http://127.0.0.1:9/v1",
    "timeout": "http://192.0.2.1:9/v1",
}[flavor]

env = os.environ.copy()
for k in ("KANBUN_LLM_API_KEY", "KANBUN_LLM_BASE_URL", "KANBUN_LLM_MODEL",
          "KANBUN_LLM_FALLBACK_BASE_URL", "KANBUN_LLM_FALLBACK_MODEL", "KANBUN_LLM_FALLBACK_API_KEY"):
    env.pop(k, None)
env["KANBUN_LLM_API_KEY"] = "dummy-n164-key"
env["KANBUN_LLM_BASE_URL"] = DUMMY_URL
env["KANBUN_LLM_MODEL"] = "dummy-n164-model"
env["KANBUN_LLM_FALLBACK_BASE_URL"] = DUMMY_URL
progress = out_path + ".progress"
if os.path.exists(progress):
    os.remove(progress)
env["N164_PROGRESS_LOG"] = progress
env["PYTHONUNBUFFERED"] = "1"
env["PYTHONPATH"] = os.path.join(ROOT, "eval") + os.pathsep + env.get("PYTHONPATH", "")

cmd = [sys.executable, "-m", "pytest", "-p", "n164_pytest_progress"] + pytest_args
t0 = time.time()
with open(out_path, "w", encoding="utf-8", newline="\n") as w:
    w.write("# Night164 flaky repro\n")
    w.write("# start: %s\n" % time.strftime("%Y-%m-%d %H:%M:%S %z"))
    w.write("# flavor=%s cap=%.0fs\n" % (flavor, cap))
    w.write("# env: KANBUN_LLM_API_KEY=dummy-n164-key(<redacted>) KANBUN_LLM_BASE_URL=%s "
            "KANBUN_LLM_MODEL=dummy-n164-model KANBUN_LLM_FALLBACK_BASE_URL=%s\n" % (DUMMY_URL, DUMMY_URL))
    w.write("# cmd: %s\n" % " ".join(cmd))
    w.flush()
    proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=w, stderr=subprocess.STDOUT)
    killed = False
    try:
        rc = proc.wait(timeout=cap)
    except subprocess.TimeoutExpired:
        killed = True
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        rc = proc.wait()
    elapsed = time.time() - t0
    w.write("# exit=%s killed=%s elapsed=%.1fs\n" % (rc, killed, elapsed))

# ---- 进度汇总：每个测试的开始/结束时刻、结果、耗时；被杀时指出卡在哪个测试 ----
lines = []
if os.path.exists(progress):
    lines = open(progress, encoding="utf-8").read().splitlines()
starts, ends, reports = {}, {}, {}
for ln in lines:
    parts = ln.split(" ", 2)
    if parts[0] == "START":
        starts[parts[2]] = float(parts[1])
    elif parts[0] == "END":
        ends[parts[2]] = float(parts[1])
    elif parts[0] == "REPORT":
        node = parts[1]
        reports.setdefault(node, []).append(parts[2])

summary = ["", "# ---- progress summary (from n164_pytest_progress) ----",
           "# tests started: %d, finished: %d" % (len(starts), len(ends))]
t_first = min(starts.values()) if starts else t0
for node, ts in starts.items():
    te = ends.get(node)
    reps = reports.get(node, [])
    outcomes = []
    for r in reps:
        kv = dict(p.split("=", 1) for p in r.split(" ") if "=" in p)
        outcomes.append("%s=%s(%s)" % (kv.get("when"), kv.get("outcome"), kv.get("duration")))
    if te is None:
        summary.append("#   STUCK(no END) %-70s running %.1fs when process ended"
                       % (node, (t0 + elapsed) - ts))
    else:
        summary.append("#   done %-16s %-70s %.2fs" % (",".join(o[:1] for o in outcomes) or "?", node, te - ts))
stuck = [n for n in starts if n not in ends]
summary.append("# stuck tests: %d" % len(stuck))
with open(out_path, "a", encoding="utf-8", newline="\n") as w:
    w.write("\n".join(summary) + "\n")
print("flavor=%s exit=%s killed=%s elapsed=%.1fs stuck=%d -> %s" % (flavor, rc, killed, elapsed, len(stuck), out_path))
