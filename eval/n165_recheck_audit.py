# -*- coding: utf-8 -*-
"""n165_recheck_audit.py — N165 任务书重复下达后的只读核对。不改任何文件，只往 stdout 打印。

用法（在仓库根目录）:
    python eval/n165_recheck_audit.py            > eval/n165_recheck_audit.txt
    python eval/n165_recheck_audit.py --hashes   > eval/n165_recheck_hashes.txt

A 测试文件静态事实／B REPORT_NIGHT165 §2、§5 引用的行号在当前 HEAD 是否仍有效／
C git 事实／D SHIFT_LOG.md 里读回的心跳时刻／E 证据文件交叉核对／F 证据文件字节数与 SHA-256／
G 变异核对重跑的结果汇总（从输出文件里数，对照 REPORT_NIGHT165 §6、§5.1）。
"""
import hashlib
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

GIT = r"D:\Git\cmd\git.exe"
TEST = "tests/test_night165_ocr_limits.py"
EVIDENCE = [
    "n165_recheck_newtests.txt",
    "n165_recheck_pytest_offline.txt",
    "n165_recheck_verify_readme.txt",
    "n165_recheck_hb_open.txt",
    "n165_recheck_audit.py",
    "n165_recheck_audit.txt",
    "n165_recheck_mutation.txt",
    "n165_recheck_mutation_auth.py",
    "n165_recheck_mutation_auth.txt",
]

# 13 条新测试，编号同 REPORT_NIGHT165 §3.2／§4.1
T = [
    "test_ocr_same_ip_10_pass_then_429",
    "test_ocr_rejected_requests_do_not_extend_window",
    "test_ocr_ip_limit_recovers_after_60s_window",
    "test_ocr_ip_limit_is_per_ip",
    "test_ocr_ip_limit_behind_trusted_proxy_keys_by_forwarded_client",
    "test_ocr_ip_limit_cannot_be_bypassed_by_forwarded_header",
    "test_get_client_ip_ignores_forwarded_header_from_untrusted_peer",
    "test_async_batch_exactly_20mb_is_accepted",
    "test_async_batch_20mb_plus_one_byte_is_rejected",
    "test_async_batch_oversize_file_after_valid_one_rejects_whole_request",
    "test_async_batch_exactly_20_files_is_accepted",
    "test_async_batch_21_files_is_rejected",
    "test_async_job_owner_isolation_end_to_end",
]
# REPORT_NIGHT165 §6 的表：每处变异打红了哪些测试（编号）。
# A1 不在那张表里——它打在 auth.py 上，对应的是 §5.1「修复前第 6、7 条失败」。
REPORT_S6 = {
    "M1": [8], "M2": [11], "M3": [1, 2, 3, 4, 5, 6], "M4": [2, 3, 5],
    "M5": [1, 2, 3, 4, 5, 6], "M6": [13], "M7": [13], "M8": [8, 11, 13],
    "M9": [4, 5], "M10": [9, 10], "M11": [12], "M12": [10],
    "A1": [6, 7],
}


def git(*args):
    r = subprocess.run([GIT] + list(args), capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def read_lines(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read().split("\n")


def section_a():
    print("== A. %s 静态事实 ==" % TEST)
    src = read_lines(TEST)
    defs = [i for i, l in enumerate(src) if l.startswith("def test_")]
    print("def test_ 行数: %d" % len(defs))
    counts = []
    for a, b in zip(defs, defs[1:] + [len(src)]):
        body = "\n".join(src[a:b])
        n = len(re.findall(r"^\s*assert\b", body, flags=re.M))
        counts.append(n)
        print("  %2d. %-66s assert %2d" % (len(counts), src[a][4:].split("(")[0], n))
    print("assert 最少的测试有 %d 条；assert 为 0 的测试数: %d" % (min(counts), counts.count(0)))
    whole = "\n".join(src)
    print("sleep( 出现次数: %d" % whole.count("sleep("))
    print("time.sleep 出现次数: %d" % whole.count("time.sleep"))
    # Event.wait / Thread.join 的超时上限（同步用，不是 sleep），列出来备查
    print("wait( 出现次数: %d；join( 出现次数: %d" % (whole.count("wait("), whole.count("join(")))
    print('monkeypatch.setattr(auth, "time" 出现次数: %d'
          % whole.count('monkeypatch.setattr(auth, "time"'))


def section_b():
    print("== B. REPORT_NIGHT165 §2／§5 引用的行号在当前 HEAD 是否仍有效 ==")
    main = read_lines("backend/main.py")
    auth = read_lines("backend/auth.py")
    # (标签, 源码行, 要找的串, 搜索范围起, 止, 报告写的行号)
    checks = [
        ("main", main, '@app.post("/api/ocr")', 1500, 1600, [1524]),
        ("main", main, 'rate_key = f"ocr_ip:{client_ip}"', 1524, 1566, [1534]),
        ("main", main, "max_attempts=10, window_seconds=60", 1524, 1566, [1535]),
        ("main", main, 'status_code=429, detail="OCR 请求过于频繁，请稍后再试"', 1524, 1566, [1536]),
        ("main", main, 'status_code=400, detail="上传内容为空"', 1524, 1566, [1541]),
        ("main", main, 'status_code=413, detail="上传文件过大（限制 20MB）"', 1524, 1566, [1544]),
        ("main", main, '@app.post("/api/ocr/batch")', 900, 1000, [961]),
        ("main", main, "async def ocr_batch(files: list[UploadFile]):", 961, 1004, [962]),
        ("main", main, 'status_code=400, detail="批量 OCR 最多 20 张图片"', 961, 1004, [970]),
        ("main", main, '"status": "empty"', 961, 1004, [976]),
        ("main", main, '"status": "too_large"', 961, 1004, [979]),
        ("main", main, '@app.post("/api/ocr/batch/async")', 1100, 1200, [1136]),
        ("main", main, 'status_code=400, detail="批量 OCR 最多 20 张图片"', 1136, 1187, [1145]),
        ("main", main, 'status_code=413, detail="文件 %s 超过 20MB 限制" % (f.filename or "")', 1136, 1187, [1150]),
        ("main", main, "subject = auth.get_client_subject(request)", 1136, 1187, [1154]),
        ("main", main, "def _check_job_owner(job, request: Request):", 1190, 1202, [1195]),
        ("main", main, 'status_code=404, detail="job 不存在")', 1195, 1202, [1202]),
        ("main", main, '@app.get("/api/ocr/batch/{job_id}")', 1200, 1213, [1205]),
        ("auth", auth, "class RateLimiter:", 80, 112, [87]),
        ("auth", auth, "def is_rate_limited(self, key: str, max_attempts: int, window_seconds: int) -> bool:", 87, 110, [93]),
        ("auth", auth, "peer_is_trusted = False", 340, 420, [358]),
        ("auth", auth, "peer_is_trusted = peer_ip is not None and any(peer_ip in net for net in trusted_nets)", 340, 420, [377]),
        ("auth", auth, "if peer_is_trusted:", 340, 420, [379]),
    ]
    ok = 0
    for tag, src, needle, lo, hi, expect in checks:
        hits = [i + 1 for i, l in enumerate(src) if lo <= i + 1 <= hi and needle in l]
        good = hits == expect
        ok += good
        print("  [%s] %s:%-9s 实际 %s" % ("OK" if good else "MISMATCH", tag,
                                         ",".join(map(str, expect)), ",".join(map(str, hits)) or "未找到"))
        if not good:
            print("        串: %s（搜索范围 %d-%d）" % (needle, lo, hi))
    print("行号比对: %d/%d 对上" % (ok, len(checks)))

    print("-- 三条路由函数体内的限流／取主体／类型校验调用次数（现状） --")
    routes = [("/api/ocr", 1524, 1566), ("/api/ocr/batch", 961, 1004),
              ("/api/ocr/batch/async", 1136, 1187)]

    def count_in(src, lo, hi, needle):
        return sum(l.count(needle) for l in src[lo - 1:hi])

    for name, lo, hi in routes:
        print("  %-20s main.py:%d-%d  RATE_LIMITER %d  get_client_ip %d  get_client_subject %d  content_type %d"
              % (name, lo, hi, count_in(main, lo, hi, "RATE_LIMITER"), count_in(main, lo, hi, "get_client_ip"),
                 count_in(main, lo, hi, "get_client_subject"), count_in(main, lo, hi, "content_type")))


def section_c():
    print("== C. git 事实 ==")
    print("HEAD: " + git("rev-parse", "HEAD").strip())
    print("branch: " + git("rev-parse", "--abbrev-ref", "HEAD").strip())
    print("rev-list --left-right --count origin/master...HEAD: "
          + git("rev-list", "--left-right", "--count", "origin/master...HEAD").strip())
    print("git log -4 --format=%h %ad %s --date=iso:")
    for l in git("log", "-4", "--format=%h %ad %s", "--date=iso").splitlines():
        print("  " + l)
    stat = [l.strip() for l in git("show", "--stat", "--format=", "dcfa415").splitlines() if l.strip()]
    print("git show --stat --format= dcfa415 末行: " + stat[-1])
    print("git show --numstat --format= dcfa415 -- backend tests README.md:")
    for l in git("show", "--numstat", "--format=", "dcfa415", "--", "backend", "tests", "README.md").splitlines():
        print("  " + l)
    files = [l.strip() for l in git("show", "--name-only", "--format=", "dcfa415").splitlines() if l.strip()]
    print("dcfa415 文件数: %d；含 book.md 的文件数: %d"
          % (len(files), sum(1 for f in files if f.endswith("book.md"))))
    print("git diff --numstat 286616af HEAD -- backend/:")
    for l in git("diff", "--numstat", "286616af", "HEAD", "--", "backend/").splitlines():
        print("  " + l)
    print("git status --porcelain --untracked-files=no:")
    for l in git("status", "--porcelain", "--untracked-files=no").splitlines():
        print("  " + l)


def section_d():
    print("== D. SHIFT_LOG.md 里按字节读回的心跳时刻 ==")
    data = open("SHIFT_LOG.md", "rb").read()
    for key in (b"| Replay heartbeat (", b"| Replay closing heartbeat ("):
        i = data.rfind(key)
        if i < 0:
            print("  %s: 未找到" % key.decode("ascii"))
            continue
        print("  " + data[i:i + 60].decode("utf-8", "replace").split(")")[0] + ")")
    print("SHIFT_LOG.md 字节数: %d" % len(data))


def section_e():
    print("== E. 证据文件交叉核对 ==")
    v = read_lines("eval/n165_recheck_verify_readme.txt")
    print("  verify 输出里「OK（期望含」的行数: %d" % sum(1 for l in v if "OK（期望含" in l))
    for l in v:
        if "28/28" in l or "collect-only" in l or l.startswith("exit="):
            print("  verify: " + l.strip())
    for name in ("n165_recheck_newtests.txt", "n165_recheck_pytest_offline.txt"):
        ls = read_lines("eval/" + name)
        summ = [l.strip() for l in ls if re.match(r"^\d+ passed in", l.strip())]
        dots = sum(l.split()[0].count(".") for l in ls if re.match(r"^[.sxFEX]+\s+\[\s*\d+%\]\s*$", l))
        exitl = [l.strip() for l in ls if l.startswith("exit=")]
        print("  %s: %s | 进度行点数合计 %d | %s" % (name, summ, dots, exitl))


def section_f():
    print("== F. 证据文件字节数与 SHA-256（提交前工作区文件；本文件自身未列入） ==")
    for name in EVIDENCE:
        b = open("eval/" + name, "rb").read()
        print("%-36s %6d  %s" % (name, len(b), hashlib.sha256(b).hexdigest()[:16]))


def parse_mut(path):
    """变异输出 → {变异号: {"failed": [测试名…], "summary": 摘要行, "exit": 退出码行}}。"""
    out, cur = {}, None
    for l in read_lines(path):
        s = l.strip()
        m = re.match(r"^=== (\w+) start", s)
        if m:
            cur = m.group(1)
            out[cur] = {"failed": [], "summary": "", "exit": ""}
        elif cur is None:
            continue
        elif s.startswith("FAILED "):
            out[cur]["failed"].append(s.split(" - ")[0].split("::")[-1].strip())
        elif re.match(r"^\d+ (failed|passed)", s):
            out[cur]["summary"] = s
        elif s.startswith("exit="):
            out[cur]["exit"] = s
    return out


def section_g():
    print("== G. 变异核对重跑：逐处变红的测试（编号同 §3.2／§4.1），对照 REPORT_NIGHT165 §6 ==")
    runs = parse_mut("eval/n165_recheck_mutation.txt")
    runs.update(parse_mut("eval/n165_recheck_mutation_auth.txt"))
    ever, all_ok = set(), True
    for mid in ["M%d" % i for i in range(1, 13)] + ["A1"]:
        r = runs.get(mid)
        if r is None:
            print("  %s: 输出文件里没有这一处" % mid)
            all_ok = False
            continue
        unknown = [n for n in r["failed"] if n not in T]
        nums = sorted(T.index(n) + 1 for n in set(r["failed"]) if n in T)
        ever.update(nums)
        good = (nums == sorted(REPORT_S6[mid]) and r["exit"] == "exit=1" and not unknown)
        all_ok = all_ok and good
        print("  [%s] %-3s 变红 #%s | %s | %s%s"
              % ("OK" if good else "MISMATCH", mid, ",".join(map(str, nums)) or "无",
                 r["summary"], r["exit"], "；表外测试: %s" % unknown if unknown else ""))
    print("与 §6 逐处一致（A1 对照 §5.1）: %s" % all_ok)
    print("13 条里至少红过一次的: %d 条；一次都没红的: %s"
          % (len(ever), sorted(set(range(1, 14)) - ever) or "无"))
    for name in ("n165_recheck_mutation.txt", "n165_recheck_mutation_auth.txt"):
        sha = [l.split()[0] for l in read_lines("eval/" + name) if re.match(r"^[0-9a-f]{64} ", l)]
        print("  %s: sha256 行 %d 条；main.py 前后%s；auth.py 前后%s"
              % (name, len(sha), "一致" if sha[0] == sha[2] else "不一致",
                 "一致" if sha[1] == sha[3] else "不一致"))


if __name__ == "__main__":
    if "--hashes" in sys.argv[1:]:
        section_f()
    else:
        for fn in (section_a, section_b, section_c, section_d, section_e, section_g):
            fn()
