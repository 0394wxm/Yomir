# -*- coding: utf-8 -*-
"""night120_merge_log.py — N120 合并夜接缝文件字节安全并集
（night117_merge_log.py 方法论克隆・assert-only・不写任何归档）。

纯字节操作（SHIFT_LOG 非纯 UTF-8・blob 内有历史 0xf3＝禁整文件 decode）。
夜序升序（机械并集会逆序＝N110/N112/N114 教训）：118<119<120。
两侧都必须是纯追加（startswith base）——否则停下报数。
接缝：追加段末尾无终止符 \\n 则补 1 个并计入字节账。
夜序检查＝心跳行锚定（裸 b"N118" 会误匹配 REPORT_NIGHT118 等文件名＝N112
坑位①）：行首「YYYY-MM-DD HH:MM」＋行内首个夜 token。N114 形式
「… HH:MM N11n …」を基本とし _ID を 120 まで拡張（(?:Night |N)(11[0-9]|120)
＝N117 工具の N115 変体対応 extractor をそのまま継承）。
ROADMAP 行锚 b"Night 118" / b"Night 119"（先断言 base 无此二者＝実測 0/0）；
ACCEPT_LOG 行锚 b" | 118 | " / b" | 119 | "（先断言 base 无此二者＝実測 0/0）。
canary 0 基索引（SHIFT_LOG・并集前后两形态都要实测再写数）：
  LF blob [807]=63・0xf3 在 blob offset 800＝243・CRLF 虚拟形态 [807]=243。
哨兵守恒＝夜 token 计数 merged==base＋两侧追加之和（N111…N120）。
爲 (U+7232) 字形防护＝本脚本 CJK 字面量不含 爲；merge 内容若有 爲
也原样字节保留（不 decode 不 re-encode）。
用法: python -I tools/night120_merge_log.py m1|m2
  m1 = merge night118-item7-decision（冲突预期恰 SHIFT_LOG.md；
       并集 = base＋theirs 追加（N118 群）＋ours 追加（N120 开工行）＝118<120）
  m2 = merge night119-item7-impl（冲突预期 SHIFT_LOG/ROADMAP/ACCEPT_LOG；
       SHIFT_LOG = base＋N118 群＋theirs 追加（N119 群）＋ours 残部（N120）
         ＝118<119<120（N118 群＝ours 追加段前缀・与 a8ec509 blob−base 逐位相等断言）
       ROADMAP    = base＋ours 追加（Night 118 行 3147 B）＋theirs 追加（Night 119 行 3539 B）
       ACCEPT_LOG = base＋ours 追加（118 两行 170 B）＋theirs 追加（119 两行 170 B））
"""
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

N118_TIP = "a8ec509"  # night118-item7-decision tip（SHIFT_LOG N118 群再構成源）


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
        _ID = re.compile(rb"(?:Night |N)(11[0-9]|120)")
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


def canary_shift(merged):
    crlf = merged.replace(b"\n", b"\r\n")
    print("canary(LF): [800]=%d [807]=%d | CRLF virtual: [800]=%d [807]=%d"
          % (merged[800], merged[807], crlf[800], crlf[807]))
    assert merged[800] == 243 and merged[807] == 63, "canary LF failed"
    assert crlf[807] == 243, "canary CRLF virtual failed"


def sentinels(merged, base, adds, sids):
    for sid in sids:
        c_m = merged.count(sid)
        c_e = base.count(sid) + sum(a.count(sid) for a in adds)
        print("sentinel %s: merged=%d (base %d + adds %s)"
              % (sid.decode(), c_m, base.count(sid), [a.count(sid) for a in adds]))
        assert c_m == c_e, "sentinel %s conservation failed" % sid.decode()


def resolve_shift(base, ours, theirs, m118part=None, evidence=""):
    """m1: merged = base + theirs(118) + ours(120).
    m2 (m118part given): ours append = n118part + rest(120);
        merged = base + n118part + theirs(119) + rest = 118<119<120."""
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
    if m118part is None:  # m1
        assert ids_ours == {b"N120"}, "ours ids != {N120}"
        assert ids_theirs == {b"N118"}, "theirs ids != {N118}"
        segs, seam = seam_fix([add_theirs, add_ours])
        merged = base + segs[0] + segs[1]
    else:  # m2
        assert ids_ours == {b"N118", b"N120"}, "ours ids != {N118,N120}"
        assert ids_theirs == {b"N119"}, "theirs ids != {N119}"
        assert add_ours.startswith(m118part), \
            "ours append does not start with N118 part (len %d)" % len(m118part)
        rest = add_ours[len(m118part):]
        segs, seam = seam_fix([m118part, add_theirs, rest])
        merged = base + segs[0] + segs[1] + segs[2]
    # night order positions on merged
    an_m = shift_anchors(merged)
    pos = {}
    for i, p in an_m:
        pos.setdefault(i, []).append(p)
    if m118part is None:
        assert pos[b"N118"] and pos[b"N120"] and max(pos[b"N118"]) < min(pos[b"N120"]), \
            "night order 118<120 failed"
        print("order 118<120: N118 %d-%d < N120 %d"
              % (min(pos[b"N118"]), max(pos[b"N118"]), min(pos[b"N120"])))
    else:
        assert pos[b"N118"] and pos[b"N119"] and pos[b"N120"], "missing group"
        assert max(pos[b"N118"]) < min(pos[b"N119"]), "order 118<119 failed"
        assert max(pos[b"N119"]) < min(pos[b"N120"]), "order 119<120 failed"
        print("order 118<119<120: N118 %d-%d < N119 %d-%d < N120 %d"
              % (min(pos[b"N118"]), max(pos[b"N118"]), min(pos[b"N119"]),
                 max(pos[b"N119"]), min(pos[b"N120"])))
    canary_shift(merged)
    sids = [b"N11%d" % n for n in range(1, 9)] + [b"N119", b"N120"]  # N111..N120
    sentinels(merged, base, [add_theirs, add_ours], sids)
    assert len(base) + len(add_ours) + len(add_theirs) + seam == len(merged), \
        "byte account mismatch"
    print("account: base %d + ours %d + theirs %d + seam %d = merged %d"
          % (len(base), len(add_ours), len(add_theirs), seam, len(merged)))
    lines = [b"base=%d ours=%d theirs=%d\n" % (len(base), len(ours), len(theirs)),
             b"add_ours=%d add_theirs=%d seam=%d merged=%d\n"
             % (len(add_ours), len(add_theirs), seam, len(merged))]
    if m118part is not None:
        lines.append(b"n118part=%d\n" % len(m118part))
        lines.append(b"n118part repr:\n" + repr(m118part).encode("utf-8") + b"\n")
    lines.append(b"add_ours repr:\n" + repr(add_ours).encode("utf-8") + b"\n")
    lines.append(b"add_theirs repr:\n" + repr(add_theirs).encode("utf-8") + b"\n")
    finish("SHIFT_LOG.md", merged, evidence, lines)
    print("OK: SHIFT_LOG.md byte-safe union done")


def resolve_pair(path, base, ours, theirs, mine, their, evidence):
    """m2 ROADMAP/ACCEPT_LOG: merged = base + ours(118 side) + theirs(119 side)."""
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
    assert p_mine < p_their, "%s: night order 118<119 failed" % path
    print("order 118<119: %s@%d < %s@%d" % (mine.decode(), p_mine, their.decode(), p_their))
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
                      evidence="eval/night120_merge_m1_shift.txt")
    elif mode == "m2":
        assert sorted(confl) == ["ACCEPT_LOG.md", "ROADMAP.md", "SHIFT_LOG.md"], \
            "conflicts != 3 expected: %s" % confl
        base_s = stage(1, "SHIFT_LOG.md")
        n118_blob = sh(["git", "show", "%s:SHIFT_LOG.md" % N118_TIP])
        assert n118_blob.startswith(base_s), "N118 tip blob not base-append"
        n118part = n118_blob[len(base_s):]
        resolve_shift(base_s, stage(2, "SHIFT_LOG.md"), stage(3, "SHIFT_LOG.md"),
                      m118part=n118part, evidence="eval/night120_merge_m2_shift.txt")
        resolve_pair("ROADMAP.md", stage(1, "ROADMAP.md"), stage(2, "ROADMAP.md"),
                     stage(3, "ROADMAP.md"), b"Night 118", b"Night 119",
                     "eval/night120_merge_m2_roadmap.txt")
        resolve_pair("ACCEPT_LOG.md", stage(1, "ACCEPT_LOG.md"),
                     stage(2, "ACCEPT_LOG.md"), stage(3, "ACCEPT_LOG.md"),
                     b" | 118 | ", b" | 119 | ",
                     "eval/night120_merge_m2_acceptlog.txt")
    else:
        sys.exit("mode must be m1 or m2")


if __name__ == "__main__":
    main()
