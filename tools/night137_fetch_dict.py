# -*- coding: utf-8 -*-
"""night137_fetch_dict.py — N137 辞書源扩展：Jisho.org 集成。

为 3 个有双证据的目标成语（既往不咎、駟不及舌、粒粒皆辛苦）从 Jisho.org 获取辞书证据，
与 golden_8165 语料证据配对，按 N130 U+7232 转义机制写入 glossary_lexicon_extra2.py。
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
EV = os.path.join(ROOT, "eval")
OUTDIR = os.path.join(EV, "night137_jisho_cache")
os.makedirs(OUTDIR, exist_ok=True)

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json,*/*;q=0.8",
    "Accept-Language": "ja,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip",
    "Connection": "close",
}

U7232 = "\u7232"
U7232_ESC = chr(92) + "u7232"

# 3 个待验候选：只有辞书精确词形与 golden_8165 语料双证据均存在才可注册。
# 格式：(规范词形, [Jisho 检索词], 语料变体)
CANDIDATES = [
    ("既往不咎", ["既往は咎めず"], ["既往不咎", "既往は咎めず"]),
    ("駟不及舌", ["駟も舌に及ばず"], ["駟不及舌", "駟も舌に及ばず"]),
    ("粒粒皆辛苦", ["粒々辛苦", "粒粒辛苦"], ["粒粒皆辛苦", "粒々皆辛苦"]),
]


def fetch_url(url, timeout=8):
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


def load_corpus_evidence(canon, variants):
    """Return exact golden_8165 corpus rows matching any declared form."""
    path = os.path.join(EV, "golden_8165.json")
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)
    matches = []
    for row in rows:
        text = row.get("hakubun", "") + " " + row.get("expected_kakikudashi", "")
        matched = [variant for variant in variants if variant in text]
        if matched:
            matches.append({"id": row["id"], "forms": matched})
    return matches


def verify_jisho_entry(canon, search_terms, corpus_variants):
    """Fetch an exact Jisho entry and pair it with non-empty golden_8165 evidence."""
    corpus_rows = load_corpus_evidence(canon, corpus_variants)
    if not corpus_rows:
        return None
    for term in search_terms:
        url = f"https://jisho.org/api/v1/search/words?keyword={urllib.parse.quote(term)}"
        st, body = fetch_url(url)
        if st != 200:
            time.sleep(0.2)
            continue
        try:
            data = json.loads(body)
            for entry in data.get("data", []):
                japanese = entry.get("japanese", [])
                senses = entry.get("senses", [])
                exact = [j for j in japanese if j.get("word") == term]
                if not exact or not senses:
                    continue
                reading = exact[0].get("reading", "")
                if not reading:
                    continue
                meaning_parts = list(senses[0].get("parts_of_speech", []))
                meaning_parts.extend(senses[0].get("english_definitions", []))
                meaning = "; ".join(meaning_parts)
                if not meaning:
                    continue

                result = {
                    "canonical": canon,
                    "jisho_word": term,
                    "reading": reading,
                    "meaning": meaning,
                    "dict_source": "Jisho.org (JMdict/KANJIDIC)",
                    "corpus_variants": corpus_variants,
                    "corpus_evidence": corpus_rows,
                }
                cache_file = os.path.join(OUTDIR, f"jisho_{term.replace('/', '_')}.json")
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump({"status": st, **result, "raw_response": body[:4000]},
                              f, ensure_ascii=False, indent=2)
                return result
        except (ValueError, KeyError, TypeError):
            pass
        time.sleep(0.2)
    return None


def py_str(s):
    """Python 字符串字面量化：U+7232 写为 6 字符 ASCII 转义。"""
    s = str(s).replace("\\", "\\\\").replace('"', '\\"')
    return '"%s"' % s.replace(U7232, U7232_ESC)


def main():
    print("N137 Dictionary Fetch: Validating dual-evidence candidates from Jisho.org")
    print("=" * 70)

    validated = []
    for canon, search_terms, corpus_vars in CANDIDATES:
        print(f"\nValidating: {canon}")
        entry = verify_jisho_entry(canon, search_terms, corpus_vars)
        if entry:
            print(f"  [OK] Exact Jisho entry: {entry['jisho_word']} reading={entry['reading']}")
            print(f"       Corpus rows: {entry['corpus_evidence']}")
            validated.append(entry)
        else:
            print("  [EXCLUDE] Missing exact dictionary or corpus evidence")

    if not validated:
        print("\nNo validated entries. Abort.")
        return 1

    summary_file = os.path.join(EV, "night137_jisho_validated.json")
    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": time.strftime("%Y-%m-%dT%H:%M"),
            "source": "Jisho.org API + golden_8165 corpus",
            "validated": validated,
            "count": len(validated),
        }, f, ensure_ascii=False, indent=2)
    print(f"\nValidation summary saved to {summary_file}")
    print(f"Validated {len(validated)} entries for lexicon registration.")
    return 0


if __name__ == "__main__":
    sys.exit(main())