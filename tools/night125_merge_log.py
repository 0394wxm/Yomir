# -*- coding: utf-8 -*-
"""night125_merge_log.py — N125 合并夜接缝文件字节安全并集
（night123_merge_log.py 方法论克隆・assert-only・不写任何归档）。

纯字节操作（SHIFT_LOG 非纯 UTF-8・blob 内有历史 0xf3＝禁整文件 decode）。
夜序升序（机械并集会逆序＝N110/N112/N114 教训）：124<125。
两侧都必须是纯追加（startswith base）——否则停下报数。
接缝：追加段末尾无终止符 \\n 则补 1 个并计入字节账。
夜序检查＝心跳行锚定（裸 b"N124" 会误匹配 REPORT_NIGHT124 等文件名＝N112
坑位①）：行首「YYYY-MM-DD HH:MM」＋行内首个夜 token。N114 形式
「… HH:MM N12n …」を基本とし _ID を 125 まで拡張（(?:Night |N)(11[0-9]|12[0-5])
＝N117 工具の泛化 extractor 継承）。
本夜冲突预期恰 SHIFT_LOG.md 一处（master 侧心跳提交 edf0a88 只动 SHIFT_LOG
＋新工具・ROADMAP/ACCEPT_LOG は master 侧未動＝自動合并・別途 diff 核对）。
union 落盘（finish）＝blob 断言（両侧 startswith base）＋哨兵守恒で行零損失を
担保した上での merged 全量書き＝N120/N123 定形（「只追加」の担保対象は
heartbeat v2＝N122 坑位①）。
canary 0 基索引（SHIFT_LOG・base 与 merged 両形态実測＝并集前后）：
  LF blob [800]=243・[807]=63・CRLF 虚拟形态 [807]=243。
哨兵守恒＝夜 token 计数 merged==base＋两侧追加之和（N111…N125）。
U+7232 字形防护＝本脚本 CJK 字面量不含 U+7232 字形；merge 内容若有 U+7232
也原样字节保留（不 decode 不 re-encode）。
用法: python -I tools/night125_merge_log.py
  union = base＋theirs 追加（N124 群 3 行）＋ours 追加（N125 开工行）＝124<125
"""
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")


def sh(args):
    r = subprocess.run(args, capture_output=True)
    if r.returncode != 0:
        sys.exit("git failed: %s" % " ".join(args))
    return r.stdout


def stage(n, path):
    return sh(["git", "show", ":%d:%s" % (n, path)])


_DT = None  # line-start datetime pattern, built lazily (SHIFT_LOG only)
_ID = None  # first night token in a heartbeat line (N114 form + variants)


def shift_anchors(buf):
    """[(b"N<nnn>", line_start_offset)] for every line starting with
    YYYY-MM-DD HH:MM that carries a Night token. Byte-level only."""
    global _DT, _ID
    if _DT is None:
        import re
        _DT = re.compile(rb"\d{4}-\d{2}-\d{2} \d{2}:\d{2}")
        _ID = re.compile(rb"(?:Night |N)(11[0-9]|12[0-5])")
    out = []
    off = 0
    for ln in buf.split(b"\n"):
        if _DT.match(ln):
            m = _ID.search(ln)
            if m:
                out.append((b"N" + m.group(1), off))
        off += len(ln) + 1
    return out


def seam_fix(segs):
    seam = 0
    fixed = []
    for s in segs:
        if s and not s.endswith(b"\n"):
            s += b"\n"
            seam += 1
            print("seam: appended \\n to segment (len before=%d)" % (len(s) - 1))
        fixed.append(s)
    return fixed, seam


def finish(path, merged, evidence, extra_lines):
    assert b"\r" not in merged, "merged contains CR -> stop"
    with open(evidence, "wb") as f:
        for ln in extra_lines:
            f.write(ln)
    with open(path, "wb") as f:
        f.write(merged)
    with open(path, "rb") as f:
        wf = f.read()
    assert wf == merged, "working-tree write mismatch"
    print("written %s len=%d (LF byte form)" % (path, len(wf)))


def canary_shift(buf, tag):
    crlf = buf.replace(b"\n", b"\r\n")
    print("canary[%s](LF): [800]=%d [807]=%d | CRLF virtual: [800]=%d [807]=%d"
          % (tag, buf[800], buf[807], crlf[800], crlf[807]))
    assert buf[800] == 243 and buf[807] == 63, "canary LF failed (%s)" % tag
    assert crlf[807] == 243, "canary CRLF virtual failed (%s)" % tag


def sentinels(merged, base, adds, sids):
    for sid in sids:
        c_m = merged.count(sid)
        c_e = base.count(sid) + sum(a.count(sid) for a in adds)
        print("sentinel %s: merged=%d (base %d + adds %s)"
              % (sid.decode(), c_m, base.count(sid), [a.count(sid) for a in adds]))
        assert c_m == c_e, "sentinel %s conservation failed" % sid.decode()


def resolve_shift(base, ours, theirs, evidence):
    """merged = base + theirs(N124 group) + ours(N125 line) = 124<125."""
    print("bytes: base=%d ours=%d theirs=%d" % (len(base), len(ours), len(theirs)))
    assert ours.startswith(base), "ours not pure append -> stop"
    assert theirs.startswith(base), "theirs not pure append -> stop"
    add_ours = ours[len(base):]
    add_theirs = theirs[len(base):]
    print("appends: ours+%d theirs+%d" % (len(add_ours), len(add_theirs)))
    an_ours = shift_anchors(add_ours)
    an_theirs = shift_anchors(add_theirs)
    ids_ours = set(i for i, _ in an_ours)
    ids_theirs = set(i for i, _ in an_theirs)
    print("anchored ids: ours=%s theirs=%s"
          % (sorted(x.decode() for x in ids_ours),
             sorted(x.decode() for x in ids_theirs)))
    assert ids_ours == {b"N125"}, "ours ids != {N125}"
    assert ids_theirs == {b"N124"}, "theirs ids != {N124}"
    segs, seam = seam_fix([add_theirs, add_ours])
    merged = base + segs[0] + segs[1]
    # night order positions on merged
    an_m = shift_anchors(merged)
    pos = {}
    for i, p in an_m:
        pos.setdefault(i, []).append(p)
    assert pos[b"N124"] and pos[b"N125"] and max(pos[b"N124"]) < min(pos[b"N125"]), \
        "night order 124<125 failed"
    print("order 124<125: N124 %d-%d < N125 %d"
          % (min(pos[b"N124"]), max(pos[b"N124"]), min(pos[b"N125"])))
    canary_shift(base, "base")
    canary_shift(merged, "merged")
    sids = [b"N11%d" % n for n in range(1, 9)] + [b"N119", b"N120",
                                                  b"N121", b"N122", b"N123",
                                                  b"N124", b"N125"]  # N111..N125
    sentinels(merged, base, [add_theirs, add_ours], sids)
    assert len(base) + len(add_ours) + len(add_theirs) + seam == len(merged), \
        "byte account mismatch"
    print("account: base %d + ours %d + theirs %d + seam %d = merged %d"
          % (len(base), len(add_ours), len(add_theirs), seam, len(merged)))
    lines = [b"base=%d ours=%d theirs=%d\n" % (len(base), len(ours), len(theirs)),
             b"add_ours=%d add_theirs=%d seam=%d merged=%d\n"
             % (len(add_ours), len(add_theirs), seam, len(merged)),
             b"add_ours repr:\n" + repr(add_ours).encode("utf-8") + b"\n",
             b"add_theirs repr:\n" + repr(add_theirs).encode("utf-8") + b"\n"]
    finish("SHIFT_LOG.md", merged, evidence, lines)
    print("OK: SHIFT_LOG.md byte-safe union done")


def main():
    confl = sh(["git", "diff", "--name-only", "--diff-filter=U"]).decode().split()
    assert confl == ["SHIFT_LOG.md"], "conflicts != [SHIFT_LOG.md]: %s" % confl
    resolve_shift(stage(1, "SHIFT_LOG.md"), stage(2, "SHIFT_LOG.md"),
                  stage(3, "SHIFT_LOG.md"),
                  evidence="eval/night125_merge_shift.txt")


if __name__ == "__main__":
    main()
