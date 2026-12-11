# -*- coding: utf-8 -*-
"""N165: 报告 §4.3 引用的非图片样本字节数（与 eval/n165_probe_nonimage.py 同一定义）。"""
TXT = ("これは画像ではありません\n" * 12).encode("utf-8")
FAKE_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 256
PDFISH = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
print("note.txt", len(TXT), "chars_per_line", len("これは画像ではありません"), "lines", 12)
print("fake.png", len(FAKE_PNG))
print("doc.pdf", len(PDFISH))
