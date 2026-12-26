# -*- coding: utf-8 -*-
"""
proper_nouns.py — 专名表＋切分前保护（N190b）。

背景（压测两轮的拆碎清单）：日本書紀・吾妻鏡・戦国期の漢文体に出る日本語の固有名詞が
エンジンの MeCab 辞書（udkanbun/mecab-kanbun）に載っていないため、1 字ずつの動詞・名詞に
切られて書き下し文が崩れる：
    推古天皇→推/古/天/皇「推して古天の皇…」・幕府軍→幕/府/軍「幕の府の軍」・
    平氏→平/氏「平なりて氏は」・治承→治/承「治めるが承る」・云々→云/々「々を云う」
語順は UDPipe 解析の段階で決まるので、解析後の語元合并（kundoku_rules.MERGE_WORDS）では
直らない——N188 的审计已证明那条路收益极小，本模块不碰 MERGE_WORDS。

機構（エンジン本体＝site-packages/udkanbun、kundoku_rules.py は変更しない）：
  UDKanbun.__call__ 是「MeCab 予切分 → CoNLL-U（tokenizer=presegmented・tagger=none，
  词性原样沿用 MeCab）→ UDPipe 只做依存解析」，所以改变切分只需改变 MeCab 的输出。
  做法：给 ENGINE 做一个浅拷贝（同一个 UDPipe 管线共享引用），只把它的 mecab 换成一个
  Wrapper——parse() 的形態素列里，落在专名范围内的连续形態素先接成 1 条再返回。
    ・接成的那 1 条的素性＝该词在表里的词类（_KINDS，照抄 mecab-kanbun 词典里同类词的
      素性），lemma 用专名本身的表记。词类决定解析器怎么挂它，实测有涟漪效应：全按
      「一般」时「幕府軍与官軍戦于伏見」会丢「は」（幕府軍官の軍とも…），按词典细类则正常。
    ・占位符＝专名本身，所以输出不需要还原（書き下し文・返り点里原样出现）。
    ・不含专名的行直接走 engine(text)，输出与改动前逐字节相同。
    ・MeCab 的形態素边界与专名边界对不上时（有词跨过专名的起止），这一处不保护、不硬切。
    ・本来就切成 1 条的出现（如 中原＝n,名詞,固定物,地名）保留原素性、不覆盖。

用法（backend/main.py 的两处引擎调用点）：
    from backend.proper_nouns import parse_protected
    entry = parse_protected(ENGINE, line)      # 返回值与 ENGINE(line) 同型
"""
import copy
import threading

# 专名表：词 → 词类（_KINDS 的键）。N190b 起步＝压测两轮的拆碎清单；收词门槛见
# tests/test_night190b_proper.py：现状被拆碎（或被读成动词）＋ golden 抽样 200 行 0 行距离回退。
# 云々：规则链（style_*）里没有针对 云／々 的规则，与 MERGE_WORDS 的「2〜3 字纯汉字」约定
# 也无交集（那张表不动），实测无冲突，保留。
PROPER_NOUNS = {
    "推古天皇": "人名",
    "皇太子": "役割",
    "伏見": "地名",
    "幕府軍": "集団",
    "大任": "一般",
    "奨率": "動詞",      # 複合動詞（NOUN 扱いだと「奨率の三軍を当す」と誤析）
    "中原": "地名",      # MeCab 本来就切成 1 条（保护是空操作，留作登记）
    "治承": "一般",      # 年号：词典里没有对应的细类（天平 被归在 地名），按一般
    "征伐": "一般",
    "平氏": "姓氏",
    "云々": "一般",
}

# 词类 → 素性列（xpos4, upos, feats），逐项照抄 mecab-kanbun 词典里同类词的那一行
_KINDS = {
    "人名": (("n", "名詞", "人", "名"), "PROPN", "NameType=Giv"),                 # 天皇
    "役割": (("n", "名詞", "人", "役割"), "NOUN", "*"),                           # 皇・官・兵
    "姓氏": (("n", "名詞", "人", "姓氏"), "PROPN", "NameType=Sur"),                # 上官
    "地名": (("n", "名詞", "固定物", "地名"), "PROPN", "Case=Loc|NameType=Geo"),   # 中原
    "集団": (("n", "名詞", "主体", "集団"), "NOUN", "*"),                          # 軍
    "一般": (("n", "名詞", "*", "*"), "NOUN", "*"),                                # 未登録漢語（unk.def KANJI）
    "動詞": (("v", "動詞", "*", "*"), "VERB", "*"),                                # 複合動詞
}


def find_spans(text, words=None):
    """text 内各专名的出现位置 → [(start, end, word)]（长词优先、互不重叠、按位置排序）。"""
    words = PROPER_NOUNS if words is None else words
    found = []
    for w in sorted(set(words), key=len, reverse=True):
        i = text.find(w)
        while i >= 0:
            s, e = i, i + len(w)
            if not any(s < e2 and s2 < e for s2, e2, _ in found):
                found.append((s, e, w))
            i = text.find(w, i + 1)
    found.sort()
    return found


def merge_mecab(parsed, text, words=None):
    """MeCab parse() 的输出里，把专名范围内的连续形態素接成 1 条；其余行原样保留。"""
    words = PROPER_NOUNS if words is None else words
    starts = {s: (e, w) for s, e, w in find_spans(text, words)}
    if not starts:
        return parsed
    lines = parsed.split("\n")
    out = []
    pos = 0            # 下一条形態素在 text 里的起始偏移
    i = 0
    while i < len(lines):
        line = lines[i]
        if line in ("", "EOS"):
            out.append(line)
            i += 1
            continue
        surf = line.split("\t", 1)[0]
        hit = starts.get(pos)
        if hit is None:
            out.append(line)
            pos += len(surf)
            i += 1
            continue
        end, word = hit
        j, end_pos = i, pos
        while j < len(lines) and end_pos < end:
            end_pos += len(lines[j].split("\t", 1)[0])
            j += 1
        if end_pos != end or j - i < 2:
            # 边界对不上／本来就只是一条：不动
            out.append(line)
            pos += len(surf)
            i += 1
            continue
        xpos, upos, feats = _KINDS[words.get(word, "一般") if hasattr(words, "get") else "一般"]
        out.append(word + "\t" + ",".join(list(xpos) + ["*", "*", word, upos, feats, "*"]))
        pos, i = end, j
    return "\n".join(out)


class MergingTagger(object):
    """MeCab Tagger 的 Wrapper：parse() 先过 merge_mecab；其余属性透传给原 tagger。"""

    def __init__(self, tagger):
        self._tagger = tagger

    def parse(self, text):
        parsed = self._tagger.parse(text)
        if any(w in text for w in PROPER_NOUNS):
            parsed = merge_mecab(parsed, text)
        return parsed

    def __getattr__(self, name):
        return getattr(self._tagger, name)


_SIBLING = (None, None)       # (原 ENGINE, 受保护的浅拷贝)
_SIBLING_LOCK = threading.Lock()


def _sibling(engine):
    """ENGINE 的浅拷贝：同一个 UDPipe 管线，只有 mecab 换成 MergingTagger。"""
    global _SIBLING
    with _SIBLING_LOCK:
        base, sib = _SIBLING
        if base is not engine:
            sib = copy.copy(engine)
            sib.mecab = MergingTagger(engine.mecab)
            _SIBLING = (engine, sib)
        return sib


def parse_protected(engine, text):
    """与 engine(text) 同型的返回值；text 不含专名时就是 engine(text) 本身。"""
    if not any(w in text for w in PROPER_NOUNS):
        return engine(text)
    mecab = getattr(engine, "mecab", None)
    if mecab is None or isinstance(mecab, MergingTagger):
        return engine(text)       # 无 MeCab 的管线（或已带保护）不处理
    return _sibling(engine)(text)
