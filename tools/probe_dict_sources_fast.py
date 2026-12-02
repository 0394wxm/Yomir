# -*- coding: utf-8 -*-
"""probe_dict_sources_fast.py — N137 辞書源快速探查。
"""
import gzip
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

# 10 Target idioms
TARGETS = [
    ("既往不咎", ["既往不咎"]),
    ("欲罷不能", ["欲罷不能", "欲罷不能"]),
    ("駟不及舌", ["駟不及舌", "駟不及舌"]),
    ("一言以蔽之", ["一言以蔽之"]),
    ("百戰不殆", ["百戰不殆", "百戦不殆"]),
    ("金玉滿堂", ["金玉滿堂", "金玉満堂"]),
    ("割鶏焉用牛刀", ["割鶏焉用牛刀", "割鶏焉用牛刀"]),
    ("粒粒皆辛苦", ["粒粒皆辛苦"]),
    ("怒髪上衝冠", ["怒髪上衝冠", "怒髪上衝冠"]),
    ("知己知彼", ["知己知彼"]),
]

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/json,*/*;q=0.8",
    "Accept-Language": "ja,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip",
    "Connection": "close",
}

def fetch_url(url, timeout=3):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
            body = resp.read()
            if resp.headers.get("Content-Encoding", "") == "gzip":
                body = gzip.decompress(body)
            return resp.status, body.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return f"ERR:{type(e).__name__}", ""

def check_weblio(word):
    url = "https://www.weblio.jp/content/" + urllib.parse.quote(word)
    st, body = fetch_url(url, timeout=3)
    if st == 200 and ("の意味や使い方" in body or "辞書" in body):
        return True, f"200(found)"
    return False, f"{st}"

def check_wiktionary(word):
    url = f"https://ja.wiktionary.org/w/api.php?action=query&prop=extracts&titles={urllib.parse.quote(word)}&format=json"
    st, body = fetch_url(url, timeout=3)
    if st == 200:
        try:
            data = json.loads(body)
            pages = data.get("query", {}).get("pages", {})
            for pid, pdata in pages.items():
                if pid != "-1" and pdata.get("extract"):
                    return True, "200(found)"
        except Exception:
            pass
        return False, "404"
    return False, f"{st}"

def check_jisho(word):
    url = f"https://jisho.org/api/v1/search/words?keyword={urllib.parse.quote(word)}"
    st, body = fetch_url(url, timeout=4)
    if st == 200:
        try:
            data = json.loads(body)
            data_list = data.get("data", [])
            for entry in data_list:
                japanese = entry.get("japanese", [])
                for j_item in japanese:
                    if j_item.get("word") == word or j_item.get("reading") == word:
                        return True, "200(matched)"
            if data_list:
                return True, f"200(partial:{len(data_list)})"
        except Exception:
            pass
        return False, "empty"
    return False, f"{st}"

def check_kotobank(word):
    url = "https://kotobank.jp/word/" + urllib.parse.quote(word)
    st, body = fetch_url(url, timeout=3)
    return st == 200, f"{st}"

def check_goo(word):
    url = "https://dictionary.goo.ne.jp/srch/all/" + urllib.parse.quote(word) + "/m0u/"
    st, body = fetch_url(url, timeout=3)
    if st == 200 and ("国語辞書" in body or "四字熟語" in body or "故事成語" in body):
        return True, "200(found)"
    return False, f"{st}"

def main():
    sources = [
        ("Weblio", check_weblio),
        ("Wiktionary (ja)", check_wiktionary),
        ("Jisho.org", check_jisho),
        ("Kotobank", check_kotobank),
        ("Goo", check_goo),
    ]

    summary = {sname: {"acc": True, "hits": 0, "details": []} for sname, _ in sources}

    print("Probing 10 Target Idioms across 5 Sources...\n")
    for canon, vars_ in TARGETS:
        print(f"Target: {canon} ({'/'.join(vars_)})")
        for sname, check_fn in sources:
            hit_any = False
            notes = []
            for w in vars_:
                ok, note = check_fn(w)
                notes.append(f"{w}:{note}")
                if ok:
                    hit_any = True
                time.sleep(0.1)
            if hit_any:
                summary[sname]["hits"] += 1
            summary[sname]["details"].append(f"{canon}->{'/'.join(notes)}")
            print(f"  [{sname:<15}] hit={hit_any} ({', '.join(notes)})", flush=True)

    print("\n" + "="*60)
    print(f"{'Source':<20} | {'Accessible':<10} | {'Covered / 10':<12}")
    print("-" * 60)
    for sname, _ in sources:
        info = summary[sname]
        acc_str = "YES" if any("ERR" not in d and "403" not in d for d in info["details"]) else "NO"
        print(f"{sname:<20} | {acc_str:<10} | {info['hits']}/10")
    print("="*60)

    # Output detailed report log
    with open("eval/night137_probe_results.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
