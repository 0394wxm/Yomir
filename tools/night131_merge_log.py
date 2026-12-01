# -*- coding: utf-8 -*-
"""night131_merge_log.py — N131 merge-night append-only log byte unions.

Clone of night128_merge_log.py, scoped to N129/N130/N131. Never decode or
re-encode SHIFT_LOG.md: historical invalid UTF-8 bytes must remain untouched.
Usage: python -I tools/night131_merge_log.py m1|m2
  m1: merge N129; output order N129 then N131.
  m2: merge N130 after N129; only SHIFT_LOG conflicts, order N130 then N131.
"""
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")


def sh(args):
    r = subprocess.run(args, capture_output=True)
    if r.returncode:
        sys.exit("git failed: %s" % " ".join(args))
    return r.stdout


def stage(n, path):
    return sh(["git", "show", ":%d:%s" % (n, path)])


def anchors(buf):
    out = []
    off = 0
    for line in buf.split(b"\n"):
        if re.match(rb"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", line):
            m = re.search(rb"\bN(129|130|131)\b", line)
            if m:
                out.append((b"N" + m.group(1), off))
        off += len(line) + 1
    return out


def append_union(path, base, ordered_adds, evidence):
    assert all(buf.startswith(base) for buf in ordered_adds), \
        "%s side is not pure append; stop" % path
    adds = [buf[len(base):] for buf in ordered_adds]
    seams = 0
    for i, add in enumerate(adds):
        if add and not add.endswith(b"\n"):
            adds[i] = add + b"\n"
            seams += 1
    merged = base + b"".join(adds)
    assert b"\r" not in merged, "%s contains CR" % path
    if path == "SHIFT_LOG.md":
        ids_by_add = [[x[0] for x in anchors(add)] for add in adds]
        want = [b"N129", b"N131"] if sys.argv[1] == "m1" else [b"N130", b"N131"]
        assert len(ids_by_add) == 2 and all(ids_by_add), \
            "missing heartbeat append: %r" % ids_by_add
        assert ids_by_add[0] and set(ids_by_add[0]) == {want[0]}, \
            "first append ids unexpected: %r" % ids_by_add[0]
        assert ids_by_add[1] and set(ids_by_add[1]) == {want[1]}, \
            "second append ids unexpected: %r" % ids_by_add[1]
        all_anchors = anchors(merged)
        pos = {sid: [p for found, p in all_anchors if found == sid] for sid in want}
        assert all(pos.values()), "missing expected night heartbeat"
        for left, right in zip(want, want[1:]):
            assert max(pos[left]) < min(pos[right]), "night order failed"
        print("heartbeat order: %s (%s entries)" %
              ("<".join(x.decode() for x in want),
               [len(x) for x in ids_by_add]))
    else:
        if sys.argv[1] == "m1":
            raise AssertionError("m1 should not have an ACCEPT_LOG conflict")
        for night in (b"129", b"130"):
            assert base.find(b"| " + night + b" |") != -1 or \
                merged.find(b"| " + night + b" |") != -1, \
                "ACCEPT_LOG missing Night %s" % night.decode()
        p129 = merged.find(b"| 129 |")
        p130 = merged.find(b"| 130 |")
        assert p129 >= 0 and p130 > p129, "ACCEPT_LOG order 129<130 failed"
    with open(path, "wb") as f:
        f.write(merged)
    assert open(path, "rb").read() == merged, "write mismatch"
    with open(evidence, "wb") as f:
        f.write(("path=%s base=%d adds=%s seams=%d merged=%d\n" %
                 (path, len(base), [len(a) for a in adds], seams, len(merged))).encode())
        for i, add in enumerate(adds):
            f.write(("add[%d]=%r\n" % (i, add)).encode("utf-8"))
    print("byte account %s: base=%d adds=%s seam=%d merged=%d" %
          (path, len(base), [len(a) for a in adds], seams, len(merged)))


def main():
    mode = sys.argv[1]
    conflicts = sh(["git", "diff", "--name-only", "--diff-filter=U"]).decode().split()
    expected = ["SHIFT_LOG.md"]
    assert sorted(conflicts) == expected, \
        "unexpected conflicts: %r (expected %r)" % (conflicts, expected)
    base_s = stage(1, "SHIFT_LOG.md")
    ours_s = stage(2, "SHIFT_LOG.md")
    theirs_s = stage(3, "SHIFT_LOG.md")
    append_union("SHIFT_LOG.md", base_s, [theirs_s, ours_s],
                 "eval/night131_merge_%s_shift.txt" % mode)
    if mode == "m2":
        accept = sh(["git", "show", ":0:ACCEPT_LOG.md"])
        assert b"| 129 |" in accept and b"| 130 |" in accept, \
            "auto-merged ACCEPT_LOG lacks N129/N130 rows"
        assert accept.find(b"| 129 |") < accept.find(b"| 130 |"), \
            "auto-merged ACCEPT_LOG order 129<130 failed"
        with open("eval/night131_merge_m2_acceptlog.txt", "wb") as f:
            f.write(("ACCEPT_LOG auto-merged; N129 before N130; bytes=%d\\n" %
                     len(accept)).encode())


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("m1", "m2"):
        sys.exit("usage: night131_merge_log.py m1|m2")
    main()
