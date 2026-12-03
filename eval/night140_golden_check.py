# -*- coding: utf-8 -*-
"""night140_golden_check.py — N140: golden 4000/8165 vs night122 归档 diff 检查。
静默 httpx 日志，结果落盘。
"""
import logging
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")

logging.disable(logging.CRITICAL)

from tools.night135_golden_vs_n122 import main

if __name__ == "__main__":
    main()
