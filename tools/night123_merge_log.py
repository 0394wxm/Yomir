# -*- coding: utf-8 -*-
"""night123_merge_log.py — N123 合并夜接缝文件字节安全并集
（night120_merge_log.py 方法论克隆・assert-only・不写任何归档）。

纯字节操作（SHIFT_LOG 非纯 UTF-8・blob 内有历史 0xf3＝禁整文件 decode）。
夜序升序（机械并集会逆序＝N110/N112/N114 教训）：121<122<123。
两侧都必须是纯追加（startswith base）——否则停下报数。
接缝：追加段末尾无终止符 \\n 则补 1 个并计入字节账。
夜序检查＝心跳行锚定（裸 b"N121" 会误匹配 REPORT_NIGHT121 等文件名＝N112
坑位①）：行首「YYYY-MM-DD HH:MM」＋行内首个夜 token。N114 形式
「… HH:MM N12n …」を基本とし _ID を 123 まで拡張（(?:Night |N)(11[0-9]|12[0-3])
＝N117 工具の N115 変体対応 extractor をそのまま継承）。
ROADMAP 行锚 b"Night 121" / b"Night 122"（先断言 base 无此二者）；
ACCEPT_LOG 行锚 b" | 121 | " / b" | 122 | "（先断言 base 无此二者）。
canary 0 基索引（SHIFT_LOG・base 与 merged 両形态実測＝并集前后）：
  LF blob [807]=63・0xf3 在 blob offset 800＝243・CRLF 虚拟形态 [807]=243。
哨兵守恒＝夜 token 计数 merged==base＋两侧追加之和（N111…N123）。
U+7232 字形防护＝本脚本 CJK 字面量不含 U+7232 字形；merge 内容若有 U+7232
也原样字节保留（不 decode 不 re-encode）。
用法: python -I tools/night123_merge_log.py m1|m2
  m1 = merge night121-mukei-decision（冲突预期恰 SHIFT_LOG.md；
       并集 = base＋theirs 追加（N121 群）＋ours 追加（N123 开工行）＝121<123）
  m2 = merge night122-mukei-impl（冲突预期 SHIFT_LOG/ROADMAP/ACCEPT_LOG；
       SHIFT_LOG = base＋N121 群＋theirs 追加（N122 群）＋ours 残部（N123）
         ＝121<122<123（N121 群＝ours 追加段前缀・与 33bc63b blob−base 逐位相等断言）
       ROADMAP    = base＋ours 追加（Night 121 行 4525 B）＋theirs 追加（Night 122 行 3713 B）
       ACCEPT_LOG = base＋ours 追加（121 两行 170 B）＋theirs 追加（122 两行 170 B））
"""
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

N121_TIP = "33bc63b"  # night121-mukei-decision tip（SHIFT_LOG N121 群再構成源）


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
        _ID = re.compile(rb"(?:Night |N)(11[0-9]|12[0-3])")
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


def resolve_shift(base, ours, theirs, m121part=None, evidence=""):
    """m1: merged = base + theirs(121) + ours(123).
    m2 (m121part given): ours append = n121part + rest(123);
        merged = base + n121part + theirs(122) + rest = 121<122<123."""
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
    if m121part is None:  # m1
        assert ids_ours == {b"N123"}, "ours ids != {N123}"
        assert ids_theirs == {b"N121"}, "theirs ids != {N121}"
        segs, seam = seam_fix([add_theirs, add_ours])
        merged = base + segs[0] + segs[1]
    else:  # m2
        assert ids_ours == {b"N121", b"N123"}, "ours ids != {N121,N123}"
        assert ids_theirs == {b"N122"}, "theirs ids != {N122}"
        assert add_ours.startswith(m121part), \
            "ours append does not start with N121 part (len %d)" % len(m121part)
        rest = add_ours[len(m121part):]
        segs, seam = seam_fix([m121part, add_theirs, rest])
        merged = base + segs[0] + segs[1] + segs[2]
    # night order positions on merged
    an_m = shift_anchors(merged)
    pos = {}
    for i, p in an_m:
        pos.setdefault(i, []).append(p)
    if m121part is None:
        assert pos[b"N121"] and pos[b"N123"] and max(pos[b"N121"]) < min(pos[b"N123"]), \
            "night order 121<123 failed"
        print("order 121<123: N121 %d-%d < N123 %d"
              % (min(pos[b"N121"]), max(pos[b"N121"]), min(pos[b"N123"])))
    else:
        assert pos[b"N121"] and pos[b"N122"] and pos[b"N123"], "missing group"
        assert max(pos[b"N121"]) < min(pos[b"N122"]), "order 121<122 failed"
        assert max(pos[b"N122"]) < min(pos[b"N123"]), "order 122<123 failed"
        print("order 121<122<123: N121 %d-%d < N122 %d-%d < N123 %d"
              % (min(pos[b"N121"]), max(pos[b"N121"]), min(pos[b"N122"]),
                 max(pos[b"N122"]), min(pos[b"N123"])))
    canary_shift(base, "base")
    canary_shift(merged, "merged")
    sids = [b"N11%d" % n for n in range(1, 9)] + [b"N119", b"N120",
                                                  b"N121", b"N122", b"N123"]  # N111..N123
    sentinels(merged, base, [add_theirs, add_ours], sids)
    assert len(base) + len(add_ours) + len(add_theirs) + seam == len(merged), \
        "byte account mismatch"
    print("account: base %d + ours %d + theirs %d + seam %d = merged %d"
          % (len(base), len(add_ours), len(add_theirs), seam, len(merged)))
    lines = [b"base=%d ours=%d theirs=%d\n" % (len(base), len(ours), len(theirs)),
             b"add_ours=%d add_theirs=%d seam=%d merged=%d\n"
             % (len(add_ours), len(add_theirs), seam, len(merged))]
    if m121part is not None:
        lines.append(b"n121part=%d\n" % len(m121part))
    lines.append(b"add_ours repr:\n" + repr(add_ours).encode("utf-8") + b"\n")
    lines.append(b"add_theirs repr:\n" + repr(add_theirs).encode("utf-8") + b"\n")
    finish("SHIFT_LOG.md", merged, evidence, lines)
    print("OK: SHIFT_LOG.md byte-safe union done")


def resolve_pair(path, base, ours, theirs, mine, their, evidence):
    """m2 ROADMAP/ACCEPT_LOG: merged = base + ours(121 side) + theirs(122 side)."""
    print("%s: base=%d ours=%d theirs=%d" % (path, len(base), len(ours), len(theirs)))
    assert ours.startswith(base), "%s ours not pure append -> stop" % path
    assert theirs.startswith(base), "%s theirs not pure append -> stop" % path
    add_ours = ours[len(base):]
    add_theirs = theirs[len(base):]
    print("appends: ours+%d theirs+%d" % (len(add_ours), len(add_theirs)))
    assert base.find(mine) == -1, "%s: base already has %s" % (path, mine.decode())
    assert base.find(their) == -1, "%s: base already has %s" % (path, their.decode())
    assert add_ours.find(mine) != -1, "%s: ours append lacks %s" % (path, mine.decode())
    assert add_theirs.find(their) != -1, "%s: theirs append lacks %s" % (path, their.decode())
    segs, seam = seam_fix([add_ours, add_theirs])
    merged = base + segs[0] + segs[1]
    p_mine = merged.find(mine)
    p_their = merged.find(their)
    assert p_mine >= len(base), "%s: %s not in append region" % (path, mine.decode())
    assert p_their >= len(base), "%s: %s not in append region" % (path, their.decode())
    assert p_mine < p_their, "%s: night order 121<122 failed" % path
    print("order 121<122: %s@%d < %s@%d" % (mine.decode(), p_mine, their.decode(), p_their))
    sentinels(merged, base, [add_ours, add_theirs], [mine, their])
    assert len(base) + len(add_ours) + len(add_theirs) + seam == len(merged), \
        "byte account mismatch"
    print("account: base %d + ours %d + theirs %d + seam %d = merged %d"
          % (len(base), len(add_ours), len(add_theirs), seam, len(merged)))
    lines = [b"path=%s base=%d ours=%d theirs=%d\n" % (path.encode(), len(base), len(ours), len(theirs)),
             b"add_ours=%d add_theirs=%d seam=%d merged=%d\n"
             % (len(add_ours), len(add_theirs), seam, len(merged)),
             b"add_ours repr:\n" + repr(add_ours).encode("utf-8") + b"\n",
             b"add_theirs repr:\n" + repr(add_theirs).encode("utf-8") + b"\n"]
    finish(path, merged, evidence, lines)
    print("OK: %s byte-safe union done" % path)


def main():
    mode = sys.argv[1]
    confl = sh(["git", "diff", "--name-only", "--diff-filter=U"]).decode().split()
    if mode == "m1":
        assert confl == ["SHIFT_LOG.md"], "conflicts != [SHIFT_LOG.md]: %s" % confl
        resolve_shift(stage(1, "SHIFT_LOG.md"), stage(2, "SHIFT_LOG.md"),
                      stage(3, "SHIFT_LOG.md"),
                      evidence="eval/night123_merge_m1_shift.txt")
    elif mode == "m2":
        assert sorted(confl) == ["ACCEPT_LOG.md", "ROADMAP.md", "SHIFT_LOG.md"], \
            "conflicts != 3 expected: %s" % confl
        base_s = stage(1, "SHIFT_LOG.md")
        n121_blob = sh(["git", "show", "%s:SHIFT_LOG.md" % N121_TIP])
        assert n121_blob.startswith(base_s), "N121 tip blob not base-append"
        n121part = n121_blob[len(base_s):]
        resolve_shift(base_s, stage(2, "SHIFT_LOG.md"), stage(3, "SHIFT_LOG.md"),
                      m121part=n121part, evidence="eval/night123_merge_m2_shift.txt")
        resolve_pair("ROADMAP.md", stage(1, "ROADMAP.md"), stage(2, "ROADMAP.md"),
                     stage(3, "ROADMAP.md"), b"Night 121", b"Night 122",
                     "eval/night123_merge_m2_roadmap.txt")
        resolve_pair("ACCEPT_LOG.md", stage(1, "ACCEPT_LOG.md"),
                     stage(2, "ACCEPT_LOG.md"), stage(3, "ACCEPT_LOG.md"),
                     b" | 121 | ", b" | 122 | ",
                     "eval/night123_merge_m2_acceptlog.txt")
    else:
        sys.exit("mode must be m1 or m2")


if __name__ == "__main__":
    main()
