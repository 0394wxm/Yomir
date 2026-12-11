# -*- coding: utf-8 -*-
"""n164_pytest_progress.py — Night 164 flaky 复现用的 pytest 小插件（只读观测，不改任何测试行为）。

把每个测试的 START/END/REPORT 时刻逐行 flush 到 N164_PROGRESS_LOG 指向的文件，
这样被杀掉的 pytest 进程也能留下「卡在哪个测试、卡了多久」的证据（-v 输出在进程被杀时会丢缓冲）。
加载方式：-p n164_pytest_progress（eval/n164_repro.py 负责把 eval/ 加进 PYTHONPATH）。
"""
import os
import time

_LOG = os.environ.get("N164_PROGRESS_LOG")


def _w(line):
    if not _LOG:
        return
    with open(_LOG, "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")


def pytest_runtest_logstart(nodeid, location):
    _w("START %.3f %s" % (time.time(), nodeid))


def pytest_runtest_logfinish(nodeid, location):
    _w("END %.3f %s" % (time.time(), nodeid))


def pytest_runtest_logreport(report):
    _w("REPORT %s when=%s outcome=%s duration=%.3fs"
       % (report.nodeid, report.when, report.outcome, report.duration))
